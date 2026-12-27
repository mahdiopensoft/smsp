/**
 * 100% Offline Periodic Table Engine (118 Elements — Bowserinator/Periodic-Table-JSON).
 * Adds full Arabic names, categories, phases, search, and crisp 2D Bohr shell SVG generation.
 */

export const SHELL_LETTERS = ['K', 'L', 'M', 'N', 'O', 'P', 'Q']

const ARABIC_NAMES = {
  1: 'هيدروجين', 2: 'هيليوم', 3: 'ليثيوم', 4: 'بيريليوم', 5: 'بورون', 6: 'كربون',
  7: 'نيتروجين', 8: 'أكسجين', 9: 'فلور', 10: 'نيون', 11: 'صوديوم', 12: 'ماغنيسيوم',
  13: 'ألمنيوم', 14: 'سيليكون', 15: 'فوسفور', 16: 'كبريت', 17: 'كلور', 18: 'أرغون',
  19: 'بوتاسيوم', 20: 'كالسيوم', 21: 'سكانديوم', 22: 'تيتانيوم', 23: 'فاناديوم', 24: 'كروم',
  25: 'منغنيز', 26: 'حديد', 27: 'كوبالت', 28: 'نيكل', 29: 'نحاس', 30: 'خارصين (زنك)',
  31: 'غاليوم', 32: 'جرمانيوم', 33: 'زرنيخ', 34: 'سيلينيوم', 35: 'بروم', 36: 'كريبتون',
  37: 'روبيديوم', 38: 'سترونشيوم', 39: 'إتريوم', 40: 'زركونيوم', 41: 'نيوبيوم', 42: 'موليبدنوم',
  43: 'تكنيشيوم', 44: 'روثينيوم', 45: 'روديوم', 46: 'بلاديوم', 47: 'فضة', 48: 'كادميوم',
  49: 'إنديوم', 50: 'قصدير', 51: 'إثمد (أنتيمون)', 52: 'تيلوريوم', 53: 'يود', 54: 'زينون',
  55: 'سيزيوم', 56: 'باريوم', 57: 'لانثانوم', 58: 'سيريوم', 59: 'براسيوديميوم', 60: 'نيوديميوم',
  61: 'بروميثيوم', 62: 'ساماريوم', 63: 'يوروبيوم', 64: 'غادولينيوم', 65: 'تربيوم', 66: 'ديسبروسيوم',
  67: 'هولميوم', 68: 'إربيوم', 69: 'ثوليوم', 70: 'إتربيوم', 71: 'لوتيتيوم', 72: 'هافنيوم',
  73: 'تانتالوم', 74: 'تنجستن', 75: 'رينيوم', 76: 'أوزميوم', 77: 'إريديوم', 78: 'بلاتين',
  79: 'ذهب', 80: 'زئبق', 81: 'ثاليوم', 82: 'رصاص', 83: 'بزموت', 84: 'بولونيوم',
  85: 'أستاتين', 86: 'رادون', 87: 'فرانسيوم', 88: 'راديوم', 89: 'أكتينيوم', 90: 'ثوريوم',
  91: 'بروتكتينيوم', 92: 'يورانيوم', 93: 'نبتونيوم', 94: 'بلوتونيوم', 95: 'أمريسيوم', 96: 'كوريوم',
  97: 'بركيليوم', 98: 'كاليفورنيوم', 99: 'أينشتاينيوم', 100: 'فرميوم', 101: 'مندليفيوم', 102: 'نوبليوم',
  103: 'لورنسيوم', 104: 'رذرفورديوم', 105: 'دوبنيوم', 106: 'سيبورغيوم', 107: 'بوريوم', 108: 'هاسيوم',
  109: 'مايتنريوم', 110: 'دارمشتاتيوم', 111: 'رونتجينيوم', 112: 'كوبرنيسيوم', 113: 'نيهونيوم',
  114: 'فليروفيوم', 115: 'موسكوفيوم', 116: 'ليفرموريوم', 117: 'تينيسين', 118: 'أوغانيسون',
}

// Classic Arabic / Yemeni Ministry Chemistry Textbook Periodic Table palette (distinct, print-friendly tones)
export const CATEGORY_META = {
  'alkali metal': { label: 'فلز قلوي (1A)', color: '#991b1b', bg: '#fecaca', border: '#f87171' },
  'alkaline earth metal': { label: 'فلز قلوي ترابي (2A)', color: '#9a3412', bg: '#fed7aa', border: '#fb923c' },
  'transition metal': { label: 'فلز انتقالي (d)', color: '#854d0e', bg: '#fef08a', border: '#eab308' },
  'post-transition metal': { label: 'فلز ضعيف', color: '#075985', bg: '#bae6fd', border: '#38bdf8' },
  metalloid: { label: 'شبه فلز', color: '#115e59', bg: '#99f6e4', border: '#2dd4bf' },
  'diatomic nonmetal': { label: 'لا فلز', color: '#166534', bg: '#bbf7d0', border: '#4ade80' },
  'polyatomic nonmetal': { label: 'لا فلز', color: '#166534', bg: '#bbf7d0', border: '#4ade80' },
  halogen: { label: 'هالوجين (7A)', color: '#6b21a8', bg: '#e9d5ff', border: '#c084fc' },
  'noble gas': { label: 'غاز نبيل (8A)', color: '#3730a3', bg: '#c7d2fe', border: '#818cf8' },
  lanthanide: { label: 'لانثانيدات (f)', color: '#9d174d', bg: '#fbcfe8', border: '#f472b6' },
  actinide: { label: 'أكتينيدات (f)', color: '#9f1239', bg: '#fecdd3', border: '#fb7185' },
  unknown: { label: 'غير مصنف', color: '#334155', bg: '#e2e8f0', border: '#94a3b8' },
}

export const LEGEND_CATEGORIES = [
  { key: 'alkali metal', ...CATEGORY_META['alkali metal'] },
  { key: 'alkaline earth metal', ...CATEGORY_META['alkaline earth metal'] },
  { key: 'transition metal', ...CATEGORY_META['transition metal'] },
  { key: 'post-transition metal', ...CATEGORY_META['post-transition metal'] },
  { key: 'metalloid', ...CATEGORY_META.metalloid },
  { key: 'nonmetal', ...CATEGORY_META['diatomic nonmetal'] },
  { key: 'halogen', ...CATEGORY_META.halogen },
  { key: 'noble gas', ...CATEGORY_META['noble gas'] },
  { key: 'lanthanide', ...CATEGORY_META.lanthanide },
  { key: 'actinide', ...CATEGORY_META.actinide },
]

export const GROUP_HEADERS = [
  { col: 1, num: '1', iupac: '1A' }, { col: 2, num: '2', iupac: '2A' },
  { col: 3, num: '3', iupac: '3B' }, { col: 4, num: '4', iupac: '4B' },
  { col: 5, num: '5', iupac: '5B' }, { col: 6, num: '6', iupac: '6B' },
  { col: 7, num: '7', iupac: '7B' }, { col: 8, num: '8', iupac: '8B' },
  { col: 9, num: '9', iupac: '8B' }, { col: 10, num: '10', iupac: '8B' },
  { col: 11, num: '11', iupac: '1B' }, { col: 12, num: '12', iupac: '2B' },
  { col: 13, num: '13', iupac: '3A' }, { col: 14, num: '14', iupac: '4A' },
  { col: 15, num: '15', iupac: '5A' }, { col: 16, num: '16', iupac: '6A' },
  { col: 17, num: '17', iupac: '7A' }, { col: 18, num: '18', iupac: '8A' },
]

export const PHASE_AR = { Gas: 'غاز', Liquid: 'سائل', Solid: 'صلب' }

export const CATEGORY_FILTER_OPTIONS = [
  { text: 'جميع الفئات (118)', value: 'all' },
  { text: 'لا فلزات', value: 'nonmetal' },
  { text: 'فلزات قلوية', value: 'alkali metal' },
  { text: 'فلزات قلوية ترابية', value: 'alkaline earth metal' },
  { text: 'فلزات انتقالية', value: 'transition metal' },
  { text: 'أشباه فلزات', value: 'metalloid' },
  { text: 'هالوجينات', value: 'halogen' },
  { text: 'غازات نبيلة', value: 'noble gas' },
  { text: 'لانثانيدات', value: 'lanthanide' },
  { text: 'أكتينيدات', value: 'actinide' },
]

let _cachePromise = null
let _cacheData = null

function resolveCategoryKey(el) {
  const cat = String(el.category || '').toLowerCase()
  if ([9, 17, 35, 53, 85, 117].includes(el.number)) return 'halogen'
  if (cat.startsWith('unknown')) return 'unknown'
  return CATEGORY_META[cat] ? cat : 'unknown'
}

function normalizeText(s) {
  return String(s || '')
    .toLowerCase()
    .replace(/[أإآ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/ى/g, 'ي')
    .trim()
}

export async function loadPeriodicTable() {
  if (_cacheData) return _cacheData
  if (!_cachePromise) {
    _cachePromise = Promise.all([
      fetch('/data/periodic_table.json').then((res) => {
        if (!res.ok) throw new Error(`تعذر تحميل بيانات الجدول الدوري (${res.status})`)
        return res.json()
      }),
      fetch('/images/elements/manifest.json')
        .then((res) => (res.ok ? res.json() : {}))
        .catch(() => ({})),
    ])
      .then(([json, imgManifest]) => {
        const list = (json.elements || [])
          .filter((e) => e.number >= 1 && e.number <= 118)
          .map((e) => {
            const catKey = resolveCategoryKey(e)
            const meta = CATEGORY_META[catKey] || CATEGORY_META.unknown
            const mass = Number(e.atomic_mass || 0)
            const massRounded = Math.round(mass)
            const mEntry = imgManifest?.[String(e.number)] || null
            const rawImg = e.image || {}
            const meltK = typeof e.melt === 'number' ? Number(e.melt.toFixed(1)) : null
            const boilK = typeof e.boil === 'number' ? Number(e.boil.toFixed(1)) : null
            const meltC = meltK !== null ? Number((meltK - 273.15).toFixed(1)) : null
            const boilC = boilK !== null ? Number((boilK - 273.15).toFixed(1)) : null
            const ionList = Array.isArray(e.ionization_energies) ? e.ionization_energies : []
            return {
              number: e.number,
              symbol: e.symbol,
              nameEn: e.name,
              nameAr: ARABIC_NAMES[e.number] || e.name,
              atomicMass: mass,
              massNumber: massRounded,
              neutrons: Math.max(0, massRounded - e.number),
              period: e.period,
              group: e.group,
              block: e.block || '—',
              xpos: e.xpos,
              ypos: e.ypos,
              categoryKey: catKey,
              categoryAr: meta.label,
              color: meta.color,
              bg: meta.bg,
              border: meta.border,
              phaseAr: PHASE_AR[e.phase] || e.phase || '—',
              shells: Array.isArray(e.shells) ? e.shells : [],
              electronConfig: e.electron_configuration || '—',
              electronConfigShort: e.electron_configuration_semantic || '—',
              electronegativity: e.electronegativity_pauling ?? '—',
              appearance: e.appearance || '—',
              density: typeof e.density === 'number' ? Number(e.density.toFixed(3)) : null,
              densityUnit: e.density_unit || (e.phase === 'Gas' ? 'g/L' : 'g/cm³'),
              meltK,
              meltC,
              boilK,
              boilC,
              molarHeat: typeof e.molar_heat === 'number' ? Number(e.molar_heat.toFixed(2)) : null,
              discoveredBy: e.discovered_by || '—',
              namedBy: e.named_by || '—',
              electronAffinity: typeof e.electron_affinity === 'number' ? Number(e.electron_affinity.toFixed(2)) : null,
              firstIonization: ionList.length ? Number(ionList[0].toFixed(1)) : null,
              atomicRadius: e.atomic_radii ?? null,
              summary: e.summary || '',
              imagePath: mEntry?.file || null,
              imageKind: mEntry?.kind || null,
              imageTitle: mEntry?.title || rawImg.title || e.name,
              imageAttribution: mEntry?.attribution || rawImg.attribution || '',
              imageSourceUrl: mEntry?.sourceUrl || rawImg.url || '',
            }
          })
        _cacheData = list
        return list
      })
      .catch((err) => {
        _cachePromise = null
        throw err
      })
  }
  return _cachePromise
}

export function filterElements(elements, query = '', category = 'all') {
  const q = normalizeText(query)
  return elements.filter((el) => {
    if (category && category !== 'all') {
      if (category === 'nonmetal') {
        if (el.categoryKey !== 'diatomic nonmetal' && el.categoryKey !== 'polyatomic nonmetal') return false
      } else if (el.categoryKey !== category) {
        return false
      }
    }
    if (!q) return true
    return (
      String(el.number) === q ||
      el.symbol.toLowerCase().includes(q) ||
      el.nameEn.toLowerCase().includes(q) ||
      normalizeText(el.nameAr).includes(q) ||
      normalizeText(el.categoryAr).includes(q)
    )
  })
}

export function buildElementLatex(el, { withIsotope = false } = {}) {
  if (!el) return ''
  if (withIsotope) {
    return `$\\ce{^{${el.massNumber}}_{${el.number}}${el.symbol}}$`
  }
  return `$\\text{${el.symbol}}$`
}

/**
 * Computes crisp 2D Bohr shell positions so PeriodicTableDialog can render & export
 * any of the 118 elements cleanly at high resolution (both Color & B/W).
 */
export function computeBohr2DLayout(el, { isBw = false } = {}) {
  const cx = 320
  const cy = 220
  const shells = el?.shells || []
  const maxR = 175
  const minR = 58
  const step = shells.length > 1 ? (maxR - minR) / (shells.length - 1) : 0
  const ringData = []

  shells.forEach((count, sIdx) => {
    const r = shells.length === 1 ? 105 : minR + sIdx * step
    const electrons = []
    for (let k = 0; k < count; k++) {
      const ang = -Math.PI / 2 + (Math.PI * 2 * k) / count
      electrons.push({
        x: Number((cx + Math.cos(ang) * r).toFixed(1)),
        y: Number((cy + Math.sin(ang) * r).toFixed(1)),
      })
    }
    ringData.push({
      letter: SHELL_LETTERS[sIdx] || `S${sIdx + 1}`,
      radius: Number(r.toFixed(1)),
      count,
      electrons,
    })
  })

  return {
    cx,
    cy,
    rings: ringData,
    nucleusFill: isBw ? '#334155' : el?.color || '#dc2626',
    electronFill: isBw ? '#0f172a' : '#2563eb',
    ringStroke: isBw ? '#475569' : '#64748b',
    distributionText: shells.map((c, idx) => `${SHELL_LETTERS[idx] || idx + 1}=${c}`).join(' , '),
  }
}
