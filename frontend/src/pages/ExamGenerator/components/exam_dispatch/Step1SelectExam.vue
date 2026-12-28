<template>
  <v-row class="step1-master-detail-row">
    <!-- RIGHT COLUMN: SECTOR SIDEBAR + SELECTED EXAM SUMMARY -->
    <v-col cols="12" md="4" lg="3">
      <div class="step1-sidebar-card pa-4 rounded-2xl border-subtle">
        <div class="sidebar-header mb-3 pb-3 border-b-subtle d-flex align-center justify-space-between">
          <h4 class="text-subtitle-1 font-weight-black mb-0 d-flex align-center gap-2">
            <v-icon size="20" :color="validatedOnce && !isSelectionReady ? 'error' : 'primary'">
              mdi-format-list-bulleted-square
            </v-icon>
            القطاع التعليمي
          </h4>
          <v-chip
            v-if="validatedOnce && !isSelectionReady"
            size="x-small"
            color="error"
            variant="tonal"
            label
            class="font-weight-medium"
          >
            مطلوب اختيار
          </v-chip>
          <v-chip
            v-else
            size="x-small"
            color="primary"
            variant="tonal"
            label
            class="font-weight-medium"
          >
            {{ totalApprovedCount }} معتمد
          </v-chip>
        </div>

        <div class="step1-nav-list d-flex flex-column gap-2">
          <div
            v-for="opt in institutionTypeFilterTabs"
            :key="opt.value"
            class="step1-nav-item pa-3 rounded-xl cursor-pointer"
            :class="{ 'is-active': filterExamInstitutionType === opt.value }"
            @click="$emit('update:filterExamInstitutionType', opt.value)"
          >
            <div class="d-flex align-center gap-3">
              <v-avatar
                size="36"
                :color="filterExamInstitutionType === opt.value ? 'primary' : 'surface-variant'"
                :variant="filterExamInstitutionType === opt.value ? 'flat' : 'tonal'"
                class="rounded-lg flex-shrink-0"
              >
                <v-icon size="18" :color="filterExamInstitutionType === opt.value ? 'white' : 'medium-emphasis'">
                  {{ opt.icon }}
                </v-icon>
              </v-avatar>
              <div class="flex-grow-1" style="min-width: 0;">
                <div class="d-flex align-center justify-space-between gap-2">
                  <span
                    class="text-subtitle-2 font-weight-bold text-truncate d-block"
                    :class="{ 'text-primary': filterExamInstitutionType === opt.value }"
                  >
                    {{ opt.label }}
                  </span>
                  <v-chip
                    size="x-small"
                    :color="opt.count > 0 ? 'primary' : 'secondary'"
                    variant="tonal"
                    label
                    class="font-weight-medium flex-shrink-0 font-mono"
                  >
                    {{ opt.count }}
                  </v-chip>
                </div>
                <span class="text-caption text-medium-emphasis d-block text-truncate">
                  {{ opt.count > 0 ? `${opt.count} اختبار معتمد جاهز` : 'لا توجد اختبارات معتمدة' }}
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- Selected Exam Compact Recap inside Sidebar -->
        <div class="mt-4 pt-4 border-t-subtle">
          <div class="text-caption font-weight-bold text-medium-emphasis mb-2 d-flex align-center gap-1">
            <v-icon size="15" :color="isSelectionReady ? 'success' : 'secondary'">
              {{ isSelectionReady ? 'mdi-check-decagram' : 'mdi-file-document-outline' }}
            </v-icon>
            <span>الاختبار المحدد حالياً</span>
          </div>
          <div v-if="selectedExam" class="pa-3 rounded-xl border-subtle bg-surface">
            <div class="text-subtitle-2 font-weight-bold text-high-emphasis mb-1">
              {{ selectedExam.title }}
            </div>
            <div class="text-caption text-medium-emphasis d-flex flex-column gap-1">
              <span>الرمز: <strong class="font-mono">{{ selectedExam.uniqueCode || selectedExam.unique_code }}</strong></span>
              <span>المادة: <strong>{{ selectedExam.subject_name || 'عام' }}</strong></span>
              <span>العام: <strong>{{ selectedExam.year_name || '—' }}</strong></span>
              <span>النطاق: <strong>{{ getPreDeterminedScopeTitle(selectedExam) }}</strong></span>
            </div>
          </div>
          <div v-else class="pa-3 rounded-xl border-subtle text-caption text-medium-emphasis">
            اختر أحد الاختبارات المعتمدة من القائمة المجاورة للمتابعة إلى نطاق المؤسسات.
          </div>
        </div>
      </div>
    </v-col>

    <!-- LEFT COLUMN: APPROVED EXAMS SELECTION PANEL -->
    <v-col cols="12" md="8" lg="9" style="min-width: 0;">
      <div class="section-group-card pa-6 rounded-2xl">
        <div class="matrix-subtab-header">
          <div class="d-flex align-center gap-3">
            <v-avatar size="40" color="primary" variant="tonal" class="rounded-xl">
              <v-icon size="22">mdi-file-document-check-outline</v-icon>
            </v-avatar>
            <div>
              <h4 class="text-subtitle-1 font-weight-black mb-0">1. اختيار الاختبار المعتمد للتوزيع والتصدير</h4>
              <span class="text-caption text-medium-emphasis">
                اختر اختباراً معتمداً من بنك الأسئلة لجدولة إرساله المشفّر وتحديد نافذة الطباعة
              </span>
            </div>
          </div>
          <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium">
            {{ filteredAvailableExams.length }} اختبار متاح
          </v-chip>
        </div>

        <!-- Active Distribution Warning Alert -->
        <v-alert
          v-if="selectedExam && activeDist"
          type="warning"
          variant="tonal"
          class="rounded-xl mb-4"
        >
          <div class="d-flex align-center justify-space-between flex-wrap gap-2">
            <div>
              <div class="text-subtitle-2 font-weight-bold">
                توجد مهمة توزيع نشطة لهذا الاختبار بالفعل (#{{ activeDist.id }}: {{ activeDist.title }})
              </div>
              <div class="text-caption mt-1">
                الحالة الحالية: <strong>{{ activeDist.status_display }}</strong>. لا يمكن إنشاء مهمة ثانية حتى تكتمل المهمة السابقة أو يتم إلغاؤها أولاً.
              </div>
            </div>
            <custom-btn
              type="show"
              label="فتح المتابعة الحية"
              icon="mdi-radar"
              color="warning"
              variant="flat"
              class="font-weight-bold rounded-lg px-4"
              :click="() => $emit('open-live-monitor', activeDist)"
            />
          </div>
        </v-alert>

        <!-- Empty State -->
        <div v-if="!loading && filteredAvailableExams.length === 0" class="pa-10 text-center border-subtle rounded-2xl">
          <v-icon size="48" color="secondary" class="mb-2">mdi-file-document-alert-outline</v-icon>
          <div class="text-subtitle-1 font-weight-bold">
            لا توجد اختبارات معتمدة في هذا القطاع حالياً
          </div>
          <div class="text-caption text-medium-emphasis mt-1">
            يمكنك اعتماد اختبارات جديدة من شاشة «أرشيف الاختبارات» أو التبديل إلى قطاع آخر من القائمة اليمنى.
          </div>
        </div>

        <!-- Exams Custom Data Table -->
        <div v-else class="rounded-xl overflow-hidden border-subtle">
          <custom-data-table
            :headers="wizardExamHeaders"
            :items="wizardExamsTableItems"
            :getData="getWizardExamsData"
            :customLoading="loading"
            class="bg-transparent"
            :hasFilter="false"
            :log="false"
            :restore="false"
            :showSelect="false"
            :editItem="false"
            :actions="false"
            :numbering="false"
          >
            <template #item-slot="{ item, key }">
              <template v-if="key === 'select'">
                <div class="text-center py-1">
                  <custom-btn
                    type="show"
                    :label="selectedExam?.id === item.id ? 'محدد' : 'تحديد'"
                    :icon="selectedExam?.id === item.id ? 'mdi-radiobox-marked' : 'mdi-radiobox-blank'"
                    :color="selectedExam?.id === item.id ? 'primary' : 'secondary'"
                    :variant="selectedExam?.id === item.id ? 'flat' : 'outlined'"
                    class="font-weight-bold rounded-lg"
                    :disabled="Boolean(getExamActiveDistribution(item))"
                    :click="() => $emit('select-exam', item)"
                  />
                </div>
              </template>

              <template v-else-if="key === 'title'">
                <div
                  class="cursor-pointer py-1"
                  @click="!getExamActiveDistribution(item) && $emit('select-exam', item)"
                >
                  <div class="font-weight-bold text-body-2">{{ item.title }}</div>
                  <div class="text-caption text-medium-emphasis font-mono">
                    {{ item.uniqueCode || item.unique_code }}
                  </div>
                </div>
              </template>

              <template v-else-if="key === 'subject_name'">
                <div class="py-1">
                  <div class="text-body-2 font-weight-bold">{{ item.subject_name || 'عام' }}</div>
                  <div class="text-caption text-medium-emphasis">{{ item.year_name || '—' }}</div>
                </div>
              </template>

              <template v-else-if="key === 'target_scope_level'">
                <div class="py-1">
                  <div class="text-body-2 font-weight-medium">
                    {{ item.target_scope_level === 'governorate' ? 'محافظات محددة' : item.target_scope_level === 'directorate' ? 'مديريات محددة' : item.target_scope_level === 'school' ? 'مدارس محددة' : 'نطاق شامل' }}
                  </div>
                  <div class="text-caption text-medium-emphasis">
                    {{ item.versions_count || 1 }} نماذج • {{ item.questions_count || 0 }} سؤالاً
                  </div>
                </div>
              </template>

              <template v-else-if="key === 'distribution_status'">
                <v-chip
                  v-if="getExamActiveDistribution(item)"
                  size="x-small"
                  color="warning"
                  variant="tonal"
                  class="font-weight-medium"
                >
                  قيد التوزيع ({{ getExamActiveDistribution(item).status_display }})
                </v-chip>
                <v-chip
                  v-else
                  size="x-small"
                  color="success"
                  variant="tonal"
                  class="font-weight-medium"
                >
                  جاهز للجدولة
                </v-chip>
              </template>
            </template>
          </custom-data-table>
        </div>
      </div>
    </v-col>
  </v-row>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  institutionTypeFilterTabs: { type: Array, required: true },
  filterExamInstitutionType: { type: String, required: true },
  filteredAvailableExams: { type: Array, required: true },
  wizardExamHeaders: { type: Array, required: true },
  wizardExamsTableItems: { type: Object, required: true },
  getWizardExamsData: { type: Function, required: true },
  loading: { type: Boolean, default: false },
  selectedExam: { type: Object, default: null },
  validatedOnce: { type: Boolean, default: false },
  getExamActiveDistribution: { type: Function, required: true },
  getPreDeterminedScopeTitle: { type: Function, required: true },
})

defineEmits(['update:filterExamInstitutionType', 'select-exam', 'open-live-monitor'])

const totalApprovedCount = computed(() =>
  props.institutionTypeFilterTabs.reduce((acc, item) => acc + (item.count || 0), 0)
)

const activeDist = computed(() =>
  props.selectedExam ? props.getExamActiveDistribution(props.selectedExam) : null
)

const isSelectionReady = computed(() => Boolean(props.selectedExam) && !activeDist.value)
</script>
