<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`معاينة ورقة الإجابة: ${template?.name || ''}`"
    width="880"
    height="88vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="d-flex align-center justify-space-between mb-4 pb-3 border-b flex-wrap gap-2">
      <span class="text-caption text-medium-emphasis">مقاس {{ previewPaperLabel }} قياسي معتمد عالي الدقة 300 DPI</span>
      <div class="d-flex align-center gap-2 flex-wrap">
        <custom-btn
          type="show"
          label="فتح في المصمم"
          icon="mdi-pencil-outline"
          color="primary"
          variant="tonal"
          class="font-weight-bold"
          :click="() => { $emit('edit', template) }"
        />
        <custom-btn
          type="show"
          label="طباعة الورقة"
          icon="mdi-printer"
          color="secondary"
          variant="outlined"
          class="font-weight-bold"
          :click="handlePrint"
        />
        <custom-btn
          type="show"
          label="الانتقال للتصحيح الآلي"
          icon="mdi-play-circle-outline"
          color="primary"
          variant="flat"
          class="font-weight-bold"
          :click="() => { $emit('scan', template?.id) }"
        />
      </div>
    </div>

    <div class="pa-4 bg-surface rounded-xl d-flex justify-center overflow-auto" style="max-height: 600px;">
        <div class="sheet-wrapper" :style="previewWrapperStyle">
          <!-- Mode 1: Yemeni Audit Report Sheet (A4 Full) -->
          <YemeniAuditReportSheet
            v-if="isYemeni && (displayMode === 'audit_a4' || !displayMode)"
            :student-name="templateData?.header?.student_name || 'عمرو عبدالباسط عبدالله قائد الزمر'"
            :seat-number="templateData?.header?.seat_number || '418485'"
            :serial-number="templateData?.header?.serial_number || '148'"
            :exam-subject="templateData?.header?.exam_name || template?.name || 'القرآن الكريم'"
            :exam-year="templateData?.metadata?.academic_year || '1444هـ-2022-2023م'"
            :center-name="templateData?.header?.center_name || 'سالم قطن - معين'"
            :center-code="templateData?.header?.center_code || '164'"
            :envelope-no="templateData?.header?.envelope_no || '2'"
            :governorate="templateData?.header?.governorate || 'أمانة العاصمة'"
            :directorate="templateData?.header?.directorate || 'معين'"
            :barcode-value="templateData?.barcode?.value || '41848501164148'"
            :qr-value="templateData?.qr?.value || 'YE-MOE-1444-418485-SUB1'"
            :mcq-bubble-type="templateData?.questions?.layout?.bubble_type || 'numbers'"
            :tf-bubble-type="templateData?.questions?.layout?.tf_bubble_type || 'arabic'"
            :choices-count="templateData?.questions?.layout?.choices_count || 4"
            :bubble-radius="templateData?.questions?.layout?.bubble_radius_mm || 2.1"
            :show-simulated-handwriting="templateData?.instructions?.show_simulated_handwriting || false"
            :total-questions="templateData?.questions?.metadata?.num_questions || template?.total_mcq || 50"
            :sections="templateData?.questions?.sections"
            :columns-count="templateData?.questions?.layout?.columns_count || 4"
            :row-spacing="templateData?.questions?.layout?.row_spacing_mm || 5.4"
          />

          <!-- Mode 2: Unified Official Answer Sheet (School AR/EN, University, Institute) -->
          <YemeniMinistrySheet
            v-else
            layout-mode="compact_a5"
            :republic-name="templateData?.header?.institution_name?.split('—')[0]?.trim() || activeProfile.defaults.institution_name.split('—')[0]?.trim()"
            :ministry-name="templateData?.header?.institution_name?.split('—')[1]?.trim() || activeProfile.defaults.institution_name.split('—')[1]?.trim() || ''"
            :sector-name="templateData?.header?.sub_title || activeProfile.defaults.sub_title"
            :exam-stage-title="templateData?.header?.exam_stage_title || activeProfile.defaults.exam_stage_title"
            :exam-subject="templateData?.header?.exam_name || template?.name || activeProfile.defaults.exam_name"
            :exam-year="templateData?.metadata?.academic_year || activeProfile.defaults.academic_year"
            :student-name="templateData?.header?.student_name || 'عمرو عبدالباسط عبدالله قائد الزمر'"
            :seat-number="templateData?.header?.seat_number || '418485'"
            :serial-number="templateData?.header?.serial_number || '148'"
            :label-seat-number="activeProfile.sheetLabels?.seatNumber || activeProfile.labels.seatNumber"
            :label-serial-number="activeProfile.sheetLabels?.serialNumber || activeProfile.labels.serialNumber"
            :label-subject="activeProfile.sheetLabels?.examSubject || activeProfile.labels.examSubject"
            :label-center="activeProfile.sheetLabels?.centerName || activeProfile.labels.centerName"
            :label-center-code="activeProfile.sheetLabels?.centerCode || activeProfile.labels.centerCode"
            :label-governorate="activeProfile.sheetLabels?.area1 || activeProfile.labels.area1"
            :label-directorate="activeProfile.sheetLabels?.area2 || activeProfile.labels.area2"
            :primary-color="templateData?.header?.primary_color || activeProfile.themeColor"
            :emblem-type="templateData?.header?.emblem_type || activeProfile.defaultEmblem || 'republic_eagle'"
            :custom-logo="previewEmblemLogo"
            :show-emblem="templateData?.header?.show_emblem !== false"
            :center-name="templateData?.header?.center_name || activeProfile.defaults.center_name"
            :center-code="templateData?.header?.center_code || activeProfile.defaults.center_code"
            :envelope-no="templateData?.header?.envelope_no || '2'"
            :governorate="templateData?.header?.governorate || activeProfile.defaults.governorate"
            :directorate="templateData?.header?.directorate || activeProfile.defaults.directorate"
            :barcode-value="templateData?.barcode?.value || '41848501164148'"
            :qr-value="templateData?.qr?.value || 'YE-MOE-1444-418485-SUB1'"
            :instruction1="templateData?.instructions?.rule1"
            :instruction2="templateData?.instructions?.rule2"
            :instruction3="templateData?.instructions?.rule3"
            :instruction4="templateData?.instructions?.rule4"
            :instruction-correct-label="templateData?.instructions?.correct_label"
            :total-questions="effectiveQuestionsCount"
            :sections="templateData?.questions?.sections"
            :columns-count="templateData?.questions?.layout?.columns_count || 4"
            :row-spacing="templateData?.questions?.layout?.row_spacing_mm || 5.4"
            :bubble-radius="templateData?.questions?.layout?.bubble_radius_mm || 2.1"
            :question-direction="effectiveDirection"
            :mcq-bubble-type="templateData?.questions?.layout?.bubble_type || (effectiveDirection === 'ltr' ? 'letters' : 'numbers')"
            :tf-bubble-type="templateData?.questions?.layout?.tf_bubble_type || (effectiveDirection === 'ltr' ? 'english' : 'arabic')"
            :choices-count="templateData?.questions?.layout?.choices_count || 4"
          />
        </div>
      </div>
  </custom-dialog>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { printOmrElement } from '../../utils/omrPrint'
import { getProfileById } from '../composables/useInstitutionProfiles'

const props = defineProps<{
  modelValue: boolean
  template: any
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', val: boolean): void
  (e: 'edit', template: any): void
  (e: 'scan', templateId: number | string): void
}>()

const YemeniMinistrySheet = defineAsyncComponent(() =>
  import('@/components/omr_templates/YemeniMinistrySheet.vue')
)
const YemeniAuditReportSheet = defineAsyncComponent(() =>
  import('@/components/omr_templates/YemeniAuditReportSheet.vue')
)

const templateData = computed(() => props.template?.template_data || {})
const displayMode = computed(() => templateData.value?.display_mode)
const activeProfile = computed(() => getProfileById(templateData.value?.institution_type || props.template?.institution_type))

const previewEmblemLogo = computed<string>(() => {
  const h = templateData.value?.header
  if (!h) return ''
  const instType = templateData.value?.institution_type || props.template?.institution_type || 'school'
  if (instType === 'university' || h.emblem_type === 'university_seal') {
    return h.university_logo || ''
  }
  if (instType === 'institute' || h.emblem_type === 'institute_seal') {
    return h.institute_logo || ''
  }
  if (instType === 'school' || h.emblem_type === 'republic_eagle') {
    return h.school_logo || ''
  }
  return h.custom_logo || ''
})

const effectiveDirection = computed<'rtl' | 'ltr'>(() => {
  const td = templateData.value || {}
  const dir = String(td?.questions?.layout?.layout_direction || '').toLowerCase()
  if (dir === 'ltr' || dir === 'rtl') return dir
  const name = String(props.template?.name || '').toLowerCase()
  if (td.source_type === 'external_calibrated' || name.includes('ltr') || name.includes('english') || name.includes('إنجليز')) return 'ltr'
  return activeProfile.value.defaultDirection || 'rtl'
})

const effectiveQuestionsCount = computed(() => {
  const td = templateData.value || {}
  const fromMeta = Number(td?.questions?.metadata?.num_questions || 0)
  const fromMcqList = Array.isArray(td?.mcq_questions) ? td.mcq_questions.length : 0
  const fromProp = Number(props.template?.total_mcq || td?.total_mcq || 0)
  return fromMeta || fromMcqList || fromProp || 50
})

const isYemeni = computed(() => {
  const t = props.template
  if (!t) return false
  const td = templateData.value || {}
  if (td.source_type === 'external_calibrated') return false
  const dir = String(td?.questions?.layout?.layout_direction || '').toLowerCase()
  if (dir === 'ltr') return false
  const name = t.name || ''
  const tId = t.template_id || td?.template_id || ''
  return name.includes('وزارة التربية') || name.includes('الثانوية') || tId === 'YEMEN_MINISTRY_50' || td.display_mode === 'compact_a5' || td.display_mode === 'audit_a4'
})

const previewPaperLabel = computed(() => {
  if (isYemeni.value && displayMode.value === 'compact_a5') return 'A5'
  const raw = String(templateData.value?.paper_size || templateData.value?.paper?.size || '').toUpperCase()
  if (raw === 'A5' || raw === 'A3' || raw === 'A4') return raw
  return 'A4'
})

const previewWrapperStyle = computed(() => {
  const isA5 = isYemeni.value && displayMode.value === 'compact_a5'
  const isAuditA4 = isYemeni.value && (displayMode.value === 'audit_a4' || !displayMode.value)
  const widthMm = isA5 ? 210 : 210
  const heightMm = isA5 ? 148.5 : 297
  const scale = isAuditA4 ? 0.72 : (isA5 ? 0.95 : 0.68)

  return {
    width: `${widthMm}mm`,
    minWidth: `${widthMm}mm`,
    height: `${heightMm}mm`,
    minHeight: `${heightMm}mm`,
    transform: `scale(${scale})`,
    transformOrigin: 'top center',
    marginBottom: `calc(-${heightMm}mm * ${1 - scale})`,
    backgroundColor: '#ffffff',
    boxShadow: '0 8px 28px rgba(0,0,0,0.12)',
    borderRadius: '4px',
    overflow: 'hidden',
  }
})

async function handlePrint() {
  const svgEl = document.querySelector('.sheet-wrapper svg') as SVGGraphicsElement
  if (svgEl) {
    await printOmrElement(svgEl, {
      title: props.template?.name || 'OMR_Sheet',
      isA5: isYemeni.value && displayMode.value === 'compact_a5',
    })
  } else {
    window.print()
  }
}
</script>
