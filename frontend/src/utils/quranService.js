/**
 * 100% Offline Uthmani Hafs Quran Loader, Search Engine & Verse Slicer (REQ-12).
 * Loads `/data/quran_uthmani_hafs.json` once and caches it in memory.
 */

let _datasetPromise = null
let _datasetCache = null
let _flatIndex = null

const ARABIC_INDIC_DIGITS = ['٠', '١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩']

// Standard Quranic diacritics, small high marks, waqf signs, tatweel, and superscript alef
const DIACRITICS_RE = /[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640\u08D3-\u08FF]/g

export function toArabicIndicDigits(num) {
  return String(num ?? '').replace(/\d/g, (d) => ARABIC_INDIC_DIGITS[Number(d)] ?? d)
}

/**
 * Strip Uthmani diacritics and normalize Arabic letters for fast, forgiving search.
 */
export function normalizeArabicForSearch(text) {
  if (!text) return ''
  return String(text)
    .replace(DIACRITICS_RE, '')
    .replace(/[أإآٱٲٳ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/[ىئ]/g, 'ي')
    .replace(/ؤ/g, 'و')
    .replace(/[^\u0621-\u063A\u0641-\u064A0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

export function cleanSurahDisplayName(name) {
  if (!name) return ''
  // Keep readable Arabic name without leading "سورة " duplication if needed
  return String(name).trim()
}

export async function loadQuranDataset() {
  if (_datasetCache) return _datasetCache
  if (!_datasetPromise) {
    _datasetPromise = fetch('/data/quran_uthmani_hafs.json')
      .then((res) => {
        if (!res.ok) throw new Error(`فشل تحميل بيانات المصحف المحلي (${res.status})`)
        return res.json()
      })
      .then((data) => {
        _datasetCache = data
        // Build flat searchable index once (< 20ms for 6,236 ayahs)
        const flat = []
        for (const s of data.surahs || []) {
          const surahSearchName = normalizeArabicForSearch(s.name)
          for (const ay of s.ay || []) {
            const [num, juz, page, text] = ay
            flat.push({
              surahNumber: s.n,
              surahName: s.name,
              surahSearchName,
              revelation: s.rev,
              ayahNumber: num,
              juz,
              page,
              text,
              searchText: normalizeArabicForSearch(text),
            })
          }
        }
        _flatIndex = flat
        return data
      })
      .catch((err) => {
        _datasetPromise = null
        throw err
      })
  }
  return _datasetPromise
}

export async function ensureUthmaniFontReady() {
  if (typeof document === 'undefined' || !document.fonts) return
  try {
    await document.fonts.load("400 20px 'UthmanicHafs'")
    await document.fonts.ready
  } catch {
    // Non-fatal fallback
  }
}

export function getSurahsList(dataset, juzFilter = null) {
  if (!dataset?.surahs) return []
  return dataset.surahs
    .filter((s) => {
      if (!juzFilter) return true
      return s.ay.some((a) => a[1] === Number(juzFilter))
    })
    .map((s) => {
      const juzSet = new Set(s.ay.map((a) => a[1]))
      return {
        number: s.n,
        name: s.name,
        cleanName: normalizeArabicForSearch(s.name),
        revelation: s.rev,
        ayahCount: s.ay.length,
        juzs: Array.from(juzSet).sort((a, b) => a - b),
      }
    })
}

export function getSurahAyahs(dataset, surahNumber, juzFilter = null) {
  const s = dataset?.surahs?.find((x) => x.n === Number(surahNumber))
  if (!s) return []
  return s.ay
    .filter((a) => (!juzFilter ? true : a[1] === Number(juzFilter)))
    .map(([num, juz, page, text]) => ({
      surahNumber: s.n,
      surahName: s.name,
      ayahNumber: num,
      juz,
      page,
      text,
    }))
}

export function getAyahsByPage(dataset, pageNumber) {
  const p = Number(pageNumber)
  if (!dataset?.surahs || !p || p < 1 || p > 604) return []
  const out = []
  for (const s of dataset.surahs) {
    for (const [num, juz, page, text] of s.ay) {
      if (page === p) {
        out.push({
          surahNumber: s.n,
          surahName: s.name,
          ayahNumber: num,
          juz,
          page,
          text,
        })
      }
    }
  }
  return out
}

export function searchQuranAyahs(query, { juz = null, surah = null, limit = 40 } = {}) {
  if (!_flatIndex) return []
  const qNorm = normalizeArabicForSearch(query)
  if (!qNorm || qNorm.length < 2) return []

  const tokens = qNorm.split(' ').filter(Boolean)
  const results = []

  for (let i = 0; i < _flatIndex.length; i++) {
    const row = _flatIndex[i]
    if (juz && row.juz !== Number(juz)) continue
    if (surah && row.surahNumber !== Number(surah)) continue

    let matched = true
    for (let t = 0; t < tokens.length; t++) {
      if (!row.searchText.includes(tokens[t])) {
        matched = false
        break
      }
    }
    if (matched) {
      results.push(row)
      if (results.length >= limit) break
    }
  }
  return results
}

/**
 * Split Uthmani text into words while preserving attached pause/waqf marks with their preceding word
 * so word-range clipping NEVER separates a standalone waqf sign or diacritic.
 */
export function tokenizeUthmaniWords(ayahList) {
  const tokens = []
  const STANDALONE_MARK_RE = /^[\u06D6-\u06ED\u06E9]+$/

  for (const ay of ayahList) {
    // Strip leading Rub el Hizb sign ۞ (U+06DE) so exam quotes start cleanly on the actual verse word
    const cleanedText = String(ay.text || '').replace(/^\s*۞\s*/u, '').trim()
    const rawWords = cleanedText.split(/\s+/).filter(Boolean)
    for (let idx = 0; idx < rawWords.length; idx++) {
      const w = rawWords[idx]
      if (w === '۞') continue
      if (STANDALONE_MARK_RE.test(w) && tokens.length > 0 && tokens[tokens.length - 1].ayahNumber === ay.ayahNumber) {
        tokens[tokens.length - 1].word += ' ' + w
      } else {
        tokens.push({
          word: w,
          ayahNumber: ay.ayahNumber,
          isLastInAyah: false,
        })
      }
    }
    if (tokens.length > 0 && tokens[tokens.length - 1].ayahNumber === ay.ayahNumber) {
      tokens[tokens.length - 1].isLastInAyah = true
    }
  }
  return tokens
}

export const QURAN_MASK_STYLES = [
  { value: 'line', label: 'خط للكتابة', short: 'ــــــ', long: 'ــــــــــــ' },
  { value: 'parens', label: 'نقاط بأقواس', short: '(......)', long: '(............)' },
  { value: 'ellipsis', label: 'علامة حذف', short: '……', long: '……' },
]

function resolveMaskText(styleKey, tokenCount) {
  const style = QURAN_MASK_STYLES.find((s) => s.value === styleKey) || QURAN_MASK_STYLES[0]
  return tokenCount <= 1 ? style.short : style.long
}

/**
 * Build the final Uthmani snippet text + clean printable output for ScientificFormulaEditor.
 * Note: KFGQPC UthmanicHafs automatically wraps plain Arabic-Indic digits (١، ٢، ٤٧)
 * inside ONE authentic Madinah Mushaf ornate ayah medallion — NEVER prepend U+06DD (۝)!
 */
export function buildQuranSnippet({
  surahName,
  surahNumber,
  ayahs,
  wordStart = 0,
  wordEnd = null,
  hiddenIndices = [],
  maskStyle = 'line',
  keepHiddenAyahNumber = true,
  basmalah = 'بِسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ',
  includeBasmalah = false,
  showBrackets = true,
  showAyahNumbers = true,
  showReference = true,
  displayMode = 'inline', // 'inline' | 'block'
}) {
  if (!Array.isArray(ayahs) || ayahs.length === 0) {
    return { plainText: '', markup: '', refLabel: '' }
  }

  const tokens = tokenizeUthmaniWords(ayahs)
  const totalWords = tokens.length
  const safeStart = Math.max(0, Math.min(wordStart, totalWords - 1))
  const safeEnd = wordEnd === null || wordEnd === undefined
    ? totalWords - 1
    : Math.max(safeStart, Math.min(wordEnd, totalWords - 1))

  const sliced = tokens.slice(safeStart, safeEnd + 1)
  const isPartialClip = safeStart > 0 || safeEnd < totalWords - 1
  const hiddenSet = hiddenIndices instanceof Set ? hiddenIndices : new Set(hiddenIndices || [])

  // Detect ayahs whose entire visible words are hidden so keepHiddenAyahNumber applies accurately
  const ayahTotals = new Map()
  const ayahHiddenCounts = new Map()
  for (let i = 0; i < totalWords; i++) {
    const num = tokens[i].ayahNumber
    ayahTotals.set(num, (ayahTotals.get(num) || 0) + 1)
    if (hiddenSet.has(i)) {
      ayahHiddenCounts.set(num, (ayahHiddenCounts.get(num) || 0) + 1)
    }
  }
  const isAyahFullyHidden = (num) => (ayahHiddenCounts.get(num) || 0) >= (ayahTotals.get(num) || 1)

  const parts = []
  if (includeBasmalah && surahNumber !== 1 && surahNumber !== 9 && ayahs[0].ayahNumber === 1 && safeStart === 0) {
    parts.push(basmalah)
  }

  let hasMasked = false
  let i = 0
  while (i < sliced.length) {
    const globalIdx = safeStart + i
    const tk = sliced[i]

    if (hiddenSet.has(globalIdx)) {
      hasMasked = true
      // Group contiguous hidden tokens until either a visible token or a preserved ayah medallion
      let runCount = 0
      let emittedMedallion = null
      while (i < sliced.length && hiddenSet.has(safeStart + i)) {
        const cur = sliced[i]
        runCount++
        i++
        if (showAyahNumbers && cur.isLastInAyah) {
          const shouldShowNum = !isAyahFullyHidden(cur.ayahNumber) || keepHiddenAyahNumber
          if (shouldShowNum) {
            emittedMedallion = toArabicIndicDigits(cur.ayahNumber)
            break
          }
        }
      }
      parts.push(resolveMaskText(maskStyle, runCount))
      if (emittedMedallion) {
        parts.push(emittedMedallion)
      }
      continue
    }

    parts.push(tk.word)
    // Plain Arabic-Indic digits ONLY — UthmanicHafs OpenType ligature places them inside one ornate medallion!
    if (showAyahNumbers && tk.isLastInAyah) {
      parts.push(toArabicIndicDigits(tk.ayahNumber))
    }
    i++
  }

  let body = parts.join(' ').trim()
  if (showBrackets) {
    body = `﴿${body}﴾`
  }

  const firstNum = ayahs[0].ayahNumber
  const lastNum = ayahs[ayahs.length - 1].ayahNumber
  const cleanSurah = String(surahName || '').replace(/^سُورَةُ\s*/u, '').trim()
  const rangeStr = firstNum === lastNum ? `${firstNum}` : `${firstNum}-${lastNum}`
  const refLabel = showReference
    ? `${cleanSurah}: ${rangeStr}${isPartialClip ? ' (مقطع)' : ''}`
    : ''

  // Clean zero-tag output! parseScientificMarkup() automatically renders ﴿...﴾ in official UthmanicHafs font everywhere
  const refSuffix = refLabel ? ` [${refLabel}]` : ''
  const cleanVerseWithRef = `${body}${refSuffix}`
  const markup = displayMode === 'block' ? `\n${cleanVerseWithRef}\n` : cleanVerseWithRef

  return {
    plainText: body,
    markup,
    refLabel,
    isPartialClip,
    hasMasked,
  }
}
