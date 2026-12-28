<template>
  <v-row class="step1-master-detail-row">
    <!-- RIGHT COLUMN: SECTIONS SIDEBAR (Identical to Step1ExamSettings) -->
    <v-col cols="12" md="4" lg="4">
      <div class="step1-sidebar-card pa-4 rounded-2xl border-subtle">
        <div class="sidebar-header mb-3 pb-3 border-b-subtle d-flex align-center justify-space-between">
          <h4 class="text-subtitle-1 font-weight-black mb-0 d-flex align-center gap-2">
            <v-icon size="20" color="primary">mdi-calendar-lock-outline</v-icon>
            أقسام الجدولة والأمان
          </h4>
          <v-chip size="x-small" color="primary" variant="tonal" label class="font-weight-medium">
            قسم {{ activeSection }} من 3
          </v-chip>
        </div>

        <div class="step1-nav-list d-flex flex-column gap-2">
          <div
            v-for="item in sectionNavItems"
            :key="item.id"
            class="step1-nav-item pa-3 rounded-xl cursor-pointer"
            :class="{ 'is-active': activeSection === item.id }"
            @click="$emit('update:activeSection', item.id)"
          >
            <div class="d-flex align-center gap-3">
              <v-avatar
                size="36"
                :color="activeSection === item.id ? item.color : 'surface-variant'"
                :variant="activeSection === item.id ? 'flat' : 'tonal'"
                class="rounded-lg flex-shrink-0"
              >
                <v-icon size="18" :color="activeSection === item.id ? 'white' : 'medium-emphasis'">
                  {{ item.icon }}
                </v-icon>
              </v-avatar>
              <div class="flex-grow-1" style="min-width: 0;">
                <span
                  class="text-subtitle-2 font-weight-bold text-truncate d-block"
                  :class="{ 'text-primary': activeSection === item.id }"
                >
                  {{ item.title }}
                </span>
                <span class="text-caption text-medium-emphasis text-truncate d-block">
                  {{ item.desc }}
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- Live Dispatch Readiness Summary -->
        <div class="mt-4 pt-4 border-t-subtle">
          <div class="text-caption font-weight-bold text-medium-emphasis mb-2 d-flex align-center gap-1">
            <v-icon size="15" color="success">mdi-shield-check-outline</v-icon>
            <span>ملخص جاهزية الاعتماد</span>
          </div>
          <div class="pa-3 rounded-xl border-subtle text-caption d-flex flex-column gap-1">
            <span>المؤسسات المحصورة: <strong class="text-primary">{{ totalResolvedSchoolsCount }} مؤسسة</strong></span>
            <span>موعد الإتاحة: <strong>{{ formatDateTime(dispatchForm.accessible_from) }}</strong></span>
            <span>بدء الامتحان: <strong>{{ formatDateTime(dispatchForm.exam_start_at) }}</strong></span>
            <span>التشفير: <strong>{{ dispatchForm.is_encrypted ? 'مشفر AES-256' : 'غير مشفر' }}</strong></span>
          </div>
        </div>
      </div>
    </v-col>

    <!-- LEFT COLUMN: ACTIVE SECTION CONTENT -->
    <v-col cols="12" md="8" lg="8" style="min-width: 0;">
      <!-- Section 1: Mission Identity & Context Recap -->
      <div v-show="activeSection === 1" class="section-group-card pa-6 rounded-2xl">
        <div class="d-flex align-center gap-3 mb-5 pb-3 border-b-subtle">
          <v-avatar size="40" color="primary" variant="tonal" class="rounded-xl">
            <v-icon size="22">mdi-file-document-check-outline</v-icon>
          </v-avatar>
          <div>
            <h4 class="text-subtitle-1 font-weight-black mb-0">1. بيانات مهمة التوزيع وملخص الاختبار</h4>
            <span class="text-caption text-medium-emphasis">تسمية مهمة التصدير ومراجعة تفاصيل الاختبار والنطاق المعتمد</span>
          </div>
        </div>

        <v-row dense class="mb-4">
          <custom-text-field
            :model-value="dispatchForm.title"
            cols="12"
            label="مسمى مهمة التصدير والجدولة"
            placeholder="مثال: تصدير الاختبار النصفي الموحد - الرياضيات"
            icon="format-title"
            :maxLength="255"
            :counter="255"
            :rules="[$max_length(255)]"
            hideDetails="auto"
            @update:model-value="updateField('title', $event)"
          />
        </v-row>

        <filter-fields label="ملخص الاختبار المعتمد المجدول للتصدير" class="border-subtle pa-4 rounded-xl">
          <v-row dense>
            <v-col cols="12" sm="6">
              <div class="text-caption text-medium-emphasis">عنوان الاختبار</div>
              <div class="text-subtitle-2 font-weight-bold">{{ selectedExam?.title || '—' }}</div>
            </v-col>
            <v-col cols="6" sm="3">
              <div class="text-caption text-medium-emphasis">رمز الاختبار</div>
              <div class="text-subtitle-2 font-weight-bold font-mono">
                {{ selectedExam?.uniqueCode || selectedExam?.unique_code || '—' }}
              </div>
            </v-col>
            <v-col cols="6" sm="3">
              <div class="text-caption text-medium-emphasis">المادة الدراسية</div>
              <div class="text-subtitle-2 font-weight-bold">{{ selectedExam?.subject_name || 'عام' }}</div>
            </v-col>
            <v-col cols="12" sm="6" class="mt-2">
              <div class="text-caption text-medium-emphasis">نطاق الاستهداف</div>
              <div class="text-body-2 font-weight-medium">{{ getPreDeterminedScopeTitle(selectedExam) }}</div>
            </v-col>
            <v-col cols="12" sm="6" class="mt-2">
              <div class="text-caption text-medium-emphasis">عدد المؤسسات الجاهزة</div>
              <div class="text-body-2 font-weight-bold text-primary">{{ totalResolvedSchoolsCount }} مؤسسة جاهزة للاستلام</div>
            </v-col>
          </v-row>
        </filter-fields>
      </div>

      <!-- Section 2: Timing Milestones -->
      <div v-show="activeSection === 2" class="section-group-card pa-6 rounded-2xl">
        <div class="d-flex align-center gap-3 mb-5 pb-3 border-b-subtle">
          <v-avatar size="40" color="primary" variant="tonal" class="rounded-xl">
            <v-icon size="22">mdi-clock-outline</v-icon>
          </v-avatar>
          <div>
            <h4 class="text-subtitle-1 font-weight-black mb-0">2. المحطات والمواعيد الزمنية الرسمية</h4>
            <span class="text-caption text-medium-emphasis">تحديد توقيت إرسال الحزمة المشفّرة وموعد فك الحجب وانعقاد الامتحان</span>
          </div>
        </div>

        <!-- Quick Timing Presets -->
        <div class="pa-3 rounded-xl border-subtle mb-4 d-flex align-center justify-space-between flex-wrap gap-2">
          <span class="text-caption font-weight-bold d-flex align-center gap-1">
            <v-icon size="16" color="primary">mdi-lightning-bolt</v-icon>
            اختصارات التوقيت القياسية:
          </span>
          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="show"
              label="صباح الغد (08:00 ص)"
              icon="mdi-weather-sunset-up"
              color="primary"
              variant="flat"
              class="font-weight-bold rounded-lg"
              :click="() => $emit('apply-timing-preset', 'tomorrow_morning')"
            />
            <custom-btn
              type="show"
              label="بعد ساعتين"
              icon="mdi-timer-outline"
              color="primary"
              variant="tonal"
              class="font-weight-bold rounded-lg"
              :click="() => $emit('apply-timing-preset', '2hours')"
            />
            <custom-btn
              type="show"
              label="الآن (تجربة فورية)"
              icon="mdi-play-circle-outline"
              color="secondary"
              variant="tonal"
              class="font-weight-bold rounded-lg"
              :click="() => $emit('apply-timing-preset', 'now')"
            />
          </div>
        </div>

        <filter-fields label="مواعيد الإرسال والطباعة والامتحان" class="border-subtle pa-4 rounded-xl">
          <v-row dense>
            <custom-date
              :model-value="dispatchForm.dispatch_at"
              :withTime="true"
              cols="6"
              label="1. موعد إرسال الحزمة المشفرة"
              @update:model-value="updateField('dispatch_at', $event)"
            />
            <custom-date
              :model-value="dispatchForm.accessible_from"
              :withTime="true"
              cols="6"
              label="2. موعد فك الحجب والإتاحة للطباعة"
              @update:model-value="updateField('accessible_from', $event)"
            />
            <custom-date
              :model-value="dispatchForm.exam_start_at"
              :withTime="true"
              cols="6"
              label="3. بدء انعقاد الامتحان"
              @update:model-value="updateField('exam_start_at', $event)"
            />
            <custom-date
              :model-value="dispatchForm.exam_end_at"
              :withTime="true"
              cols="6"
              label="4. انتهاء الامتحان"
              @update:model-value="updateField('exam_end_at', $event)"
            />
          </v-row>
        </filter-fields>
      </div>

      <!-- Section 3: Security Policies & Notes -->
      <div v-show="activeSection === 3" class="section-group-card pa-6 rounded-2xl">
        <div class="d-flex align-center gap-3 mb-5 pb-3 border-b-subtle">
          <v-avatar size="40" color="success" variant="tonal" class="rounded-xl">
            <v-icon size="22">mdi-shield-lock-outline</v-icon>
          </v-avatar>
          <div>
            <h4 class="text-subtitle-1 font-weight-black mb-0">3. سياسات الأمان والتشفير وطريقة التسليم</h4>
            <span class="text-caption text-medium-emphasis">ضبط تشفير الحزمة وفك الحجب التلقائي وتوجيهات الكنترول</span>
          </div>
        </div>

        <div class="px-5 py-3 rounded-xl border-subtle mb-3">
          <v-switch
            :model-value="dispatchForm.is_encrypted"
            color="primary"
            label="تشفير محتوى الحزمة والأسئلة (AES-256 GCM)"
            inset
            density="compact"
            hide-details
            class="ms-1"
            @update:model-value="updateField('is_encrypted', $event)"
          />
          <div class="text-caption text-medium-emphasis mt-1">
            يضمن عدم إمكانية استعراض أو تسريب نماذج الأسئلة قبل حلول موعد الإتاحة المحدد رسمياً.
          </div>
        </div>

        <div class="px-5 py-3 rounded-xl border-subtle mb-3">
          <v-switch
            :model-value="dispatchForm.auto_unlock"
            color="success"
            label="فك التشفير التلقائي فور حلول موعد الإتاحة"
            inset
            density="compact"
            hide-details
            class="ms-1"
            @update:model-value="updateField('auto_unlock', $event)"
          />
          <div class="text-caption text-medium-emphasis mt-1">
            توليد وتوفير مفتاح فك التشفير ذاتياً لنظام المؤسسة عند الوقت المحدد دون تدخل يدوي.
          </div>
        </div>

        <div class="pa-3 rounded-xl border-subtle mb-4">
          <div class="text-caption font-weight-bold text-primary mb-1 d-flex align-center gap-1">
            <v-icon size="16" color="success">mdi-check-circle-outline</v-icon>
            <span>نمط تنفيذ الاختبار المعتمد:</span>
          </div>
          <div class="text-body-2 font-weight-medium">
            طباعة كراسات الأسئلة بنماذجها المتعددة + أوراق إجابة OMR مخصصة للطلاب.
          </div>
        </div>

        <v-row dense>
          <custom-text-note
            :model-value="dispatchForm.notes"
            cols="12"
            label="توجيهات وملاحظات للكنترول (اختياري)"
            placeholder="اكتب أي تعليمات خاصة بتسليم النماذج أو لجان الامتحان..."
            icon="note-text-outline"
            :max-length="1000"
            :rules="[$max_length(1000)]"
            @update:model-value="updateField('notes', $event)"
          />
        </v-row>
      </div>
    </v-col>
  </v-row>
</template>

<script setup>
defineProps({
  selectedExam: { type: Object, default: null },
  totalResolvedSchoolsCount: { type: Number, default: 0 },
  dispatchForm: { type: Object, required: true },
  activeSection: { type: Number, default: 1 },
  getPreDeterminedScopeTitle: { type: Function, required: true },
  formatDateTime: { type: Function, required: true },
})

const emit = defineEmits(['update:activeSection', 'apply-timing-preset', 'update-field'])

const sectionNavItems = [
  { id: 1, title: '1. بيانات المهمة والملخص', desc: 'المسمى والاختبار والنطاق', icon: 'mdi-file-document-check-outline', color: 'primary' },
  { id: 2, title: '2. المحطات والمواعيد الزمنية', desc: 'الإرسال، الإتاحة، انعقاد الامتحان', icon: 'mdi-clock-outline', color: 'primary' },
  { id: 3, title: '3. سياسات الأمان والتشفير', desc: 'التشفير وفك الحجب والتوجيهات', icon: 'mdi-shield-lock-outline', color: 'success' },
]

function updateField(key, value) {
  emit('update-field', { key, value })
}
</script>
