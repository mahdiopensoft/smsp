/**
 * 100% Offline Arabic Chemical Reactions Search & Formatter.
 */
import { LOCAL_REACTIONS } from '@/utils/chemistryReactionsCatalog'

export { LOCAL_REACTIONS }

export const REACTION_TYPE_OPTIONS = [
  { text: 'جميع التفاعلات', value: 'all' },
  { text: 'اتحاد / تكوين', value: 'synthesis' },
  { text: 'احتراق', value: 'combustion' },
  { text: 'تفكك / انحلال', value: 'decomposition' },
  { text: 'تعادل (حمض + قاعدة)', value: 'neutralization' },
  { text: 'إحلال وترسيب', value: 'displacement' },
  { text: 'أكسدة واختزال', value: 'redox' },
  { text: 'عضوية', value: 'organic' },
  { text: 'حيوية واتزان', value: 'bio' },
]

export function searchLocalReactions(query = '', type = 'all') {
  const q = String(query || '').toLowerCase().replace(/[أإآ]/g, 'ا').trim()
  return LOCAL_REACTIONS.filter((r) => {
    if (type && type !== 'all' && r.type !== type) return false
    if (!q) return true
    const hay = `${r.nameAr} ${r.ce} ${r.typeAr} ${r.conditionsAr} ${r.tags}`
      .toLowerCase()
      .replace(/[أإآ]/g, 'ا')
    return q.split(/\s+/).every((tok) => hay.includes(tok))
  })
}

export function formatReactionLatex(reaction) {
  const cleanCe = String(reaction.ce || '')
    .replace('<=> [', '<=>[')
    .replace('] ', ']')
  return `$$\\ce{${cleanCe}}$$`
}
