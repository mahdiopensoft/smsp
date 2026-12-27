/**
 * Composable managing real PostgreSQL bank availability & exact integer
 * question-count allocation ("بالحبة", step=1) for ExamCreateView.
 */
import { computed, ref } from 'vue'
import { examsService } from '@/services/examsService'
import {
  applyCountsToList,
  clampCount,
  distributeByCapacity,
  normalizeBloomKey,
  normalizeDifficultyKey,
  normalizeTypeKey,
  percentagesToCounts,
  sumCounts,
} from '../utils/exactSpecDistribution'

export function useExactBankAvailability({
  exam,
  blueprint,
  modelsMode,
  modelGroups,
  currentUnitGroup,
  currentTypeGroup,
  bloomEnabled,
  getUnitApprovedQuestionsCountFallback,
  notify,
}) {
  const bankAvailability = ref(null)
  const availabilityLoading = ref(false)
  let refreshTimer = null
  let latestReqId = 0

  const targetQuestionsCount = computed(() => Math.max(0, Math.round(Number(exam.value?.questionsCount) || 0)))
  const subjectUnitsCount = computed(() => (blueprint.value?.units || []).length)
  const hasSelectedSubject = computed(() => Boolean(
    (exam.value?.institution_type === 'school' && exam.value?.subjectId)
    || (exam.value?.institution_type === 'university' && exam.value?.semesterSubjectId)
    || (exam.value?.institution_type === 'institute' && exam.value?.instituteSubjectId)
  ))

  const getUnitAvailable = (unit) => {
    if (!unit || unit.isExcluded) return 0
    const map = bankAvailability.value?.byUnit
    if (map && Object.prototype.hasOwnProperty.call(map, String(unit.id))) {
      return Math.max(0, Number(map[String(unit.id)]) || 0)
    }
    if (typeof unit.approvedQuestionsCount === 'number') {
      return Math.max(0, unit.approvedQuestionsCount)
    }
    return Math.max(0, Number(getUnitApprovedQuestionsCountFallback(unit.id)) || 0)
  }

  const getDifficultyAvailable = (level) => {
    const map = bankAvailability.value?.byDifficulty
    if (!map) return 0
    return Math.max(0, Number(map[normalizeDifficultyKey(level)]) || 0)
  }

  const getBloomAvailable = (level) => {
    const map = bankAvailability.value?.byBloom
    if (!map) return 0
    const key = normalizeBloomKey(level)
    if (Object.prototype.hasOwnProperty.call(map, key)) return Math.max(0, Number(map[key]) || 0)
    const fallback = { 'تذكر': 'remember', 'فهم': 'understand', 'تطبيق': 'apply', 'تحليل': 'analyze', 'تقييم': 'evaluate', 'ابتكار': 'create' }[key]
    return Math.max(0, Number(map[fallback]) || 0)
  }

  const getTypeAvailable = (qType) => {
    const map = bankAvailability.value?.byType
    if (!map) return 0
    return Math.max(0, Number(map[normalizeTypeKey(qType)]) || 0)
  }

  const buildAvailabilityPayload = (selectedUnitIds = []) => {
    const effectiveSubjectId = exam.value?.subjectId || exam.value?.semesterSubjectId || exam.value?.instituteSubjectId || null
    return {
      subjectId: effectiveSubjectId,
      semesterSubjectId: exam.value?.semesterSubjectId || null,
      instituteSubjectId: exam.value?.instituteSubjectId || null,
      institution_type: exam.value?.institution_type || 'school',
      stageId: exam.value?.stageId || null,
      classTrackId: exam.value?.classTrackId || null,
      yearId: exam.value?.yearId || null,
      exclude_previously_used: Boolean(exam.value?.exclude_previously_used),
      selected_unit_ids: selectedUnitIds,
      blueprint: { units: [] },
    }
  }

  const getSelectedUnitIds = (unitsList) =>
    (Array.isArray(unitsList) ? unitsList : [])
      .filter(u => u && !u.isExcluded && ((Number(u.count) || 0) > 0 || (Number(u.percentage) || 0) > 0))
      .map(u => u.id)

  const syncAllCountsToTarget = (preferCapacityFill = false) => {
    const target = targetQuestionsCount.value
    if (target <= 0) return

    // 1. Units (uniform)
    const units = blueprint.value?.units || []
    if (units.length) {
      const hasCounts = units.some(u => typeof u.count === 'number')
      const uCounts = (preferCapacityFill || !hasCounts)
        ? distributeByCapacity(target, units, getUnitAvailable).counts
        : percentagesToCounts(units, target, getUnitAvailable)
      applyCountsToList(units, uCounts)
    }

    // 2. Difficulty (uniform)
    const diffs = blueprint.value?.difficulty || []
    if (diffs.length) {
      const dRes = distributeByCapacity(target, diffs, getDifficultyAvailable)
      if (bankAvailability.value) {
        const curSum = sumCounts(diffs)
        const exceeds = diffs.some(d => (Number(d.count) || 0) > getDifficultyAvailable(d))
        if (preferCapacityFill || curSum !== target || exceeds) {
          applyCountsToList(diffs, dRes.counts)
        }
      } else {
        applyCountsToList(diffs, percentagesToCounts(diffs, target))
      }
    }

    // 3. Bloom
    const blooms = blueprint.value?.bloom || []
    if (blooms.length && bloomEnabled.value) {
      const bRes = distributeByCapacity(target, blooms, getBloomAvailable)
      if (bankAvailability.value) {
        const curSum = sumCounts(blooms)
        const exceeds = blooms.some(b => (Number(b.count) || 0) > getBloomAvailable(b))
        if (preferCapacityFill || curSum !== target || exceeds) {
          applyCountsToList(blooms, bRes.counts)
        }
      } else {
        applyCountsToList(blooms, percentagesToCounts(blooms, target))
      }
    }

    // 4. Question types (uniform)
    const types = blueprint.value?.types || []
    if (types.length) {
      const tRes = distributeByCapacity(target, types, getTypeAvailable)
      if (bankAvailability.value) {
        const curSum = sumCounts(types)
        const exceeds = types.some(t => (Number(t.count) || 0) > getTypeAvailable(t))
        if (preferCapacityFill || curSum !== target || exceeds) {
          applyCountsToList(types, tRes.counts)
        }
      } else {
        applyCountsToList(types, percentagesToCounts(types, target))
      }
    }
  }

  const stampUnitCountsFromMap = (byUnit) => {
    if (!byUnit) return
    const apply = (list) => {
      if (!Array.isArray(list)) return
      list.forEach(u => {
        if (u && u.id != null) {
          u.approvedQuestionsCount = Math.max(0, Number(byUnit[String(u.id)]) || 0)
        }
      })
    }
    apply(blueprint.value?.units)
    if (Array.isArray(modelGroups.value)) {
      modelGroups.value.forEach(g => apply(g.units))
    }
  }

  const clampNonUnitDimensionsToAvailability = () => {
    if (!bankAvailability.value) return []
    const adjusted = []
    const clampList = (list, getCap, dimLabel) => {
      if (!Array.isArray(list) || !list.length) return
      let changed = false
      const nextCounts = list.map((item) => {
        const cur = Math.max(0, Math.round(Number(item?.count) || 0))
        const cap = getCap(item)
        if (cur > cap) {
          changed = true
          adjusted.push(`${dimLabel} «${item.name}»: ${cur} → ${cap}`)
          return cap
        }
        return cur
      })
      if (changed) {
        applyCountsToList(list, nextCounts)
      }
    }
    clampList(blueprint.value?.difficulty, getDifficultyAvailable, 'الصعوبة')
    if (bloomEnabled.value) {
      clampList(blueprint.value?.bloom, getBloomAvailable, 'بلوم')
    }
    clampList(getActiveTypesList(), getTypeAvailable, 'النوع')
    return adjusted
  }

  const fetchBankAvailability = async ({ selectedUnitIds = null, autoBalance = false } = {}) => {
    if (!hasSelectedSubject.value) {
      bankAvailability.value = null
      return null
    }
    const reqId = ++latestReqId
    availabilityLoading.value = true
    try {
    const unitIds = selectedUnitIds !== null
        ? selectedUnitIds
        : getSelectedUnitIds(blueprint.value?.units)
      // Explicit contract: when no units are selected on initial load, pass `null` ("all_units")
      const apiUnitIds = (selectedUnitIds === null && unitIds.length === 0) ? null : unitIds
      const res = await examsService.getBankAvailability(buildAvailabilityPayload(apiUnitIds))
      if (reqId !== latestReqId) return null
      bankAvailability.value = res
      stampUnitCountsFromMap(res?.byUnit)
      if (autoBalance) {
        syncAllCountsToTarget(true)
        const allUnits = blueprint.value?.units || []
        const assignedIds = getSelectedUnitIds(allUnits)
        if (selectedUnitIds === null && allUnits.length > 0 && assignedIds.length > 0 && assignedIds.length < allUnits.length) {
          const scopedRes = await examsService.getBankAvailability(buildAvailabilityPayload(assignedIds))
          if (reqId === latestReqId && scopedRes) {
            bankAvailability.value = scopedRes
            stampUnitCountsFromMap(scopedRes.byUnit)
            syncAllCountsToTarget(true)
          }
        }
      } else {
        const adjusted = clampNonUnitDimensionsToAvailability()
        if (adjusted.length && typeof notify === 'function') {
          notify(`تم تعديل القيم تلقائياً لتطابق رصيد الوحدات المختارة: ${adjusted.join('، ')}.`, 'info')
        }
      }
      return res
    } catch (err) {
      console.error('Failed to load bank availability:', err)
      if (reqId === latestReqId) {
        bankAvailability.value = null
      }
      return null
    } finally {
      if (reqId === latestReqId) availabilityLoading.value = false
    }
  }

  const scheduleScopedAvailabilityRefresh = (unitsList) => {
    if (refreshTimer) clearTimeout(refreshTimer)
    refreshTimer = setTimeout(() => {
      const unitIds = getSelectedUnitIds(unitsList)
      fetchBankAvailability({ selectedUnitIds: unitIds, autoBalance: false })
    }, 150)
  }

  const getActiveUnitsList = () => {
    if (modelsMode.value === 'advanced' && currentUnitGroup.value) {
      if ((!currentUnitGroup.value.units || !currentUnitGroup.value.units.length) && blueprint.value?.units?.length) {
        currentUnitGroup.value.units = JSON.parse(JSON.stringify(blueprint.value.units))
      }
      return currentUnitGroup.value.units || []
    }
    return blueprint.value?.units || []
  }

  const getActiveTypesList = () => {
    if (modelsMode.value === 'advanced' && currentTypeGroup.value) {
      if ((!currentTypeGroup.value.types || !currentTypeGroup.value.types.length) && blueprint.value?.types?.length) {
        currentTypeGroup.value.types = JSON.parse(JSON.stringify(blueprint.value.types))
      }
      return currentTypeGroup.value.types || []
    }
    return blueprint.value?.types || []
  }

  const setExactCountInList = (list, index, requestedCount, getCap) => {
    if (!Array.isArray(list) || index < 0 || index >= list.length) return
    if (list[index]?.locked) return
    const target = targetQuestionsCount.value
    const cap = getCap(list[index])
    const othersSum = list.reduce((s, it, i) => (i === index ? s : s + Math.max(0, Math.round(Number(it?.count) || 0))), 0)
    const nextVal = clampCount(requestedCount, cap, othersSum, target)
    const nextCounts = list.map((it, i) => (i === index ? nextVal : Math.max(0, Math.round(Number(it?.count) || 0))))
    applyCountsToList(list, nextCounts)
  }

  const toggleItemLock = (item) => {
    if (!item) return
    item.locked = !item.locked
  }

  const distributeEquallyByCapacity = (list, getCap, label = 'العناصر') => {
    if (!Array.isArray(list) || !list.length) return
    const target = targetQuestionsCount.value
    const { counts, unallocated } = distributeByCapacity(target, list, getCap)
    applyCountsToList(list, counts)
    if (unallocated > 0 && typeof notify === 'function') {
      notify(
        `تم توزيع ${target - unallocated} سؤالاً حسب الرصيد المتاح في ${label}. يوجد عجز فعلي قدره ${unallocated} سؤال.`,
        'warning'
      )
    }
  }

  const getStep2ValidationError = () => {
    const target = targetQuestionsCount.value
    const activeUnits = getActiveUnitsList()
    const uSum = sumCounts(activeUnits)
    if (uSum !== target) {
      return { tab: 0, title: 'توزيع الوحدات غير مكتمل', message: `مجموع أسئلة الوحدات (${uSum}) يجب أن يساوي عدد أسئلة الاختبار (${target}) تماماً.` }
    }
    const overUnit = activeUnits.find(u => (Number(u.count) || 0) > getUnitAvailable(u))
    if (overUnit) {
      return { tab: 0, title: 'تجاوز رصيد الوحدة', message: `الوحدة «${overUnit.name}» مطلوب منها (${overUnit.count}) سؤال والمتاح المعتمد (${getUnitAvailable(overUnit)}) فقط.` }
    }

    if (modelsMode.value !== 'advanced') {
      const diffs = blueprint.value?.difficulty || []
      const dSum = sumCounts(diffs)
      if (dSum !== target) {
        return { tab: 1, title: 'توزيع الصعوبة غير مكتمل', message: `مجموع أسئلة مستويات الصعوبة (${dSum}) يجب أن يساوي (${target}) تماماً.` }
      }
      const overDiff = diffs.find(d => (Number(d.count) || 0) > getDifficultyAvailable(d))
      if (overDiff) {
        return { tab: 1, title: 'تجاوز رصيد الصعوبة', message: `مستوى «${overDiff.name}» مطلوب منه (${overDiff.count}) سؤال والمتاح (${getDifficultyAvailable(overDiff)}) فقط.` }
      }
    }

    if (bloomEnabled.value) {
      const blooms = blueprint.value?.bloom || []
      const bSum = sumCounts(blooms)
      if (bSum !== target) {
        return { tab: 2, title: 'توزيع بلوم غير مكتمل', message: `مجموع أسئلة مستويات بلوم (${bSum}) يجب أن يساوي (${target}) تماماً.` }
      }
      const overBloom = blooms.find(b => (Number(b.count) || 0) > getBloomAvailable(b))
      if (overBloom) {
        return { tab: 2, title: 'تجاوز رصيد بلوم', message: `مستوى «${overBloom.name}» مطلوب منه (${overBloom.count}) سؤال والمتاح (${getBloomAvailable(overBloom)}) فقط.` }
      }
    }

    const activeTypes = getActiveTypesList()
    const tSum = sumCounts(activeTypes)
    if (tSum !== target) {
      return { tab: 3, title: 'توزيع أنواع الأسئلة غير مكتمل', message: `مجموع أسئلة الأنواع (${tSum}) يجب أن يساوي (${target}) تماماً.` }
    }
    const overType = activeTypes.find(t => (Number(t.count) || 0) > getTypeAvailable(t))
    if (overType) {
      return { tab: 3, title: 'تجاوز رصيد نوع السؤال', message: `نوع «${overType.name}» مطلوب منه (${overType.count}) سؤال والمتاح (${getTypeAvailable(overType)}) فقط.` }
    }

    return null
  }

  return {
    bankAvailability,
    availabilityLoading,
    subjectUnitsCount,
    hasSelectedSubject,
    getUnitAvailable,
    getDifficultyAvailable,
    getBloomAvailable,
    getTypeAvailable,
    fetchBankAvailability,
    scheduleScopedAvailabilityRefresh,
    syncAllCountsToTarget,
    setExactCountInList,
    toggleItemLock,
    distributeEquallyByCapacity,
    getActiveUnitsList,
    getActiveTypesList,
    getStep2ValidationError,
    sumCounts,
  }
}
