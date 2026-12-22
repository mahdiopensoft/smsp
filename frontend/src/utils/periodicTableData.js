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

export const CATEGORY_META = {
  'alkali metal': { label: 'فلز قلوي', color: '#dc2626', bg: '#fef2f2', border: '#fca5a5' },
  'alkaline earth metal': { label: 'فلز قلوي ترابي', color: '#c2410c', bg: '#fff7ed', border: '#fdba74' },
  'transition metal': { label: 'فلز انتقالي', color: '#1d4ed8', bg: '#eff6ff', border: '#93c5fd' },
  'post-transition metal': { label: 'فلز ضعيف (بعد انتقالي)', color: '#0e7490', bg: '#ecfeff', border: '#67e8f9' },
  metalloid: { label: 'شبه فلز', color: '#0f766e', bg: '#f0fdfa', border: '#5eead4' },
  'diatomic nonmetal': { label: 'لا فلز', color: '#15803d', bg: '#f0fdf4', border: '#86efac' },
  'polyatomic nonmetal': { label: 'لا فلز', color: '#15803d', bg: '#f0fdf4', border: '#86efac' },
  halogen: { label: 'هالوجين', color: '#7e22ce', bg: '#faf5ff', border: '#d8b4fe' },
  'noble gas': { label: 'غاز نبيل', color: '#4338ca', bg: '#eef2ff', border: '#a5b4fc' },
  lanthanide: { label: 'لانثانيد', color: '#be185d', bg: '#fdf2f8', border: '#f9a8d4' },
  actinide: { label: 'أكتينيد', color: '#9f1239', bg: '#fff1f2', border: '#fda4af' },
  unknown: { label: 'غير مصنف', color: '#475569', bg: '#f8fafc', border: '#cbd5e1' },
}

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
    _cachePromise = fetch('/data/periodic_table.json')
      .then((res) => {
        if (!res.ok) throw new Error(`تعذر تحميل بيانات الجدول الدوري (${res.status})`)
        return res.json()
      })
      .then((json) => {
        const list = (json.elements || [])
          .filter((e) => e.number >= 1 && e.number <= 118)
          .map((e) => {
            const catKey = resolveCategoryKey(e)
            const meta = CATEGORY_META[catKey] || CATEGORY_META.unknown
            const mass = Number(e.atomic_mass || 0)
            const massRounded = Math.round(mass)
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
