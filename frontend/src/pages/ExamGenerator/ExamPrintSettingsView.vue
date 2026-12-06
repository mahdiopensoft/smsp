<template>
  <div class="exam-print-settings-page pa-4 pa-md-6">
    <!-- Official Page Header -->
    <div class="main-card rounded-2xl pa-5 mb-5">
      <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
        <div class="d-flex align-center gap-3">
          <v-avatar color="primary" variant="tonal" size="46" class="rounded-xl">
            <v-icon size="24">mdi-printer-settings</v-icon>
          </v-avatar>
          <div>
            <h1 class="text-h5 font-weight-black mb-0">إعدادات الطباعة والمظاريف الديناميكية</h1>
            <div class="text-caption text-medium-emphasis mt-1">
              ضبط سياسات توزيع المظاريف، نقاط الإيقاف بين المراكز والمظاريف، الاحتياط، ومواصفات أوراق الأسئلة والتظليل للمسارين (النماذج الجاهزة وبنك الأسئلة).
            </div>
          </div>
        </div>
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-btn
            variant="tonal"
            color="primary"
            rounded="lg"
            class="font-weight-bold"
            prepend-icon="mdi-plus"
            @click="createNewProfileDraft"
          >
            ملف إعدادات جديد
          </v-btn>
          <v-btn
            variant="flat"
            color="success"
            rounded="lg"
            class="font-weight-bold text-white"
            prepend-icon="mdi-content-save-check-outline"
            :loading="saving"
            @click="saveCurrentProfile"
          >
            حفظ الإعدادات
          </v-btn>
        </div>
      </div>
    </div>

    <v-row>
      <!-- Left Column: Saved Profiles List -->
      <v-col cols="12" md="3">
        <div class="main-card rounded-2xl overflow-hidden">
          <div class="px-4 py-3 bg-slate-50 border-b border-slate-200 d-flex align-center justify-space-between">
            <span class="text-subtitle-2 font-weight-black">ملفات الإعداد المحفوظة</span>
            <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold">{{ profiles.length }}</v-chip>
          </div>

          <v-progress-linear v-if="loading" indeterminate color="primary" height="2" />

          <div class="pa-2 d-flex flex-column gap-2">
            <div
              v-for="prof in profiles"
              :key="prof.id"
              class="profile-item pa-3 rounded-xl border cursor-pointer"
              :class="{ 'is-selected': activeProfileId === prof.id }"
              @click="selectProfile(prof)"
            >
              <div class="d-flex align-center justify-space-between gap-2 mb-1">
                <span class="text-body-2 font-weight-black text-truncate">{{ prof.name }}</span>
                <v-chip v-if="prof.is_default" size="x-small" color="success" variant="flat" class="font-weight-bold flex-shrink-0">
                  افتراضي
                </v-chip>
              </div>
              <div class="text-caption text-medium-emphasis d-flex flex-wrap gap-1.5">
                <span class="font-mono font-weight-bold text-primary">{{ prof.envelope_capacity }} ورقة/مظروف</span>
                <span>•</span>
                <span>{{ scopeLabel(prof.scope_mode) }}</span>
              </div>
              <div class="d-flex align-center gap-1 mt-2">
                <v-btn
                  v-if="!prof.is_default"
                  size="x-small"
                  variant="tonal"
                  color="success"
                  @click.stop="makeDefault(prof)"
                >
                  تعيين كافتراضي
                </v-btn>
                <v-btn
                  v-if="profiles.length > 1"
                  size="x-small"
                  variant="text"
                  color="error"
                  icon="mdi-delete-outline"
                  @click.stop="deleteProfile(prof)"
                />
              </div>
            </div>
          </div>
        </div>

        <!-- Live Simulator Card -->
        <div class="main-card rounded-2xl pa-4 mt-4">
          <div class="d-flex align-center gap-2 mb-2">
            <v-icon size="18" color="indigo">mdi-calculator-variant-outline</v-icon>
            <span class="text-subtitle-2 font-weight-black">محاكاة فورية لمركز تجريبي</span>
          </div>
          <v-text-field
            v-model.number="simCenterStudents"
            type="number"
            min="1"
            max="5000"
            density="compact"
            variant="outlined"
            label="عدد طلاب المركز (للمعاينة)"
            hide-details
            class="mb-3"
          />
          <div class="text-caption bg-slate-50 rounded-xl pa-3 border border-slate-200">
            <div class="font-weight-black text-slate-800 mb-1.5">
              الناتج: {{ simulatedChunks.length }} مظروفاً ({{ simTotalSheets }} ورقة شاملة الاحتياط)
            </div>
            <div class="d-flex flex-column gap-1">
              <div
                v-for="(c, idx) in simulatedChunks.slice(0, 6)"
                :key="idx"
                class="d-flex align-center justify-space-between font-mono"
              >
                <span>مظروف {{ idx + 1 }}:</span>
                <span class="font-weight-bold text-primary">{{ c.students }} أساسي + {{ c.reserve }} احتياط</span>
              </div>
              <div v-if="simulatedChunks.length > 6" class="text-medium-emphasis">
                + {{ simulatedChunks.length - 6 }} مظاريف أخرى...
              </div>
            </div>
            <div class="mt-2 pt-2 border-t border-slate-200 font-weight-bold text-indigo">
              {{ boundaryModeHint }}
            </div>
          </div>
        </div>
      </v-col>

      <!-- Right Column: 5-Tab Dynamic Settings Form -->
      <v-col cols="12" md="9">
        <div class="main-card rounded-2xl overflow-hidden">
          <!-- Profile Identity Strip -->
          <div class="pa-4 bg-slate-50 border-b border-slate-200">
            <v-row dense>
              <v-col cols="12" md="5">
                <v-text-field
                  v-model="form.name"
                  label="اسم ملف الإعدادات"
                  density="compact"
                  variant="outlined"
                  bg-color="white"
                  hide-details
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-select
                  v-model="form.scope_mode"
                  :items="scopeOptions"
                  item-title="title"
                  item-value="value"
                  label="نطاق التطبيق"
                  density="compact"
                  variant="outlined"
                  bg-color="white"
                  hide-details
                />
              </v-col>
              <v-col cols="12" md="3" class="d-flex align-center">
                <v-switch
                  v-model="form.is_default"
                  label="اعتماده كافتراضي"
                  color="success"
                  density="compact"
                  hide-details
                />
              </v-col>
            </v-row>
          </div>

          <v-tabs v-model="activeTab" color="primary" class="border-b border-slate-200">
            <v-tab :value="0" class="font-weight-bold"><v-icon start size="17">mdi-package-variant-closed</v-icon>المظاريف والتوقف</v-tab>
            <v-tab :value="1" class="font-weight-bold"><v-icon start size="17">mdi-file-document-outline</v-icon>ورقة الأسئلة</v-tab>
            <v-tab :value="2" class="font-weight-bold"><v-icon start size="17">mdi-checkbox-multiple-marked-circle-outline</v-icon>ورقة الإجابة (OMR)</v-tab>
            <v-tab :value="3" class="font-weight-bold"><v-icon start size="17">mdi-label-outline</v-icon>الملصقات والفواصل</v-tab>
            <v-tab :value="4" class="font-weight-bold"><v-icon start size="17">mdi-shield-lock-outline</v-icon>الحوكمة والترويسة</v-tab>
          </v-tabs>

          <v-window v-model="activeTab" class="pa-5">
            <!-- TAB 1: ENVELOPES, CAPACITY & PAUSE BOUNDARIES -->
            <v-window-item :value="0">
              <v-row>
                <v-col cols="12" md="6">
                  <v-select
                    v-model="form.packing_strategy"
                    :items="packingStrategyOptions"
                    item-title="title"
                    item-value="value"
                    label="معيار تقسيم المظاريف"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="6">
                  <v-text-field
                    v-model.number="form.envelope_capacity"
                    type="number"
                    min="1"
                    max="1000"
                    label="سعة المظروف (عدد الأوراق — مثلاً 110)"
                    hint="عدد الطلاب/الأوراق في المظروف الواحد قبل طباعة الغلاف والانتقال للمظروف التالي"
                    persistent-hint
                    variant="outlined"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-select
                    v-model="form.center_boundary_mode"
                    :items="centerBoundaryOptions"
                    item-title="title"
                    item-value="value"
                    label="سلوك الطباعة عند نهاية كل مركز ومظروف"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="6">
                  <v-select
                    v-model="form.envelope_cover_timing"
                    :items="coverTimingOptions"
                    item-title="title"
                    item-value="value"
                    label="متى يُطبع غلاف / ملصق المظروف؟"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-select
                    v-model="form.remainder_policy"
                    :items="remainderOptions"
                    item-title="title"
                    item-value="value"
                    label="سياسة بقايا المظروف الأخير في المركز"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="6" v-if="form.remainder_policy === 'merge_if_small'">
                  <v-text-field
                    v-model.number="form.remainder_merge_threshold"
                    type="number"
                    min="1"
                    max="100"
                    label="الحد الأقصى للباقي الصغير المدمج مع المظروف السابق"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-select
                    v-model="form.reserve_mode"
                    :items="reserveModeOptions"
                    item-title="title"
                    item-value="value"
                    label="سياسة أوراق الاحتياط"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="4" v-if="form.reserve_mode !== 'none'">
                  <v-text-field
                    v-model.number="form.reserve_value"
                    type="number"
                    min="0"
                    max="200"
                    :label="form.reserve_mode === 'percent_per_envelope' ? 'نسبة الاحتياط (%)' : 'عدد أوراق الاحتياط'"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="4" v-if="form.reserve_mode !== 'none'" class="d-flex align-center">
                  <v-switch
                    v-model="form.reserve_counted_inside_capacity"
                    label="احتساب الاحتياط ضمن سعة المظروف"
                    color="primary"
                    density="compact"
                    hide-details
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-select
                    v-model="form.envelope_numbering_mode"
                    :items="numberingOptions"
                    item-title="title"
                    item-value="value"
                    label="نظام ترقيم المظاريف"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="6">
                  <v-select
                    v-model="form.sheet_order"
                    :items="sheetOrderOptions"
                    item-title="title"
                    item-value="value"
                    label="ترتيب خروج الأوراق من الطابعة"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
              </v-row>
            </v-window-item>

            <!-- TAB 2: QUESTION PAPER -->
            <v-window-item :value="1">
              <v-row>
                <v-col cols="12" md="6">
                  <v-select
                    v-model="form.question_paper_layout"
                    :items="questionLayoutOptions"
                    item-title="title"
                    item-value="value"
                    label="مقاس وتخطيط ورقة الأسئلة"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="3">
                  <v-select
                    v-model="form.export_dpi"
                    :items="[300, 600]"
                    label="دقة التصدير (DPI)"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="3">
                  <v-select
                    v-model="form.question_language_mode"
                    :items="[
                      { title: 'تلقائي حسب المادة', value: 'auto' },
                      { title: 'عربي (RTL)', value: 'ar' },
                      { title: 'إنجليزي (LTR)', value: 'en' },
                    ]"
                    item-title="title"
                    item-value="value"
                    label="لغة وتوجيه الورقة"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="4">
                  <v-switch v-model="form.personalize_question_paper" label="تخصيص ورقة الأسئلة باسم ورقم جلوس الطالب" color="primary" density="compact" />
                </v-col>
                <v-col cols="12" md="4">
                  <v-switch v-model="form.show_question_qr" label="إظهار QR التتبع في ترويسة الأسئلة" color="primary" density="compact" />
                </v-col>
                <v-col cols="12" md="4">
                  <v-switch v-model="form.show_watermark" label="تفعيل العلامة المائية الأمنية" color="primary" density="compact" />
                </v-col>
                <v-col cols="12" md="8" v-if="form.show_watermark">
                  <v-text-field v-model="form.watermark_text" label="نص العلامة المائية" variant="outlined" density="compact" />
                </v-col>
                <v-col cols="12" md="4" v-if="form.show_watermark">
                  <v-slider v-model="form.watermark_opacity" :min="0.1" :max="0.45" :step="0.01" label="الشفافية" thumb-label color="primary" />
                </v-col>
              </v-row>
            </v-window-item>

            <!-- TAB 3: OMR ANSWER SHEET -->
            <v-window-item :value="2">
              <v-row>
                <v-col cols="12" md="4">
                  <v-select
                    v-model="form.omr_sheet_size"
                    :items="[
                      { title: 'A5 أفقي (المعيار الوزاري)', value: 'A5' },
                      { title: 'A4 عمودي', value: 'A4' },
                    ]"
                    item-title="title"
                    item-value="value"
                    label="مقاس ورقة الإجابة (OMR)"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="4">
                  <v-select
                    v-model="form.omr_template_mode"
                    :items="[
                      { title: 'اختيار تلقائي حسب عدد الأسئلة واللغة', value: 'auto' },
                      { title: 'تحديد يدوي من مكتبة القوالب', value: 'manual' },
                    ]"
                    item-title="title"
                    item-value="value"
                    label="ربط قالب OMR المعياري"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="form.omr_qr_pattern"
                    label="صيغة QR ورقة الإجابة"
                    hint="القياسية: {subject}P.{model}N{serial}"
                    persistent-hint
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="6">
                  <v-switch v-model="form.show_student_photo" label="طباعة صورة الطالب الشخصية على ورقة OMR" color="primary" density="compact" />
                </v-col>
                <v-col cols="12" md="6">
                  <v-switch v-model="form.show_attendance_bubbles" label="إظهار دوائر الغياب والغش (غائب / غش / تلفون / شغب / أخرى)" color="primary" density="compact" />
                </v-col>
              </v-row>
            </v-window-item>

            <!-- TAB 4: LABELS, SEPARATORS & BUNDLING -->
            <v-window-item :value="3">
              <v-row>
                <v-col cols="12" md="8">
                  <v-select
                    v-model="form.document_bundling_mode"
                    :items="bundlingOptions"
                    item-title="title"
                    item-value="value"
                    label="علاقة مظاريف الأسئلة بمظاريف أوراق التظليل (OMR)"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="4">
                  <v-select
                    v-model="form.envelope_label_size"
                    :items="['A5', 'A4']"
                    label="مقاس ملصق غلاف المظروف"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12" md="4">
                  <v-switch v-model="form.include_envelope_label" label="توليد ملصق المظروف الخارجي (مع QR)" color="success" density="compact" />
                </v-col>
                <v-col cols="12" md="4">
                  <v-switch v-model="form.include_separator_sheet" label="إدراج ورقة فاصلة بين المراكز والمظاريف" color="success" density="compact" />
                </v-col>
                <v-col cols="12" md="4">
                  <v-switch v-model="form.include_center_manifest" label="توليد كشف الاستلام والتسليم للمركز" color="success" density="compact" />
                </v-col>
              </v-row>
            </v-window-item>

            <!-- TAB 5: GOVERNANCE & HEADER -->
            <v-window-item :value="4">
              <v-row>
                <v-col cols="12" md="4">
                  <v-switch v-model="form.require_reprint_reason" label="إلزامية ذكر السبب عند إعادة طباعة تالف" color="warning" density="compact" />
                </v-col>
                <v-col cols="12" md="4">
                  <v-switch v-model="form.mark_reprinted_sheets" label="وسم الأوراق المعاد طباعتها (نسخة بديلة)" color="warning" density="compact" />
                </v-col>
                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="form.batch_chunk_size"
                    type="number"
                    min="20"
                    max="1000"
                    label="الحد الأقصى للدفعة التقنية (ورقة/دفعة)"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>
                <v-col cols="12">
                  <v-divider class="my-2" />
                  <div class="text-caption font-weight-black text-slate-700 mb-3">نصوص الترويسة الوزارية الرسمية (تظهر على المظاريف وكشوف التسليم والأوراق):</div>
                </v-col>
                <v-col cols="12" md="4">
                  <v-text-field v-model="form.header_line_1" label="سطر الترويسة 1" variant="outlined" density="compact" />
                </v-col>
                <v-col cols="12" md="4">
                  <v-text-field v-model="form.header_line_2" label="سطر الترويسة 2" variant="outlined" density="compact" />
                </v-col>
                <v-col cols="12" md="4">
                  <v-text-field v-model="form.header_line_3" label="سطر الترويسة 3" variant="outlined" density="compact" />
                </v-col>
              </v-row>
            </v-window-item>
          </v-window>
        </div>
      </v-col>
    </v-row>
  </div>
</template>

<script>
import { examsService } from '@/services/examsService'

const DEFAULT_FORM = () => ({
  id: null,
  name: 'ملف إعدادات طباعة جديد',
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
  envelope_label_size: 'A5',
  include_separator_sheet: true,
  include_center_manifest: true,
  require_reprint_reason: true,
  mark_reprinted_sheets: true,
  batch_chunk_size: 150,
  header_line_1: 'الجمهورية اليمنية',
  header_line_2: 'وزارة التربية والتعليم والبحث العلمي',
  header_line_3: 'اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية',
})

export default {
  name: 'ExamPrintSettingsView',

  data() {
    return {
      loading: false,
      saving: false,
      profiles: [],
      activeProfileId: null,
      activeTab: 0,
      simCenterStudents: 230,
      form: DEFAULT_FORM(),
      scopeOptions: [
        { title: 'عام (للنماذج الجاهزة وبنك الأسئلة معاً)', value: 'all' },
        { title: 'الاختبارات المولّدة من بنك الأسئلة فقط', value: 'bank_generated' },
        { title: 'النماذج الجاهزة المرفوعة (Excel) فقط', value: 'imported_models' },
      ],
      packingStrategyOptions: [
        { title: 'سعة ثابتة لكل مظروف داخل المركز (مثلاً 110 ورقة)', value: 'fixed_capacity' },
        { title: 'مظروف مستقل لكل لجنة امتحانية', value: 'by_committee' },
        { title: 'حسب اللجنة مع التقسيم عند تجاوز السعة القصوى', value: 'hybrid' },
      ],
      centerBoundaryOptions: [
        { title: 'إيقاف الطباعة عند نهاية كل مركز امتحاني (ملف/دفعة لكل مركز)', value: 'pause_at_each_center' },
        { title: 'إيقاف الطباعة عند نهاية كل مظروف (ملف/دفعة لكل مظروف)', value: 'pause_at_each_envelope' },
        { title: 'إيقاف الطباعة عند نهاية كل مديرية', value: 'pause_at_each_directorate' },
        { title: 'طباعة متتالية مع إدراج ورقة فاصلة بين المراكز', value: 'continuous_with_separator' },
      ],
      coverTimingOptions: [
        { title: 'بعد نهاية كل مظروف (مثلاً بعد كل 110 ورقة)', value: 'after_each_envelope' },
        { title: 'قبل بداية كل مظروف', value: 'before_each_envelope' },
        { title: 'في ملف ملصقات مستقل', value: 'separate_file' },
        { title: 'غلاف داخل التدفق + ملف ملصقات مستقل', value: 'both' },
      ],
      remainderOptions: [
        { title: 'مظروف مستقل للباقي (مثلاً 110 + 110 + 10)', value: 'separate_envelope' },
        { title: 'دمج الباقي الصغير مع المظروف السابق (مثلاً 110 + 120)', value: 'merge_if_small' },
        { title: 'تقسيم متوازن بين مظاريف المركز (مثلاً 77 + 77 + 76)', value: 'balanced_split' },
      ],
      reserveModeOptions: [
        { title: 'بدون احتياط', value: 'none' },
        { title: 'عدد ثابت لكل مظروف (+2 أو +5)', value: 'fixed_per_envelope' },
        { title: 'نسبة مئوية لكل مظروف (%)', value: 'percent_per_envelope' },
        { title: 'عدد ثابت لكل مركز امتحاني', value: 'fixed_per_center' },
      ],
      numberingOptions: [
        { title: 'يبدأ من 1 داخل كل مركز امتحاني', value: 'per_center' },
        { title: 'تسلسلي على مستوى المحافظة', value: 'per_governorate' },
        { title: 'تسلسلي عام على مستوى الجمهورية', value: 'global' },
      ],
      sheetOrderOptions: [
        { title: 'تصاعدي (1 ← نهاية المظروف)', value: 'ascending' },
        { title: 'عكسي (نهاية المظروف ← 1 للمطابع السريعة)', value: 'descending' },
      ],
      questionLayoutOptions: [
        { title: 'A3 عريض عمودين (معيار الوزارة)', value: 'a3' },
        { title: 'A4 عمودين', value: 'a4_two_col' },
        { title: 'A4 عمود واحد قياسي', value: 'a4' },
      ],
      bundlingOptions: [
        { title: 'مظاريف أوراق الأسئلة مستقلة عن مظاريف أوراق التظليل (OMR)', value: 'separate_streams' },
        { title: 'الأسئلة + أوراق التظليل معاً لكل مظروف', value: 'interleaved_per_envelope' },
      ],
    }
  },

  computed: {
    simulatedChunks() {
      const total = Math.max(1, Number(this.simCenterStudents) || 0)
      let cap = Math.max(1, Number(this.form.envelope_capacity) || 110)
      const resVal = Math.max(0, Number(this.form.reserve_value) || 0)
      if (this.form.reserve_counted_inside_capacity && this.form.reserve_mode === 'fixed_per_envelope' && resVal < cap) {
        cap = Math.max(1, cap - resVal)
      }
      let sizes = []
      if (total <= cap) {
        sizes = [total]
      } else if (this.form.remainder_policy === 'balanced_split') {
        const k = Math.ceil(total / cap)
        const base = Math.floor(total / k)
        const extra = total % k
        for (let i = 0; i < k; i++) sizes.push(base + (i < extra ? 1 : 0))
      } else {
        let rem = total
        while (rem > 0) {
          sizes.push(Math.min(cap, rem))
          rem -= cap
        }
        if (
          this.form.remainder_policy === 'merge_if_small' &&
          sizes.length >= 2 &&
          sizes[sizes.length - 1] <= Math.max(0, Number(this.form.remainder_merge_threshold) || 0)
        ) {
          sizes[sizes.length - 2] += sizes.pop()
        }
      }

      return sizes.map((students, idx) => {
        const isLast = idx === sizes.length - 1
        let reserve = 0
        if (this.form.reserve_mode === 'fixed_per_envelope') reserve = resVal
        else if (this.form.reserve_mode === 'percent_per_envelope') reserve = resVal > 0 ? Math.max(1, Math.ceil((students * resVal) / 100)) : 0
        else if (this.form.reserve_mode === 'fixed_per_center') reserve = isLast ? resVal : 0
        return { students, reserve }
      })
    },

    simTotalSheets() {
      return this.simulatedChunks.reduce((s, c) => s + c.students + c.reserve, 0)
    },

    boundaryModeHint() {
      const map = {
        pause_at_each_center: '⏸ تتوقف الطباعة تلقائياً عند نهاية المركز وتظهر نافذة تأكيد قبل المركز التالي.',
        pause_at_each_envelope: '⏸ تتوقف الطباعة تلقائياً عند نهاية كل مظروف للتغليف والمراجعة.',
        pause_at_each_directorate: '⏸ تتوقف الطباعة عند نهاية كل مكتب مديرية.',
        continuous_with_separator: '▶ طباعة متتالية مع إدراج ورقة فاصلة واضحة بين المراكز.',
      }
      return map[this.form.center_boundary_mode] || ''
    },
  },

  async created() {
    await this.loadProfiles()
  },

  methods: {
    scopeLabel(val) {
      return val === 'bank_generated' ? 'بنك الأسئلة' : (val === 'imported_models' ? 'النماذج الجاهزة' : 'عام للمسارين')
    },

    async loadProfiles() {
      this.loading = true
      try {
        const res = await examsService.getPrintSettingsProfiles()
        this.profiles = res?.results || []
        if (this.profiles.length) {
          const current = this.profiles.find(p => p.id === this.activeProfileId) || this.profiles[0]
          this.selectProfile(current)
        }
      } catch (err) {
        console.error('Failed to load print settings profiles:', err)
      } finally {
        this.loading = false
      }
    },

    selectProfile(prof) {
      this.activeProfileId = prof.id
      this.form = { ...DEFAULT_FORM(), ...prof }
    },

    createNewProfileDraft() {
      this.activeProfileId = null
      this.form = {
        ...DEFAULT_FORM(),
        name: `إعداد طباعة مخصص #${this.profiles.length + 1}`,
        is_default: false,
      }
    },

    async saveCurrentProfile() {
      if (!this.form.name || !this.form.name.trim()) {
        if (this.$alert) this.$alert('errorData', { message: 'يرجى إدخال اسم لملف الإعدادات.' })
        return
      }
      this.saving = true
      try {
        const payload = { ...this.form }
        delete payload.id
        delete payload.created_at
        delete payload.created_by
        let saved
        if (this.activeProfileId) {
          saved = await examsService.updatePrintSettingsProfile(this.activeProfileId, payload)
        } else {
          saved = await examsService.createPrintSettingsProfile(payload)
          this.activeProfileId = saved.id
        }
        await this.loadProfiles()
        if (this.$alert) {
          this.$alert('success', { message: 'تم حفظ إعدادات الطباعة والمظاريف بنجاح.' })
        }
      } catch (err) {
        const msg = err?.response?.data?.message || err?.response?.data?.detail || 'تعذر حفظ الإعدادات'
        if (this.$alert) this.$alert('errorData', { message: msg })
      } finally {
        this.saving = false
      }
    },

    async makeDefault(prof) {
      try {
        await examsService.setDefaultPrintSettingsProfile(prof.id)
        await this.loadProfiles()
        if (this.$alert) this.$alert('success', { message: `تم اعتماد «${prof.name}» كإعداد افتراضي.` })
      } catch (err) {
        console.error(err)
      }
    },

    async deleteProfile(prof) {
      try {
        await examsService.deletePrintSettingsProfile(prof.id)
        if (this.activeProfileId === prof.id) this.activeProfileId = null
        await this.loadProfiles()
        if (this.$alert) this.$alert('success', { message: 'تم حذف ملف الإعدادات بنجاح.' })
      } catch (err) {
        console.error(err)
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

.profile-item {
  border-color: rgba(148, 163, 184, 0.28) !important;
  background: rgb(var(--v-theme-surface));
  transition: all 0.15s ease;
}

.profile-item:hover {
  border-color: rgb(var(--v-theme-primary)) !important;
}

.profile-item.is-selected {
  border-color: rgb(var(--v-theme-primary)) !important;
  background: rgba(var(--v-theme-primary), 0.06);
}

.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
