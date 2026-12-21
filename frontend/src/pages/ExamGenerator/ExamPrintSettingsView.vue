<template>
  <div class="exam-print-settings-page">
    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- FILTER BAR (Standard System Component)                  -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <filter-fields
      label="بحث وتصفية إعدادات الطباعة والمظاريف"
      class="main-card border-0 pa-5 rounded-2xl mb-6"
    >
      <v-row class="align-center filter-row">
        <auto-list
          v-model="filterScope"
          name="LocalTextOption"
          :objects="filterScopeOptions"
          cols="4"
          label="نطاق التطبيق"
          icon="layers-triple-outline"
          :add="false"
          :clearable="false"
          hide-details
          @update:model-value="applyFilters"
        />
        <custom-text-field
          v-model="searchQuery"
          cols="4"
          label="بحث باسم ملف الإعدادات"
          icon="magnify"
          hide-details
          @keyup.enter="applyFilters"
        />
        <v-col cols="auto" class="d-flex align-center gap-2 py-2">
          <custom-btn
            type="show"
            label="عرض"
            color="primary"
            :click="applyFilters"
          />
          <custom-btn
            type="cancel_filter"
            label="إلغاء الفلترة"
            variant="tonal"
            color="error"
            :click="resetFilters"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- UNIFIED CUSTOM DATA TABLE (Standard System Component)   -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <div class="main-card rounded-2xl mb-8" style="overflow-x: auto;">
      <custom-data-table
        :headers="headers"
        :items="tableItems"
        :getData="loadProfiles"
        :customLoading="loading"
        :editItem="openEditDialog"
        :actionList="buildRowActions"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :showSelect="false"
        class="bg-transparent"
      >
        <template #header-actions>
          <custom-btn
            type="add"
            label="إضافة إعداد جديد"
            icon="mdi-plus"
            color="primary"
            :click="openCreateDialog"
          />
        </template>

        <template #item-slot="{ item, key }">
          <!-- Name + Description (Display only, no click action) -->
          <template v-if="key === 'name'">
            <div class="py-2">
              <div class="font-weight-bold text-body-2">
                {{ item.name }}
              </div>
              <div v-if="item.description" class="text-caption text-medium-emphasis mt-1 profile-desc-line">
                {{ item.description }}
              </div>
            </div>
          </template>

          <!-- Scope -->
          <template v-else-if="key === 'scope_mode'">
            <v-chip
              size="small"
              :color="scopeColor(item.scope_mode)"
              variant="tonal"
              class="font-weight-bold"
            >
              {{ scopeLabel(item.scope_mode) }}
            </v-chip>
          </template>

          <!-- Envelope Capacity -->
          <template v-else-if="key === 'envelope_capacity'">
            <span class="font-weight-bold text-body-2">
              {{ item.envelope_capacity }} ورقة / مظروف
            </span>
          </template>

          <!-- Reserve Policy -->
          <template v-else-if="key === 'reserve_summary'">
            <v-chip
              size="small"
              :color="item.reserve_mode === 'none' || !item.reserve_value ? 'secondary' : 'warning'"
              variant="tonal"
              class="font-weight-bold"
            >
              {{ formatReserve(item) }}
            </v-chip>
          </template>

          <!-- Pause Boundary -->
          <template v-else-if="key === 'center_boundary_mode'">
            <span class="text-body-2 text-medium-emphasis">
              {{ formatBoundary(item.center_boundary_mode) }}
            </span>
          </template>

          <!-- Paper Specs -->
          <template v-else-if="key === 'paper_specs'">
            <span class="text-caption font-weight-bold">
              {{ formatLayout(item.question_paper_layout) }} ({{ item.export_dpi }} DPI) · OMR {{ item.omr_sheet_size }}
            </span>
          </template>

          <!-- Default Status / Set Default Action -->
          <template v-else-if="key === 'is_default'">
            <div class="d-flex align-center justify-center">
              <v-chip
                v-if="item.is_default"
                color="success"
                variant="tonal"
                size="small"
                class="font-weight-bold px-3"
              >
                <v-icon start size="14">mdi-check-circle</v-icon>
                افتراضي
              </v-chip>
              <custom-btn
                type="show"
                label="تعيين كافتراضي"
                icon=""
                color="primary"
                variant="tonal"
                v-else
                class="font-weight-bold text-caption rounded-pill px-3"
                :loading="togglingDefaultId === item.id"
                :click="() => { makeDefault(item) }"
              />
            </div>
          </template>
        </template>
      </custom-data-table>
    </div>

    <!-- Add / Edit / View Profile Dialog -->
    <PrintProfileFormDialog
      v-model="formDialog"
      :form="form"
      :options="selectOptions"
      :saving="saving"
      :readonly="formReadonly"
      @save="saveCurrentProfile"
      @simulate="openSimulatorDialog"
      @switch-to-edit="formReadonly = false"
    />

    <!-- Envelope Simulator Dialog -->
    <PrintProfileSimulatorDialog
      v-model="simulatorDialog.show"
      :profile="simulatorDialog.profile"
    />

    <!-- Safe Delete Confirmation Dialog -->
    <confirm-dialog
      v-model="deleteConfirm.show"
      type="warning"
      color="error"
      icon="trash-can-outline"
      title="تأكيد حذف ملف الإعدادات"
      :message="deleteConfirm.message"
      text_right="نعم، احذف الملف"
      text_left="إلغاء"
      :confirmBtn="executeDeleteProfile"
    />
  </div>
</template>

<script>
import { examsService } from '@/services/examsService'
import PrintProfileFormDialog from './components/print_settings/PrintProfileFormDialog.vue'
import PrintProfileSimulatorDialog from './components/print_settings/PrintProfileSimulatorDialog.vue'

const DEFAULT_FORM = () => ({
  id: null,
  name: '',
  description: '',
  scope_mode: 'all',
  is_default: false,
  packing_strategy: 'fixed_capacity',
  envelope_capacity: 110,
  envelope_cover_timing: 'after_each_envelope',
  center_boundary_mode: 'pause_at_each_center',
  remainder_policy: 'separate_envelope',
  remainder_merge_threshold: 10,
  reserve_mode: 'fixed_per_envelope',
  reserve_value: 2,
  reserve_counted_inside_capacity: false,
  envelope_numbering_mode: 'per_center',
  sheet_order: 'ascending',
  question_paper_layout: 'a3',
  export_dpi: 600,
  personalize_question_paper: true,
  question_language_mode: 'auto',
  show_watermark: true,
  watermark_text: 'سري للغاية — وزارة التربية والتعليم والبحث العلمي',
  watermark_opacity: 0.21,
  show_question_qr: true,
  omr_sheet_size: 'A5',
  omr_template_mode: 'auto',
  omr_template_id: null,
  show_student_photo: true,
  show_attendance_bubbles: true,
  omr_qr_pattern: '{subject}P.{model}N{serial}',
  document_bundling_mode: 'separate_streams',
  include_envelope_label: true,
  envelope_label_size: 'A3_COVER',
  include_separator_sheet: true,
  include_center_manifest: true,
  require_reprint_reason: true,
  mark_reprinted_sheets: true,
  batch_chunk_size: 150,
  header_line_1: 'الجمهورية اليمنية',
  header_line_2: 'وزارة التربية والتعليم والبحث العلمي',
  header_line_3: 'اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية',
})

const EDITABLE_KEYS = Object.keys(DEFAULT_FORM()).filter((k) => k !== 'id')

export default {
  name: 'ExamPrintSettingsView',

  components: {
    PrintProfileFormDialog,
    PrintProfileSimulatorDialog,
  },

  data() {
    return {
      loading: false,
      saving: false,
      togglingDefaultId: null,
      tableSearch: '',
      allProfiles: [],
      filterScope: 'all_filter',
      searchQuery: '',
      appliedScope: 'all_filter',
      appliedSearch: '',
      formDialog: false,
      formReadonly: false,
      form: DEFAULT_FORM(),
      simulatorDialog: {
        show: false,
        profile: null,
      },
      deleteConfirm: {
        show: false,
        profile: null,
        message: '',
      },
      filterScopeOptions: [
        { text: 'جميع النطاقات', value: 'all_filter' },
        { text: 'عام (للنماذج الجاهزة وبنك الأسئلة معاً)', value: 'all' },
        { text: 'الاختبارات المولّدة من بنك الأسئلة فقط', value: 'bank_generated' },
        { text: 'النماذج الجاهزة المرفوعة (Excel) فقط', value: 'imported_models' },
      ],
      headers: [
        { title: 'اسم ملف الإعدادات', key: 'name', sortable: true },
        { title: 'نطاق التطبيق', key: 'scope_mode', align: 'center', sortable: false },
        { title: 'سعة المظروف', key: 'envelope_capacity', align: 'center', sortable: true },
        { title: 'الاحتياط', key: 'reserve_summary', align: 'center', sortable: false },
        { title: 'نقطة الإيقاف', key: 'center_boundary_mode', align: 'center', sortable: false },
        { title: 'مواصفات الورق', key: 'paper_specs', align: 'center', sortable: false },
        { title: 'الافتراضي', key: 'is_default', align: 'center', sortable: false },
      ],
      selectOptions: {
        scopeOptions: [
          { text: 'عام (للنماذج الجاهزة وبنك الأسئلة معاً)', value: 'all' },
          { text: 'الاختبارات المولّدة من بنك الأسئلة فقط', value: 'bank_generated' },
          { text: 'النماذج الجاهزة المرفوعة (Excel) فقط', value: 'imported_models' },
        ],
        packingStrategyOptions: [
          { text: 'سعة ثابتة لكل مظروف داخل المركز (مثلاً 110 ورقة)', value: 'fixed_capacity' },
          { text: 'مظروف مستقل لكل لجنة امتحانية', value: 'by_committee' },
          { text: 'حسب اللجنة مع التقسيم عند تجاوز السعة القصوى', value: 'hybrid' },
        ],
        centerBoundaryOptions: [
          { text: 'إيقاف الطباعة عند نهاية كل مركز امتحاني', value: 'pause_at_each_center' },
          { text: 'إيقاف الطباعة عند نهاية كل مظروف', value: 'pause_at_each_envelope' },
          { text: 'إيقاف الطباعة عند نهاية كل مديرية', value: 'pause_at_each_directorate' },
          { text: 'طباعة متتالية مع ورقة فاصلة بين المراكز', value: 'continuous_with_separator' },
        ],
        coverTimingOptions: [
          { text: 'بعد نهاية كل مظروف', value: 'after_each_envelope' },
          { text: 'قبل بداية كل مظروف', value: 'before_each_envelope' },
          { text: 'في ملف ملصقات مستقل', value: 'separate_file' },
          { text: 'غلاف داخل التدفق + ملف ملصقات مستقل', value: 'both' },
        ],
        remainderOptions: [
          { text: 'مظروف مستقل للباقي (مثلاً 110 + 110 + 10)', value: 'separate_envelope' },
          { text: 'دمج الباقي الصغير مع المظروف السابق', value: 'merge_if_small' },
          { text: 'تقسيم متوازن بين مظاريف المركز', value: 'balanced_split' },
        ],
        reserveModeOptions: [
          { text: 'بدون احتياط', value: 'none' },
          { text: 'عدد ثابت لكل مظروف (+2 أو +5)', value: 'fixed_per_envelope' },
          { text: 'نسبة مئوية لكل مظروف (%)', value: 'percent_per_envelope' },
          { text: 'عدد ثابت لكل مركز امتحاني', value: 'fixed_per_center' },
        ],
        numberingOptions: [
          { text: 'يبدأ من 1 داخل كل مركز امتحاني', value: 'per_center' },
          { text: 'تسلسلي على مستوى المحافظة', value: 'per_governorate' },
          { text: 'تسلسلي عام على مستوى الجمهورية', value: 'global' },
        ],
        sheetOrderOptions: [
          { text: 'تصاعدي (1 ← نهاية المظروف)', value: 'ascending' },
          { text: 'عكسي (نهاية المظروف ← 1 للمطابع السريعة)', value: 'descending' },
        ],
        questionLayoutOptions: [
          { text: 'A3 عريض عمودين (معيار الوزارة)', value: 'a3' },
          { text: 'A4 عمودين', value: 'a4_two_col' },
          { text: 'A4 عمود واحد قياسي', value: 'a4' },
        ],
        dpiOptions: [
          { text: '600 DPI (دقة المطبعة السرية)', value: 600 },
          { text: '300 DPI (قياسي)', value: 300 },
        ],
        languageOptions: [
          { text: 'تلقائي حسب المادة', value: 'auto' },
          { text: 'عربي (RTL)', value: 'ar' },
          { text: 'إنجليزي (LTR)', value: 'en' },
        ],
        omrSizeOptions: [
          { text: 'A5 أفقي (المعيار الوزاري)', value: 'A5' },
          { text: 'A4 عمودي', value: 'A4' },
        ],
        omrTemplateModeOptions: [
          { text: 'اختيار تلقائي حسب عدد الأسئلة واللغة', value: 'auto' },
          { text: 'تحديد يدوي من مكتبة القوالب', value: 'manual' },
        ],
        bundlingOptions: [
          { text: 'مظاريف الأسئلة مستقلة عن مظاريف التظليل (OMR)', value: 'separate_streams' },
          { text: 'الأسئلة + أوراق التظليل معاً لكل مظروف', value: 'interleaved_per_envelope' },
        ],
      },
    }
  },

  computed: {
    filteredProfiles() {
      const q = (this.tableSearch || this.appliedSearch || '').trim().toLowerCase()
      return (this.allProfiles || []).filter((p) => {
        const scopeOk =
          this.appliedScope === 'all_filter' || p.scope_mode === this.appliedScope
        const textOk =
          !q ||
          (p.name || '').toLowerCase().includes(q) ||
          (p.description || '').toLowerCase().includes(q)
        return scopeOk && textOk
      })
    },

    tableItems() {
      const rows = this.filteredProfiles
      return {
        results: rows,
        pagination: {
          count: rows.length,
          num_pages: 1,
          current_page: 1,
          page_size: Math.max(10, rows.length),
        },
      }
    },
  },

  // Note: custom-data-table automatically triggers initial loadProfiles() on mount.

  methods: {
    scopeLabel(val) {
      if (val === 'bank_generated') return 'بنك الأسئلة'
      if (val === 'imported_models') return 'النماذج الجاهزة'
      return 'عام للمسارين'
    },

    scopeColor(val) {
      if (val === 'bank_generated') return 'info'
      if (val === 'imported_models') return 'teal'
      return 'primary'
    },

    formatReserve(item) {
      const val = Number(item.reserve_value) || 0
      if (item.reserve_mode === 'none' || val === 0) return 'بدون احتياط'
      if (item.reserve_mode === 'percent_per_envelope') return `${val}% / مظروف`
      if (item.reserve_mode === 'fixed_per_center') return `+${val} / مركز`
      return `+${val} / مظروف`
    },

    formatBoundary(mode) {
      const map = {
        pause_at_each_center: 'نهاية كل مركز',
        pause_at_each_envelope: 'نهاية كل مظروف',
        pause_at_each_directorate: 'نهاية كل مديرية',
        continuous_with_separator: 'متتالية بفاصل',
      }
      return map[mode] || mode
    },

    formatLayout(layout) {
      const map = { a3: 'A3', a4_two_col: 'A4 عمودين', a4: 'A4' }
      return map[layout] || (layout || 'A3').toUpperCase()
    },

    buildRowActions(item) {
      const actions = [
        {
          title_ar: 'عرض جميع الإعدادات',
          title_en: 'View All Settings',
          click: () => this.openViewDialog(item),
        },
        {
          title_ar: 'محاكاة توزيع المظاريف',
          title_en: 'Simulate Envelopes',
          click: () => this.openSimulatorDialog(item),
        },
        {
          title_ar: 'نسخ كإعداد جديد',
          title_en: 'Duplicate Profile',
          click: () => this.openDuplicateDialog(item),
        },
      ]
      if (this.allProfiles.length > 1) {
        actions.push({
          title_ar: 'حذف الإعداد',
          title_en: 'Delete Profile',
          click: () => this.requestDeleteProfile(item),
        })
      }
      return actions
    },

    applyFilters() {
      this.appliedScope = this.filterScope
      this.appliedSearch = this.searchQuery
    },

    resetFilters() {
      this.filterScope = 'all_filter'
      this.searchQuery = ''
      this.tableSearch = ''
      this.appliedScope = 'all_filter'
      this.appliedSearch = ''
    },

    async loadProfiles(tableParams = null) {
      this.loading = true
      try {
        const rawParams = tableParams?.params || {}
        if (Object.prototype.hasOwnProperty.call(rawParams, 'search')) {
          this.tableSearch = String(rawParams.search || '').trim()
        }
        const queryParams = {}
        if (this.tableSearch) queryParams.search = this.tableSearch
        const res = await examsService.getPrintSettingsProfiles(queryParams)
        this.allProfiles = res?.results || []
      } catch (err) {
        console.error('Failed to load print settings profiles:', err)
      } finally {
        this.loading = false
      }
    },

    openCreateDialog() {
      this.formReadonly = false
      this.form = {
        ...DEFAULT_FORM(),
        name: '',
        is_default: false,
      }
      this.formDialog = true
    },

    openViewDialog(prof) {
      this.formReadonly = true
      this.form = {
        ...DEFAULT_FORM(),
        ...prof,
      }
      this.formDialog = true
    },

    openEditDialog(prof) {
      this.formReadonly = false
      this.form = {
        ...DEFAULT_FORM(),
        ...prof,
      }
      this.formDialog = true
    },

    openDuplicateDialog(prof) {
      this.formReadonly = false
      this.form = {
        ...DEFAULT_FORM(),
        ...prof,
        id: null,
        name: `نسخة من ${prof.name}`,
        is_default: false,
      }
      this.formDialog = true
    },

    openSimulatorDialog(prof) {
      this.simulatorDialog = {
        show: true,
        profile: { ...prof },
      }
    },

    buildPayload() {
      const payload = {}
      EDITABLE_KEYS.forEach((k) => {
        payload[k] = this.form[k]
      })
      payload.name = String(payload.name || '').trim()
      payload.description = String(payload.description || '').trim()
      payload.envelope_capacity = Math.max(1, Number(payload.envelope_capacity) || 110)
      payload.remainder_merge_threshold = Math.max(0, Number(payload.remainder_merge_threshold) || 0)
      payload.reserve_value = Math.max(0, Number(payload.reserve_value) || 0)
      payload.export_dpi = Number(payload.export_dpi) || 600
      payload.watermark_opacity = Number(payload.watermark_opacity) || 0.21
      payload.batch_chunk_size = Math.max(20, Number(payload.batch_chunk_size) || 150)
      return payload
    },

    async saveCurrentProfile() {
      if (!this.form.name || !String(this.form.name).trim()) {
        if (this.$alert) this.$alert('errorData', { message: 'يرجى إدخال اسم لملف الإعدادات.' })
        return
      }
      this.saving = true
      try {
        const payload = this.buildPayload()
        if (this.form.id) {
          await examsService.updatePrintSettingsProfile(this.form.id, payload)
        } else {
          await examsService.createPrintSettingsProfile(payload)
        }
        this.formDialog = false
        await this.loadProfiles()
        if (this.$alert) {
          this.$alert('success', { message: 'تم حفظ إعدادات الطباعة والمظاريف بنجاح.' })
        }
      } catch (err) {
        const msg =
          err?.response?.data?.message ||
          err?.response?.data?.detail ||
          'تعذر حفظ الإعدادات'
        if (this.$alert) this.$alert('errorData', { message: msg })
      } finally {
        this.saving = false
      }
    },

    async makeDefault(prof) {
      this.togglingDefaultId = prof.id
      try {
        await examsService.setDefaultPrintSettingsProfile(prof.id)
        await this.loadProfiles()
        if (this.$alert) {
          this.$alert('success', { message: `تم اعتماد «${prof.name}» كإعداد افتراضي.` })
        }
      } catch (err) {
        console.error(err)
      } finally {
        this.togglingDefaultId = null
      }
    },

    requestDeleteProfile(prof) {
      this.deleteConfirm = {
        show: true,
        profile: prof,
        message: `هل أنت متأكد من حذف ملف الإعدادات «${prof.name}»؟`,
      }
    },

    async executeDeleteProfile() {
      const prof = this.deleteConfirm.profile
      if (!prof) return
      try {
        await examsService.deletePrintSettingsProfile(prof.id)
        await this.loadProfiles()
        if (this.$alert) {
          this.$alert('success', { message: 'تم حذف ملف الإعدادات بنجاح.' })
        }
      } catch (err) {
        console.error(err)
      } finally {
        this.deleteConfirm.profile = null
      }
    },
  },
}
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.03);
}

.filter-row :deep(> .v-col) {
  padding-inline: 8px !important;
}

.profile-desc-line {
  max-width: 360px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.gap-2 {
  gap: 8px;
}
</style>
