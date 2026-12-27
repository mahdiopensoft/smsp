/**
 * Exact integer question-count distribution helpers for Exam Create Wizard.
 *
 * Keeps the user experience strictly count-based ("بالسؤال / بالحبة", step=1),
 * enforces real PostgreSQL bank capacity caps, and computes exact percentages
 * summing to 100% automatically for backward compatibility with backend APIs.
 */

export function normalizeTypeKey(item) {
  const raw = String(item?.value || item?.id || item || '').trim().toLowerCase()
  if (raw === 'mcq' || raw === 'single choice' || raw === 'single_choice') return 'single_choice'
  if (raw === 'tf' || raw === 'true/false' || raw === 'true_false') return 'true_false'
  if (raw === 'multiple choice' || raw === 'multiple_choice') return 'multiple_choice'
  if (raw === 'fill in the blanks' || raw === 'fill_blanks') return 'fill_blanks'
  if (raw === 'case study' || raw === 'case_study') return 'case_study'
  return raw
}

export function normalizeDifficultyKey(item) {
  const name = String(item?.name || item?.key || item || '').trim().toLowerCase()
  if (name === 'easy' || name.includes('سهل')) return 'easy'
  if (name === 'medium' || name.includes('متوسط')) return 'medium'
  if (name === 'hard' || name.includes('صعب')) return 'hard'
  return name
}

export function normalizeBloomKey(item) {
  const raw = String(item?.value || item?.id || item?.key || item?.name || item || '').trim().toLowerCase()
  if (raw.includes('remember') || raw.includes('تذكر')) return 'تذكر'
  if (raw.includes('understand') || raw.includes('فهم')) return 'فهم'
  if (raw.includes('apply') || raw.includes('تطبيق')) return 'تطبيق'
  if (raw.includes('analy') || raw.includes('تحليل')) return 'تحليل'
  if (raw.includes('evaluat') || raw.includes('تقييم') || raw.includes('تقويم')) return 'تقييم'
  if (raw.includes('creat') || raw.includes('ابتكار') || raw.includes('تركيب') || raw.includes('إبداع')) return 'ابتكار'
  return raw
}

/**
 * Water-filling capacity-aware equal distribution with optional Pin/Lock support.
 *
 * - Locked items (`isLocked(item) === true`) keep their exact integer `count`
 *   (still clamped to their real capacity `cap`).
 * - Remaining budget (`total - sum(locked)`) is distributed as evenly as possible
 *   across unlocked items without ever exceeding each item's capacity.
 */
export function distributeByCapacity(total, items, getCap, isLocked = null) {
  const target = Math.max(0, Math.round(Number(total) || 0))
  const list = Array.isArray(items) ? items : []
  const caps = list.map((it) => Math.max(0, Math.floor(Number(getCap(it)) || 0)))
  const counts = list.map(() => 0)
  const lockedFlags = list.map((it) => (typeof isLocked === 'function' ? Boolean(isLocked(it)) : Boolean(it?.locked)))

  let remaining = target
  for (let i = 0; i < list.length; i += 1) {
    if (lockedFlags[i]) {
      const pinned = Math.min(Math.max(0, Math.round(Number(list[i]?.count) || 0)), caps[i], remaining)
      counts[i] = pinned
      remaining -= pinned
    }
  }

  while (remaining > 0) {
    const eligible = []
    for (let i = 0; i < list.length; i += 1) {
      if (!lockedFlags[i] && counts[i] < caps[i]) eligible.push(i)
    }
    if (eligible.length === 0) break

    const share = Math.floor(remaining / eligible.length)
    if (share >= 1) {
      let assigned = 0
      for (const idx of eligible) {
        const give = Math.min(share, caps[idx] - counts[idx])
        counts[idx] += give
        assigned += give
      }
      remaining -= assigned
      if (assigned === 0) break
    } else {
      eligible.sort((a, b) => (caps[b] - counts[b]) - (caps[a] - counts[a]))
      for (const idx of eligible) {
        if (remaining <= 0) break
        counts[idx] += 1
        remaining -= 1
      }
    }
  }

  return { counts, unallocated: remaining }
}

/**
 * Convert integer counts to integer percentages summing to EXACTLY 100
 * (or all 0 when total count is 0), using the largest-remainder method.
 */
export function countsToPercentages(counts) {
  const arr = (Array.isArray(counts) ? counts : []).map((c) => Math.max(0, Math.round(Number(c) || 0)))
  const total = arr.reduce((s, c) => s + c, 0)
  if (total <= 0) return arr.map(() => 0)

  const exact = arr.map((c) => (c * 100) / total)
  const floors = exact.map((e) => Math.floor(e))
  let remainder = 100 - floors.reduce((s, v) => s + v, 0)

  const order = exact
    .map((e, i) => ({ i, frac: e - floors[i], c: arr[i] }))
    .filter((o) => o.c > 0)
    .sort((a, b) => b.frac - a.frac || b.c - a.c || a.i - b.i)

  for (let k = 0; k < order.length && remainder > 0; k += 1) {
    floors[order[k].i] += 1
    remainder -= 1
  }
  return floors
}

/**
 * Convert saved percentages back into integer counts summing to `totalTarget`,
 * optionally clamped to per-item capacities via water-filling overflow.
 */
export function percentagesToCounts(items, totalTarget, getCap = null) {
  const list = Array.isArray(items) ? items : []
  const target = Math.max(0, Math.round(Number(totalTarget) || 0))
  if (!list.length || target <= 0) return list.map(() => 0)

  const pctSum = list.reduce((s, it) => s + Math.max(0, Number(it?.percentage) || 0), 0)
  if (pctSum <= 0) return list.map(() => 0)

  const exact = list.map((it) => (Math.max(0, Number(it?.percentage) || 0) * target) / pctSum)
  const counts = exact.map((e) => Math.floor(e))
  let rem = target - counts.reduce((s, v) => s + v, 0)

  const order = exact
    .map((e, i) => ({ i, frac: e - counts[i] }))
    .sort((a, b) => b.frac - a.frac || a.i - b.i)

  for (let k = 0; k < order.length && rem > 0; k += 1) {
    counts[order[k].i] += 1
    rem -= 1
  }

  if (typeof getCap === 'function') {
    let overflow = 0
    const caps = list.map((it) => Math.max(0, Math.floor(Number(getCap(it)) || 0)))
    for (let i = 0; i < counts.length; i += 1) {
      if (counts[i] > caps[i]) {
        overflow += counts[i] - caps[i]
        counts[i] = caps[i]
      }
    }
    if (overflow > 0) {
      const remList = list.map((_, i) => i)
      remList.sort((a, b) => (caps[b] - counts[b]) - (caps[a] - counts[a]))
      for (const idx of remList) {
        if (overflow <= 0) break
        const spare = caps[idx] - counts[idx]
        if (spare > 0) {
          const take = Math.min(spare, overflow)
          counts[idx] += take
          overflow -= take
        }
      }
    }
  }

  return counts
}

/**
 * Clamp a user-entered count strictly to BOTH:
 *   1) real item capacity (`0 <= val <= itemCap`)
 *   2) remaining exam budget (`othersSum + val <= totalTarget`)
 */
export function clampCount(requested, itemCap, othersSum, totalTarget) {
  const cleanReq = Math.max(0, Math.round(Number(requested) || 0))
  const safeCap = Math.max(0, Math.floor(Number(itemCap) || 0))
  const maxForTotal = Math.max(0, Math.round(Number(totalTarget) || 0) - Math.max(0, Math.round(Number(othersSum) || 0)))
  return Math.min(cleanReq, safeCap, maxForTotal)
}

/**
 * Apply an array of integer counts onto a blueprint list in-place, updating BOTH
 * `item.count` and auto-computed `item.percentage` (summing to 100%).
 */
export function applyCountsToList(list, counts) {
  if (!Array.isArray(list)) return
  const pcts = countsToPercentages(counts)
  list.forEach((item, idx) => {
    item.count = Math.max(0, Math.round(Number(counts[idx]) || 0))
    item.percentage = pcts[idx] ?? 0
  })
}

export function sumCounts(list) {
  if (!Array.isArray(list)) return 0
  return list.reduce((s, it) => s + Math.max(0, Math.round(Number(it?.count) || 0)), 0)
}
