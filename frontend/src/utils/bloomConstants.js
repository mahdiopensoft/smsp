/**
 * Single Source of Truth for Bloom's Taxonomy levels across the frontend (REQ-08).
 *
 * Canonical Arabic labels match `backend/bank/models/Question.py` (`Question.BloomChoices`):
 *   'تذكر', 'فهم', 'تطبيق', 'تحليل', 'تقييم', 'ابتكار'
 *
 * Legacy aliases ('تقويم' -> 'تقييم', 'إبداع'/'تركيب' -> 'ابتكار', English keys, 1..6)
 * are automatically normalized so all screens stay 100% consistent.
 */

export const BLOOM_LEVELS = Object.freeze([
  { key: 'تذكر', name: 'تذكر', en: 'remember', color: 'info', hex: '#6366f1', icon: 'mdi-head-lightbulb-outline', defaultPercentage: 20 },
  { key: 'فهم', name: 'فهم', en: 'understand', color: 'success', hex: '#0284c7', icon: 'mdi-book-open-variant', defaultPercentage: 25 },
  { key: 'تطبيق', name: 'تطبيق', en: 'apply', color: 'primary', hex: '#059669', icon: 'mdi-wrench-outline', defaultPercentage: 25 },
  { key: 'تحليل', name: 'تحليل', en: 'analyze', color: 'warning', hex: '#d97706', icon: 'mdi-magnify-scan', defaultPercentage: 15 },
  { key: 'تقييم', name: 'تقييم', en: 'evaluate', color: 'deep-orange', hex: '#7c3aed', icon: 'mdi-scale-balance', defaultPercentage: 10 },
  { key: 'ابتكار', name: 'ابتكار', en: 'create', color: 'error', hex: '#db2777', icon: 'mdi-creation', defaultPercentage: 5 },
])

export const BLOOM_SELECT_OPTIONS = Object.freeze(
  BLOOM_LEVELS.map((b) => ({ text: b.name, value: b.key }))
)

export const BLOOM_ALIASES = Object.freeze({
  'تذكر': 'تذكر',
  'التذكر': 'تذكر',
  remember: 'تذكر',
  remembering: 'تذكر',
  knowledge: 'تذكر',
  '1': 'تذكر',

  'فهم': 'فهم',
  'الفهم': 'فهم',
  understand: 'فهم',
  understanding: 'فهم',
  comprehension: 'فهم',
  '2': 'فهم',

  'تطبيق': 'تطبيق',
  'التطبيق': 'تطبيق',
  apply: 'تطبيق',
  applying: 'تطبيق',
  application: 'تطبيق',
  '3': 'تطبيق',

  'تحليل': 'تحليل',
  'التحليل': 'تحليل',
  analyze: 'تحليل',
  analyzing: 'تحليل',
  analysis: 'تحليل',
  '4': 'تحليل',

  'تقييم': 'تقييم',
  'التقييم': 'تقييم',
  'تقويم': 'تقييم',
  'التقويم': 'تقييم',
  evaluate: 'تقييم',
  evaluating: 'تقييم',
  evaluation: 'تقييم',
  '5': 'تقييم',

  'ابتكار': 'ابتكار',
  'الابتكار': 'ابتكار',
  'إبداع': 'ابتكار',
  'ابداع': 'ابتكار',
  'الإبداع': 'ابتكار',
  'الابداع': 'ابتكار',
  'تركيب': 'ابتكار',
  'التركيب': 'ابتكار',
  create: 'ابتكار',
  creating: 'ابتكار',
  synthesis: 'ابتكار',
  '6': 'ابتكار',
})

const HEX_BY_KEY = Object.freeze(
  Object.fromEntries(BLOOM_LEVELS.map((b) => [b.key, b.hex]))
)

const UI_COLOR_BY_KEY = Object.freeze(
  Object.fromEntries(BLOOM_LEVELS.map((b) => [b.key, b.color]))
)

export function normalizeBloomLevel(value, fallback = null) {
  if (value === null || value === undefined) return fallback
  const raw = String(value).trim()
  if (!raw) return fallback
  if (BLOOM_ALIASES[raw]) return BLOOM_ALIASES[raw]
  const low = raw.toLowerCase()
  if (BLOOM_ALIASES[low]) return BLOOM_ALIASES[low]
  for (const [alias, canonical] of Object.entries(BLOOM_ALIASES)) {
    if (alias.length >= 3 && (raw.includes(alias) || low.includes(alias))) {
      return canonical
    }
  }
  return fallback
}

export function getBloomLabel(value, fallback = '—') {
  const canonical = normalizeBloomLevel(value, null)
  if (canonical) return canonical
  if (typeof value === 'string' && value.trim()) return value.trim()
  return fallback
}

export function getBloomHexColor(value, fallback = '#6366f1') {
  const canonical = normalizeBloomLevel(value, null)
  return (canonical && HEX_BY_KEY[canonical]) || fallback
}

export function getBloomUiColor(value, fallback = 'primary') {
  const canonical = normalizeBloomLevel(value, null)
  return (canonical && UI_COLOR_BY_KEY[canonical]) || fallback
}

export function createDefaultBloomBlueprint() {
  return BLOOM_LEVELS.map((b) => ({
    name: b.name,
    percentage: b.defaultPercentage,
    color: b.color,
  }))
}

export function normalizeBloomBlueprintList(list) {
  if (!Array.isArray(list) || list.length === 0) {
    return createDefaultBloomBlueprint()
  }
  const byName = new Map()
  for (const item of list) {
    if (!item || typeof item !== 'object') continue
    const canonical = normalizeBloomLevel(item.name || item.key, null)
    if (!canonical) continue
    byName.set(canonical, {
      ...item,
      name: canonical,
      percentage: Number(item.percentage ?? 0),
      color: item.color || UI_COLOR_BY_KEY[canonical] || 'primary',
    })
  }
  return BLOOM_LEVELS.map((b) => (
    byName.get(b.key) || {
      name: b.name,
      percentage: 0,
      color: b.color,
    }
  ))
}
