<template>
  <div class="qb-omr-exams-linking-v4 pa-4 pa-md-6">
    <!-- الفلاتر المتسلسلة الإلزامية حتى المركز الامتحاني والمادة (إطار أحمر فقط بدون نوافذ منبثقة) -->
    <filter-fields
      label="خيارات التصفية والبحث في الاختبارات الجاهزة للاستلام والتصحيح"
      class="main-card border-0 pa-5 rounded-2xl mb-4 elevation-1"
    >
      <v-row dense class="align-center">
        <!-- 1. نوع المؤسسة التعليمية -->
        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterInstitutionType"
            name="InstitutionType"
            placeholder="نوع المؤسسة التعليمية"
            label="نوع المؤسسة التعليمية *"
            cols="12"
            :add="false"
            :error-messages="fieldError('institution')"
            @update:model-value="onInstitutionTypeChange"
          />
        </v-col>

        <!-- 2. المحافظة -->
        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterGovernorate"
            name="Governorate"
            placeholder="المحافظة"
            label="المحافظة *"
            cols="12"
            :add="false"
            :disabled="!filterInstitutionType"
            :error-messages="fieldError('governorate')"
            @update:model-value="onGovernorateChange"
          />
        </v-col>

        <!-- 3. المديرية (مدارس) -->
        <v-col v-if="isSchoolFilter" cols="12" sm="6" md="3">
          <auto-list
            v-model="filterDirectorate"
            name="Directorate"
            :param="filterGovernorate"
            :placeholder="filterGovernorate ? 'المديرية' : 'اختر المحافظة أولاً'"
            label="المديرية *"
            cols="12"
            :add="false"
            :disabled="!filterGovernorate"
            :error-messages="fieldError('directorate')"
            @update:model-value="onDirectorateChange"
          />
        </v-col>

        <!-- 4. المركز الامتحاني (مدارس) أو المؤسسة (جامعات/معاهد) -->
        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-if="isSchoolFilter"
            v-model="filterExamCenter"
            name="ExamCenter"
            :param="centerFilterParam"
            :placeholder="filterDirectorate ? 'المركز الامتحاني' : 'اختر المديرية أولاً'"
            label="المركز الامتحاني *"
            cols="12"
            :add="false"
            :disabled="!filterDirectorate"
            :error-messages="fieldError('center')"
            @update:model-value="hasAppliedFilter = false; exams = []"
          />
          <auto-list
            v-else
            v-model="filterOrganization"
            name="Organization"
            :param="orgParam"
            :placeholder="filterGovernorate ? orgFieldLabel : 'اختر المحافظة أولاً'"
            :label="`${orgFieldLabel} *`"
            cols="12"
            :add="false"
            :disabled="!filterGovernorate"
            :error-messages="fieldError('organization')"
          />
        </v-col>

        <!-- فلاتر المدارس -->
        <template v-if="filterInstitutionType === 'school'">
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterStage"
              name="Stage"
              label="المرحلة الدراسية *"
              placeholder="المرحلة الدراسية"
              cols="12"
              :add="false"
              :disabled="!filterExamCenter"
              :error-messages="fieldError('stage')"
              @update:model-value="onStageChange"
            />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterClassTrack"
              name="ClassTrackByStage"
              :param="filterStage"
              label="الصف والمسار المدرسي *"
              placeholder="الصف والمسار المدرسي"
              cols="12"
              :add="false"
              :disabled="!filterStage"
              :error-messages="fieldError('classTrack')"
              @update:model-value="onClassTrackChange"
            />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list
              v-model="filterSubject"
              name="Subject"
              :param="subjectFilterParam"
              label="المادة الدراسية (اختياري)"
              :placeholder="filterClassTrack ? 'كل المواد (أو اختر مادة)' : 'اختر الصف والمسار أولاً'"
              cols="12"
              :add="false"
              :disabled="!filterClassTrack"
            />
          </v-col>
        </template>

        <!-- فلاتر الجامعات -->
        <template v-if="filterInstitutionType === 'university'">
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterCollege" name="College" label="الكلية الجامعية *" placeholder="الكلية الجامعية" cols="12" :add="false" :disabled="!filterOrganization" :error-messages="fieldError('college')" @update:model-value="onCollegeChange" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterDepartment" name="DepartmentByCollege" :param="filterCollege" label="القسم الأكاديمي *" placeholder="القسم الأكاديمي" cols="12" :add="false" :disabled="!filterCollege" :error-messages="fieldError('department')" @update:model-value="onDepartmentChange" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterSpecialization" name="Specialization" :param="filterDepartment" label="التخصص والبرنامج *" placeholder="التخصص والبرنامج" cols="12" :add="false" :disabled="!filterDepartment" :error-messages="fieldError('specialization')" @update:model-value="onSpecializationChange" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterSemesterSubject" name="SemesterSubject" :param="filterSpecialization" label="مقرر الفصل الجامعي (اختياري)" placeholder="كل المقررات (أو اختر مقرراً)" cols="12" :add="false" :disabled="!filterSpecialization" />
          </v-col>
        </template>

        <!-- فلاتر المعاهد -->
        <template v-if="filterInstitutionType === 'institute'">
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterInstituteField" name="InstituteField" label="المجال المهني / التقني *" placeholder="المجال المهني / التقني" cols="12" :add="false" :disabled="!filterOrganization" :error-messages="fieldError('instituteField')" @update:model-value="onInstituteFieldChange" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterInstituteEducationSystem" name="InstituteEducationSystem" :param="filterInstituteField" label="نظام التعليم والتدريب *" placeholder="نظام التعليم والتدريب" cols="12" :add="false" :disabled="!filterInstituteField" :error-messages="fieldError('instituteSystem')" @update:model-value="onInstituteEducationSystemChange" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterInstituteSpecialization" name="InstituteSpecialization" :param="instituteSpecParam" label="التخصص المهني *" placeholder="التخصص المهني" cols="12" :add="false" :disabled="!filterInstituteEducationSystem" :error-messages="fieldError('instituteSpec')" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterInstituteSubject" name="InstituteSubject" :param="instituteSubjectParam" label="المادة الدراسية للمعهد (اختياري)" placeholder="كل المواد (أو اختر مادة)" cols="12" :add="false" :disabled="!filterInstituteSpecialization" />
          </v-col>
        </template>

        <!-- أزرار الفلترة والاستلام السريع بالملصق -->
        <v-col cols="auto" class="d-flex align-center flex-wrap gap-2 mb-6">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold px-5"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold"
          />
          <v-divider vertical class="mx-1" style="height: 28px;" />
          <custom-btn
            icon="mdi-image-search-outline"
            variant="tonal"
            color="primary"
            label="رفع ملصق مظروف (صورة / PDF)"
            :loading="quickScanning"
            :click="() => quickFileInputRef?.click()"
          />
          <custom-btn
            icon="mdi-camera-outline"
            variant="tonal"
            color="info"
            label="تصوير ملصق المظروف"
            :loading="quickScanning"
            :click="() => (quickCameraDialog = true)"
          />
          <input ref="quickFileInputRef" type="file" accept="image/*,.pdf,application/pdf" class="d-none" @change="onQuickLabelFile" />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- شريط شفاف لبوابة الحوكمة الصارمة -->
    <v-alert type="info" variant="tonal" density="compact" class="mb-3 rounded-lg">
      <template v-if="!hasAppliedFilter">
        حدّد الفلاتر الإلزامية حتى <strong>{{ isSchoolFilter ? 'المركز الامتحاني والصف والمسار' : 'المؤسسة والتخصص' }}</strong> ثم اضغط «فلترة» لعرض كل مواد الاختبارات <strong>المكتمل طباعتها رسمياً</strong> في النظام 3 (المادة اختيارية).
      </template>
      <template v-else>
        يُعرض هنا <strong>{{ exams.length }}</strong> اختبار مكتمل الطباعة فقط.
        <span v-if="hiddenUnprintedCount > 0">
          (تم حجب <strong>{{ hiddenUnprintedCount }}</strong> اختبار ما زال قيد الجدولة أو الطباعة في النظام 3.)
        </span>
      </template>
    </v-alert>

    <!-- الجدول الرئيسي بالأعمدة الـ 9 النظيفة -->
    <div class="main-card rounded-2xl mb-6 overflow-x-auto">
      <custom-data-table
        v-bind="{
          items: displayedTableItems,
          getData: getExamsData,
          headers,
          loading,
          actionList: examActionList,
        }"
        :hasFilter="false"
        :log="false"
        :restore="false"
      >
        <template #item-slot="{ item, key }">
          <!-- 1. اسم الاختبار -->
          <template v-if="key === 'exam_info'">
            <div
              class="py-2 cursor-pointer exam-row-title-trigger"
              title="انقر لفتح استلام المظاريف وعرض مفاتيح الإجابة وكشف الطلاب"
              @click.stop="openExamHub(item, 'envelopes')"
            >
              <div class="font-weight-bold text-body-2 text-on-surface exam-clickable-title text-truncate" style="max-width: 240px;" :title="item.title">
                {{ item.title }}
              </div>
              <div v-if="item.order_number" class="text-caption text-medium-emphasis font-mono mt-1">
                {{ item.order_number }}
              </div>
            </div>
          </template>

          <!-- 2. المادة -->
          <template v-else-if="key === 'subject_info'">
            <span class="font-weight-bold text-body-2 text-primary">{{ item.subject_name || '—' }}</span>
          </template>

          <!-- 3. المحافظة -->
          <template v-else-if="key === 'governorate'">
            <span class="text-body-2 font-weight-medium">{{ item.governorate || '—' }}</span>
          </template>

          <!-- 4. المديرية -->
          <template v-else-if="key === 'directorate'">
            <span class="text-body-2 font-weight-medium">{{ item.exam_center_directorate || item.directorate || '—' }}</span>
          </template>

          <!-- 5. المركز الامتحاني (الاسم الحقيقي من ExamCenter المطابق للفلتر) -->
          <template v-else-if="key === 'school_center'">
            <div>
              <span class="font-weight-bold text-body-2">{{ item.exam_center_name || item.school_center || '—' }}</span>
              <v-tooltip v-if="(item.exam_centers_count || 0) > 1 && !filterExamCenter" location="top">
                <template #activator="{ props: tProps }">
                  <span v-bind="tProps" class="text-caption text-primary font-weight-bold ms-1 cursor-pointer">
                    (+{{ item.exam_centers_count - 1 }})
                  </span>
                </template>
                <span>{{ (item.exam_centers_list || []).join('، ') }}</span>
              </v-tooltip>
            </div>
          </template>

          <!-- 6. عدد النماذج -->
          <template v-else-if="key === 'versions_count'">
            <div class="text-center cursor-pointer" @click.stop="openExamHub(item, 'keys')">
              <span class="font-weight-bold font-mono text-body-2">{{ item.versions_count || (item.versions || []).length }}</span>
              <span class="text-caption text-medium-emphasis ms-1">نموذج</span>
            </div>
          </template>

          <!-- 7. عدد الطلاب (من الطباعة / المظاريف) -->
          <template v-else-if="key === 'students_count'">
            <div class="text-center cursor-pointer" @click.stop="openExamHub(item, 'roster')">
              <span class="font-weight-bold font-mono text-body-2">
                {{ item.envelopes_expected_students || item.registered_students_count || 0 }}
              </span>
              <span class="text-caption text-medium-emphasis ms-1">طالب</span>
            </div>
          </template>

          <!-- 8. عدد المظاريف -->
          <template v-else-if="key === 'envelopes_count'">
            <div class="text-center cursor-pointer" @click.stop="openExamHub(item, 'envelopes')">
              <div class="font-weight-bold font-mono text-body-2">
                {{ item.envelopes_received || 0 }} / {{ item.envelopes_total || 0 }}
              </div>
              <div v-if="item.open_discrepancies_count > 0" class="text-caption text-error font-weight-bold">
                {{ item.open_discrepancies_count }} محضر
              </div>
            </div>
          </template>

          <!-- 9. حالة الاستلام -->
          <template v-else-if="key === 'receipt_status'">
            <v-chip
              size="small"
              :color="receiptStatusColor(item.receipt_status)"
              variant="tonal"
              class="font-weight-medium"
            >
              {{ item.receipt_status_label || 'بانتظار الاستلام' }}
            </v-chip>
          </template>
        </template>
      </custom-data-table>
    </div>

    <!-- نافذة استلام المظاريف وتجهيز الاختبار للتصحيح (3 تبويبات فقط) -->
    <custom-dialog
      v-model="detailsDialog"
      :title="`استلام وتجهيز الاختبار — ${activeExam?.title || ''}`"
      width="1340"
      height="92vh"
    >
      <div class="d-flex flex-column" style="height: 100%;">
        <!-- شريط تعريف الاختبار الرسمي -->
        <div class="official-hub-header rounded-lg pa-3 px-4 mb-3 d-flex align-center justify-space-between flex-wrap gap-3">
          <div class="d-flex align-center flex-wrap gap-3 text-caption text-medium-emphasis">
            <span class="d-inline-flex align-center gap-1 text-primary font-weight-medium">
              <v-icon size="15" color="primary">mdi-book-open-page-variant-outline</v-icon>
              {{ activeExam?.subject_name || '—' }}
            </span>
            <span class="text-disabled">•</span>
            <span>{{ activeExam?.governorate || '—' }}{{ (activeExam?.exam_center_directorate || activeExam?.directorate) ? ` — ${activeExam.exam_center_directorate || activeExam.directorate}` : '' }}</span>
            <template v-if="activeExam?.exam_center_name || activeExam?.school_center">
              <span class="text-disabled">•</span>
              <span>{{ activeExam.exam_center_name || activeExam.school_center }}</span>
            </template>
            <template v-if="activeExam?.order_number">
              <span class="text-disabled">•</span>
              <span class="font-mono">{{ activeExam.order_number }}</span>
            </template>
          </div>
          <div class="d-flex align-center flex-wrap gap-2">
            <v-chip label size="small" color="success" variant="tonal" class="font-weight-medium">
              مكتمل الطباعة
            </v-chip>
            <v-chip label size="small" color="primary" variant="tonal" class="font-mono">
              {{ activeExam?.versions_count || examDetails?.versions?.length || 0 }} نموذج
            </v-chip>
            <v-chip
              label
              size="small"
              :color="activePendingCount === 0 && (activeExam?.envelopes_total || 0) > 0 ? 'success' : 'info'"
              variant="tonal"
              class="font-weight-medium font-mono"
            >
              المعتمدة: {{ activeExam?.envelopes_received || 0 }} / {{ activeExam?.envelopes_total || 0 }}
            </v-chip>
            <v-chip
              v-if="activePendingCount > 0"
              label
              size="small"
              color="warning"
              variant="tonal"
              class="font-weight-medium font-mono"
            >
              المتبقي: {{ activePendingCount }} مظروف
            </v-chip>
            <v-chip
              v-else-if="(activeExam?.envelopes_total || 0) > 0"
              label
              size="small"
              color="success"
              variant="flat"
              class="font-weight-medium"
            >
              معتمد بالكامل للمسح
            </v-chip>
          </div>
        </div>

        <!-- شريط الـ 3 تبويبات المركّزة فقط -->
        <div class="pb-3">
          <div class="exam-hub-nav-container">
            <button
              type="button"
              class="exam-hub-nav-item"
              :class="{ 'is-active': hubActiveTab === 'envelopes' }"
              @click="hubActiveTab = 'envelopes'; visitedTabs.add('envelopes')"
            >
              <span class="hub-step-num">1</span>
              <v-icon size="17" class="nav-icon">mdi-barcode-scan</v-icon>
              <span>استلام المظاريف</span>
            </button>

            <button
              type="button"
              class="exam-hub-nav-item"
              :class="{ 'is-active': hubActiveTab === 'keys' }"
              @click="hubActiveTab = 'keys'; visitedTabs.add('keys')"
            >
              <span class="hub-step-num">2</span>
              <v-icon size="17" class="nav-icon">mdi-key-variant</v-icon>
              <span>مفاتيح الإجابة (للعرض فقط)</span>
            </button>

            <button
              type="button"
              class="exam-hub-nav-item"
              :class="{ 'is-active': hubActiveTab === 'roster' }"
              @click="hubActiveTab = 'roster'; visitedTabs.add('roster')"
            >
              <span class="hub-step-num">3</span>
              <v-icon size="17" class="nav-icon">mdi-account-school-outline</v-icon>
              <span>كشف الطلاب والجلوس (للمطابقة)</span>
            </button>
          </div>
        </div>

        <v-card-text class="pa-3 pa-md-4 exam-hub-body flex-grow-1 overflow-y-auto rounded-lg border">
          <div v-if="loadingDetails" class="text-center py-12">
            <v-progress-circular indeterminate color="primary" size="40" class="mb-3" />
            <p class="text-body-2 font-weight-medium text-medium-emphasis">جاري تحميل بيانات الاختبار والمظاريف...</p>
          </div>

          <div v-else-if="activeExam">
            <!-- TAB 1: استلام المظاريف والباركود -->
            <ExamEnvelopesReceiptTab
              v-if="visitedTabs.has('envelopes')"
              v-show="hubActiveTab === 'envelopes'"
              :active-exam="activeExam"
              :center-id="filterExamCenter"
              :initial-envelope-code="quickEnvelopeCode"
              @initial-code-consumed="quickEnvelopeCode = ''"
              @updated="onEnvelopesUpdated"
            />

            <!-- TAB 2: مفاتيح الإجابة (مقفلة للعرض فقط) -->
            <div v-if="visitedTabs.has('keys')" v-show="hubActiveTab === 'keys'">
              <v-alert type="info" variant="tonal" density="compact" class="mb-3">
                مفاتيح الإجابة معتمدة ومقفلة تلقائياً منذ اعتماد الاختبار (أو استيراده من Excel) — تُعرض هنا للمراجعة فقط.
              </v-alert>
              <ExamAnswerKeysTab
                v-if="examDetails"
                :active-exam="activeExam"
                :exam-details="examDetails"
                v-model:active-version-tab="activeVersionTab"
                @open-question-paper-modal="keyBookletDialog = true"
              />
            </div>

            <!-- TAB 3: كشف الطلاب والجلوس (للمطابقة فقط) -->
            <ExamStudentsRosterTab
              v-if="visitedTabs.has('roster') && examDetails"
              v-show="hubActiveTab === 'roster'"
              ref="rosterTabRef"
              :active-exam="activeExam"
              :exam-details="examDetails"
              :center-id="filterExamCenter"
              :directorate-id="filterDirectorate"
            />
          </div>
        </v-card-text>
      </div>

      <template #actions>
        <div class="d-flex justify-space-between align-center flex-wrap gap-2 w-100">
          <div class="text-caption text-medium-emphasis">
            <template v-if="activePendingCount > 0">
              المعتمد: <strong class="font-mono">{{ activeExam?.envelopes_received || 0 }}</strong> — المتبقي: <strong class="font-mono text-warning">{{ activePendingCount }}</strong> مظروف (يظهر زر الانتقال للمسح الآلي فور اعتماد جميع المظاريف)
            </template>
            <template v-else-if="(activeExam?.envelopes_total || 0) > 0">
              تم اعتماد جميع مظاريف هذا المركز (<span class="font-mono">{{ activeExam?.envelopes_received || 0 }} / {{ activeExam?.envelopes_total || 0 }}</span>) — جاهز للمسح الآلي والتصحيح
            </template>
            <template v-else>
              بوابة الاستلام والتجهيز للتصحيح — لا تستقبل إلا الاختبارات المكتمل طبعها
            </template>
          </div>
          <div class="d-flex align-center gap-2">
            <custom-btn
              v-if="activeExam?.id"
              :icon="isReceiptApproved(activeExam) ? 'mdi-scanner' : 'mdi-lock-outline'"
              :color="isReceiptApproved(activeExam) ? 'success' : 'secondary'"
              :variant="isReceiptApproved(activeExam) ? 'flat' : 'tonal'"
              :disabled="!isReceiptApproved(activeExam)"
              :label="isReceiptApproved(activeExam) ? 'اعتماد والانتقال للمسح الآلي' : (activePendingCount > 0 ? `اعتماد والانتقال للمسح (متبقٍ ${activePendingCount})` : 'بانتظار استلام المظاريف')"
              :click="() => isReceiptApproved(activeExam) && goToScanner(activeExam)"
            />
            <custom-btn
              type="cancel"
              variant="outlined"
              label="إغلاق النافذة"
              :click="() => (detailsDialog = false)"
            />
          </div>
        </div>
      </template>
    </custom-dialog>

    <!-- نافذة المعاينة المتقابلة: كراسة الأسئلة + ورقة التظليل المظلّلة حسب المفتاح -->
    <ExamKeyAndBookletDialog
      v-model="keyBookletDialog"
      :active-exam="activeExam"
      :exam-details="examDetails"
      v-model:active-version-tab="activeVersionTab"
    />

    <!-- نافذة تصوير ملصق المظروف من شاشة الفلاتر مباشرة -->
    <EnvelopeCameraScanDialog
      v-model="quickCameraDialog"
      :capturing="quickScanning"
      @captured="runQuickEnvelopeLookup"
    />

    <!-- نافذة الاعتماد السريع لمظاريف المركز -->
    <QuickApproveReceiptDialog
      v-model="quickApproveDialog"
      :exam="quickApproveExam"
      :center-id="filterExamCenter"
      @approved="onQuickApproveDone"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick, getCurrentInstance } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import api from '@/services/omr/client.js'
import ExamEnvelopesReceiptTab from './exam_hub/ExamEnvelopesReceiptTab.vue'
import ExamStudentsRosterTab from './exam_hub/ExamStudentsRosterTab.vue'
import ExamAnswerKeysTab from './exam_hub/ExamAnswerKeysTab.vue'
import ExamKeyAndBookletDialog from './exam_hub/ExamKeyAndBookletDialog.vue'
import EnvelopeCameraScanDialog from './exam_hub/EnvelopeCameraScanDialog.vue'
import QuickApproveReceiptDialog from './exam_hub/QuickApproveReceiptDialog.vue'

const router = useRouter()
const route = useRoute()
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loading = ref(false)
const hasAppliedFilter = ref(false)
const validationAttempted = ref(false)
const hiddenUnprintedCount = ref(0)
const exams = ref([])
const searchQuery = ref('')

// الفلاتر
const filterInstitutionType = ref(null)
const filterGovernorate = ref(null)
const filterDirectorate = ref(null)
const filterExamCenter = ref(null)
const filterOrganization = ref(null)

const filterStage = ref(null)
const filterClassTrack = ref(null)
const filterSubject = ref(null)

const filterCollege = ref(null)
const filterDepartment = ref(null)
const filterSpecialization = ref(null)
const filterSemesterSubject = ref(null)

const filterInstituteField = ref(null)
const filterInstituteEducationSystem = ref(null)
const filterInstituteSpecialization = ref(null)
const filterInstituteSubject = ref(null)

const isSchoolFilter = computed(() => !filterInstitutionType.value || filterInstitutionType.value === 'school')
const orgFieldLabel = computed(() => (filterInstitutionType.value === 'university' ? 'الجامعة / الكلية' : 'المعهد / مركز التدريب'))

const centerFilterParam = computed(() => {
  const p = {}
  if (filterGovernorate.value) p.governorate = filterGovernorate.value
  if (filterDirectorate.value) p.directorate = filterDirectorate.value
  return Object.keys(p).length ? p : null
})

const orgParam = computed(() => {
  const p = { institution_type: filterInstitutionType.value || 'school' }
  if (filterGovernorate.value) p.governorate = filterGovernorate.value
  return p
})

const subjectFilterParam = computed(() => {
  const p = {}
  if (filterClassTrack.value) p.class_track = filterClassTrack.value
  if (filterStage.value) p.stage = filterStage.value
  return Object.keys(p).length ? p : null
})

const instituteSpecParam = computed(() => {
  const p = {}
  if (filterInstituteField.value) p.field = filterInstituteField.value
  if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
  return Object.keys(p).length ? p : null
})

const instituteSubjectParam = computed(() => (filterInstituteField.value ? { field: filterInstituteField.value } : null))

// تحقق متسلسل صارم بإطار أحمر فقط
const fieldError = (key) => {
  if (!validationAttempted.value) return ''
  const req = {
    institution: !filterInstitutionType.value && 'مطلوب',
    governorate: !filterGovernorate.value && 'مطلوب',
    directorate: isSchoolFilter.value && !filterDirectorate.value && 'مطلوب',
    center: isSchoolFilter.value && !filterExamCenter.value && 'مطلوب',
    organization: !isSchoolFilter.value && !filterOrganization.value && 'مطلوب',
    stage: filterInstitutionType.value === 'school' && !filterStage.value && 'مطلوب',
    classTrack: filterInstitutionType.value === 'school' && !filterClassTrack.value && 'مطلوب',
    college: filterInstitutionType.value === 'university' && !filterCollege.value && 'مطلوب',
    department: filterInstitutionType.value === 'university' && !filterDepartment.value && 'مطلوب',
    specialization: filterInstitutionType.value === 'university' && !filterSpecialization.value && 'مطلوب',
    instituteField: filterInstitutionType.value === 'institute' && !filterInstituteField.value && 'مطلوب',
    instituteSystem: filterInstitutionType.value === 'institute' && !filterInstituteEducationSystem.value && 'مطلوب',
    instituteSpec: filterInstitutionType.value === 'institute' && !filterInstituteSpecialization.value && 'مطلوب',
  }
  return req[key] || ''
}

const isFilterComplete = computed(() => {
  if (!filterInstitutionType.value || !filterGovernorate.value) return false
  if (filterInstitutionType.value === 'school') {
    return Boolean(filterDirectorate.value && filterExamCenter.value && filterStage.value && filterClassTrack.value)
  }
  if (filterInstitutionType.value === 'university') {
    return Boolean(filterOrganization.value && filterCollege.value && filterDepartment.value && filterSpecialization.value)
  }
  if (filterInstitutionType.value === 'institute') {
    return Boolean(filterOrganization.value && filterInstituteField.value && filterInstituteEducationSystem.value && filterInstituteSpecialization.value)
  }
  return false
})

// تفريغ الحقول التابعة عند التغيير
const onInstitutionTypeChange = () => {
  filterGovernorate.value = null
  filterDirectorate.value = null
  filterExamCenter.value = null
  filterOrganization.value = null
  filterStage.value = null
  filterClassTrack.value = null
  filterSubject.value = null
  filterCollege.value = null
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
  filterInstituteField.value = null
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteSubject.value = null
  hasAppliedFilter.value = false
  exams.value = []
}
const onGovernorateChange = () => {
  filterDirectorate.value = null
  filterExamCenter.value = null
  filterOrganization.value = null
  hasAppliedFilter.value = false
  exams.value = []
}
const onDirectorateChange = () => {
  filterExamCenter.value = null
  hasAppliedFilter.value = false
  exams.value = []
}
const onStageChange = () => {
  filterClassTrack.value = null
  filterSubject.value = null
}
const onClassTrackChange = () => {
  filterSubject.value = null
}
const onCollegeChange = () => {
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
}
const onDepartmentChange = () => {
  filterSpecialization.value = null
  filterSemesterSubject.value = null
}
const onSpecializationChange = () => {
  filterSemesterSubject.value = null
}
const onInstituteFieldChange = () => {
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteSubject.value = null
}
const onInstituteEducationSystemChange = () => {
  filterInstituteSpecialization.value = null
  filterInstituteSubject.value = null
}

// الأعمدة الـ 9 النظيفة
const headers = [
  { title: 'اسم الاختبار', key: 'exam_info', sortable: true, width: '230px' },
  { title: 'المادة', key: 'subject_info', sortable: true, align: 'center', width: '130px' },
  { title: 'المحافظة', key: 'governorate', sortable: true, align: 'center', width: '120px' },
  { title: 'المديرية', key: 'directorate', sortable: true, align: 'center', width: '130px' },
  { title: 'المركز الامتحاني', key: 'school_center', sortable: true, width: '185px' },
  { title: 'عدد النماذج', key: 'versions_count', sortable: false, align: 'center', width: '100px' },
  { title: 'عدد الطلاب', key: 'students_count', sortable: true, align: 'center', width: '100px' },
  { title: 'عدد المظاريف', key: 'envelopes_count', sortable: false, align: 'center', width: '110px' },
  { title: 'حالة الاستلام', key: 'receipt_status', sortable: false, align: 'center', width: '150px' },
]

const receiptStatusColor = (st) => {
  if (st === 'scanned_complete' || st === 'received_complete') return 'success'
  if (st === 'receipt_discrepancy') return 'error'
  if (st === 'partial_receipt' || st === 'scanning_in_progress') return 'info'
  if (st === 'no_envelopes') return 'secondary'
  return 'warning'
}

const APPROVED_RECEIPT_STATUSES = new Set([
  'received_complete',
  'receipt_discrepancy',
  'scanning_in_progress',
  'scanned_complete',
])
const isReceiptApproved = (item) => APPROVED_RECEIPT_STATUSES.has(item?.receipt_status)

const activePendingCount = computed(() =>
  Math.max(0, Number(activeExam.value?.envelopes_total || 0) - Number(activeExam.value?.envelopes_received || 0))
)

const quickApproveDialog = ref(false)
const quickApproveExam = ref(null)
const openQuickApproveDialog = (exam) => {
  quickApproveExam.value = exam
  quickApproveDialog.value = true
}
const onQuickApproveDone = async () => {
  if (hasAppliedFilter.value) await fetchExams()
  if (activeExam.value?.id) {
    const updated = exams.value.find((e) => Number(e.id) === Number(activeExam.value.id))
    if (updated) activeExam.value = { ...activeExam.value, ...updated }
  }
}

const examActionList = (item) => {
  const actions = [
    {
      title_ar: 'فتح نافذة الاستلام والتجهيز',
      title_en: 'Open Intake & Readiness',
      click: () => openExamHub(item, 'envelopes'),
    },
    {
      title_ar: 'اعتماد استلام سريع للمركز',
      title_en: 'Quick Approve Receipt',
      click: () => openQuickApproveDialog(item),
    },
  ]
  if (isReceiptApproved(item)) {
    actions.push({
      title_ar: 'الانتقال للمسح الآلي',
      title_en: 'Go to Scanner',
      click: () => goToScanner(item),
    })
  }
  return actions
}

const filteredExams = computed(() => {
  if (!hasAppliedFilter.value) return []
  const q = (searchQuery.value || '').trim().toLowerCase()
  if (!q) return exams.value
  return exams.value.filter(
    (e) =>
      String(e.title || '').toLowerCase().includes(q) ||
      String(e.subject_name || '').toLowerCase().includes(q) ||
      String(e.exam_center_name || '').toLowerCase().includes(q) ||
      String(e.school_center || '').toLowerCase().includes(q) ||
      String(e.order_number || '').toLowerCase().includes(q)
  )
})

const examsPage = ref(1)
const examsPageSize = ref(10)
const displayedTableItems = ref({
  results: [],
  count: 0,
  pagination: { count: 0, total: 0, num_pages: 1, current_page: 1 },
})

const getExamsData = async (params = {}) => {
  const p = params?.params || params || {}
  if (p.search !== undefined) searchQuery.value = (p.search || '').trim()
  const page = Number(p.page) || examsPage.value || 1
  const pageSize = Number(p.page_size) || examsPageSize.value || 10
  examsPage.value = page
  examsPageSize.value = pageSize
  const all = filteredExams.value
  const total = all.length
  const numPages = Math.ceil(total / pageSize) || 1
  const validPage = Math.min(Math.max(1, page), numPages)
  const start = (validPage - 1) * pageSize
  displayedTableItems.value = {
    results: all.slice(start, start + pageSize),
    count: total,
    pagination: { count: total, total, num_pages: numPages, current_page: validPage },
  }
  return displayedTableItems.value
}

watch(filteredExams, () => {
  examsPage.value = 1
  getExamsData({ page: 1, page_size: examsPageSize.value })
}, { immediate: true })

const applyFilters = () => {
  validationAttempted.value = true
  if (!isFilterComplete.value) return
  hasAppliedFilter.value = true
  fetchExams()
}

const resetFilters = () => {
  validationAttempted.value = false
  hasAppliedFilter.value = false
  searchQuery.value = ''
  exams.value = []
  filterInstitutionType.value = null
  onInstitutionTypeChange()
}

const fetchExams = async () => {
  loading.value = true
  try {
    const params = {
      institution_type: filterInstitutionType.value,
      governorate: filterGovernorate.value,
    }
    if (filterInstitutionType.value === 'school') {
      params.directorate = filterDirectorate.value
      params.center_id = filterExamCenter.value
      params.stage = filterStage.value
      params.class_track = filterClassTrack.value
      if (filterSubject.value) params.subject = filterSubject.value
    } else if (filterInstitutionType.value === 'university') {
      params.school = filterOrganization.value
      params.college = filterCollege.value
      params.department = filterDepartment.value
      params.specialization = filterSpecialization.value
      if (filterSemesterSubject.value) params.semester_subject = filterSemesterSubject.value
    } else if (filterInstitutionType.value === 'institute') {
      params.school = filterOrganization.value
      params.institute_field = filterInstituteField.value
      params.institute_education_system = filterInstituteEducationSystem.value
      params.institute_specialization = filterInstituteSpecialization.value
      if (filterInstituteSubject.value) params.institute_subject = filterInstituteSubject.value
    }
    const resp = await api.get('/api/omr/exam-linking/', { params })
    exams.value = resp.data?.results || []
    hiddenUnprintedCount.value = Number(resp.data?.hidden_unprinted_count || 0)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب الاختبارات المكتمل طباعتها' })
  } finally {
    loading.value = false
  }
}

// نافذة الاختبار (3 تبويبات فقط)
const detailsDialog = ref(false)
const loadingDetails = ref(false)
const activeExam = ref(null)
const examDetails = ref(null)
const hubActiveTab = ref('envelopes')
const visitedTabs = ref(new Set(['envelopes']))
const activeVersionTab = ref(0)
const keyBookletDialog = ref(false)
const quickFileInputRef = ref(null)
const quickCameraDialog = ref(false)
const quickScanning = ref(false)
const quickEnvelopeCode = ref('')
const rosterTabRef = ref(null)

const onQuickLabelFile = (ev) => {
  const file = ev?.target?.files?.[0]
  if (ev?.target) ev.target.value = ''
  if (file) runQuickEnvelopeLookup(file)
}

const runQuickEnvelopeLookup = async (file) => {
  if (!file) return
  quickScanning.value = true
  try {
    const fd = new FormData()
    fd.append('image', file)
    const resp = await api.post('/api/omr/exam-linking/lookup-envelope/', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    const data = resp.data || {}
    const f = data.filters || {}
    quickCameraDialog.value = false
    validationAttempted.value = false
    filterInstitutionType.value = f.institution_type || 'school'
    await nextTick()
    filterGovernorate.value = f.governorate || null
    await nextTick()
    if (filterInstitutionType.value === 'school') {
      filterDirectorate.value = f.directorate || null
      await nextTick()
      filterExamCenter.value = f.center_id || null
      filterStage.value = f.stage || null
      await nextTick()
      filterClassTrack.value = f.class_track || null
      await nextTick()
      filterSubject.value = f.subject || null
    } else if (f.organization) {
      filterOrganization.value = f.organization
    }
    hasAppliedFilter.value = true
    const examResp = await api.get('/api/omr/exam-linking/', {
      params: {
        institution_type: filterInstitutionType.value,
        governorate: f.governorate || undefined,
        directorate: f.directorate || undefined,
        center_id: f.center_id || undefined,
      },
    })
    exams.value = (examResp.data?.results || []).filter((e) => Number(e.id) === Number(data.exam_id))
    hiddenUnprintedCount.value = Number(examResp.data?.hidden_unprinted_count || 0)
    const matchedExam = exams.value[0]
    if (matchedExam) {
      quickEnvelopeCode.value = data.envelope_code || ''
      showAlert('success', { title: 'تم التعرف على المظروف', message: `${data.envelope_code} — ${data.exam_title}` })
      await openExamHub(matchedExam, 'envelopes', true)
    } else {
      showAlert('warning', { title: 'المظروف موجود', message: `تم قراءة ${data.envelope_code} لكن تعذر مطابقته مع قائمة الاختبارات المكتمل طبعها.` })
    }
  } catch (err) {
    quickCameraDialog.value = false
    showAlert('errorData', { message: err?.response?.data?.message || 'لم يتم التعرف على باركود أو QR واضح في الملف.' })
  } finally {
    quickScanning.value = false
  }
}

const openExamHub = async (exam, tab = 'envelopes', fromQuickLookup = false) => {
  if (!fromQuickLookup) quickEnvelopeCode.value = ''
  activeExam.value = exam
  hubActiveTab.value = tab
  visitedTabs.value = new Set([tab])
  detailsDialog.value = true
  loadingDetails.value = true
  activeVersionTab.value = 0
  try {
    const resp = await api.get(`/api/omr/exam-linking/${exam.id}/`)
    examDetails.value = { ...resp.data, ...(resp.data?.exam || {}) }
    if (resp.data?.exam) activeExam.value = { ...activeExam.value, ...resp.data.exam }
    await nextTick()
    if (tab === 'roster' && rosterTabRef.value?.fetchExamStudents) {
      rosterTabRef.value.fetchExamStudents({ page: 1, page_size: 10 })
    }
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحميل تفاصيل الاختبار' })
  } finally {
    loadingDetails.value = false
  }
}

const onEnvelopesUpdated = async () => {
  if (hasAppliedFilter.value) await fetchExams()
  const updated = exams.value.find((e) => e.id === activeExam.value?.id)
  if (updated) activeExam.value = { ...activeExam.value, ...updated }
}

watch(detailsDialog, (isOpen) => {
  if (!isOpen) quickEnvelopeCode.value = ''
})

const goToScanner = (exam) => {
  if (!exam?.id) return
  router.push({ path: '/omr-scanner', query: { exam_id: exam.id } })
}

onMounted(() => {
  if (route.query.search) searchQuery.value = String(route.query.search)
})
</script>

<style scoped>
.qb-omr-exams-linking-v4 { color: rgb(var(--v-theme-on-surface)); }
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}
.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.font-mono { font-family: monospace, monospace; }
.cursor-pointer { cursor: pointer; }
.exam-row-title-trigger:hover .exam-clickable-title {
  color: rgb(var(--v-theme-primary)) !important;
  text-decoration: underline;
}
.official-hub-header {
  background: rgba(var(--v-theme-primary), 0.045);
  border: 1px solid rgba(var(--v-theme-primary), 0.16);
  border-inline-start: 3px solid rgb(var(--v-theme-primary));
}
.exam-hub-body {
  background: rgba(var(--v-theme-on-surface), 0.02);
  border-color: rgba(var(--v-border-color), 0.14) !important;
}
.exam-hub-nav-container {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
.exam-hub-nav-item {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: 8px;
  border: 1px solid rgba(var(--v-border-color), 0.22);
  background: rgb(var(--v-theme-surface));
  color: rgba(var(--v-theme-on-surface), 0.78);
  font-size: 0.84rem;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
}
.exam-hub-nav-item:hover {
  border-color: rgba(var(--v-theme-primary), 0.42);
  color: rgb(var(--v-theme-on-surface));
}
.exam-hub-nav-item.is-active {
  background: rgba(var(--v-theme-primary), 0.06);
  color: rgb(var(--v-theme-primary));
  border-color: rgb(var(--v-theme-primary));
}
.hub-step-num {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  color: rgba(var(--v-theme-on-surface), 0.7);
  font-size: 0.74rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.exam-hub-nav-item.is-active .hub-step-num {
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
}
@media (max-width: 768px) {
  .exam-hub-nav-container { grid-template-columns: 1fr; }
}
</style>
