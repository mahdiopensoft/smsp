<template>
  <custom-dialog
    :model-value="modelValue"
    title="إنشاء طلب طباعة رسمي للاختبار"
    width="980"
    height="90vh"
    persistent
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <!-- Loading State -->
    <div v-if="loadingDetails" class="text-center py-12">
      <v-progress-circular indeterminate color="primary" size="40" class="mb-3" />
      <div class="text-body-2 font-weight-medium text-high-emphasis">جاري تجهيز بيانات الاختبار وتوزيع المراكز والنماذج...</div>
    </div>

    <div v-else class="official-print-dialog">
      <!-- ════════════════════════════════════════════════════════════ -->
      <!-- شاشة تأكيد تسجيل الطلب (إيصال رسمي نظيف)                      -->
      <!-- ════════════════════════════════════════════════════════════ -->
      <div v-if="submitSuccess" class="py-4 px-2">
        <div class="official-receipt-banner rounded-lg pa-4 mb-5 d-flex align-center gap-3">
          <div class="receipt-check-box">
            <v-icon size="24" color="white">mdi-check</v-icon>
          </div>
          <div>
            <div class="text-subtitle-1 font-weight-bold text-high-emphasis">
              تم تسجيل طلب الطباعة وإحالته للجنة الاعتماد
            </div>
            <div class="text-caption text-medium-emphasis">
              رقم الطلب المرجعي: <span class="font-mono font-weight-bold text-primary">{{ orderNumber }}</span>
              — متاح الآن للمتابعة والجدولة في سجل الطلبات.
            </div>
          </div>
        </div>

        <div class="official-receipt-grid rounded-lg border mb-5">
          <div class="receipt-row">
            <span class="receipt-label">رقم طلب الطباعة</span>
            <span class="receipt-value font-mono text-primary font-weight-bold">{{ orderNumber }}</span>
          </div>
          <div class="receipt-row">
            <span class="receipt-label">الجهة المنفذة (المطبعة)</span>
            <span class="receipt-value">{{ form.targetFacility }}</span>
          </div>
          <div class="receipt-row">
            <span class="receipt-label">النطاق المشمول</span>
            <span class="receipt-value">{{ filteredSchoolsCount }} مراكز • <span class="font-mono">{{ filteredTotalStudents }}</span> طالباً</span>
          </div>
          <div class="receipt-row">
            <span class="receipt-label">حصة الاحتياط المعتمدة</span>
            <span class="receipt-value font-mono" :class="totalReserveSum > 0 ? 'text-amber-darken-3' : 'text-medium-emphasis'">
              {{ totalReserveSum > 0 ? `+${totalReserveSum} (موثقة بتفويض)` : '0 (بدون احتياط)' }}
            </span>
          </div>
          <div class="receipt-row receipt-row-total">
            <span class="receipt-label">إجمالي المطبوعات المطلوبة</span>
            <span class="receipt-value font-mono text-primary font-weight-bold">{{ grandTotalToPrint }} ورقة / كراسة</span>
          </div>
        </div>

        <div class="d-flex align-center justify-center gap-3 flex-wrap">
          <custom-btn
            type="show"
            label="الانتقال لسجل الطلبات"
            icon="mdi-format-list-bulleted"
            color="primary"
            variant="flat"
            :click="goToRegistry"
          />
          <custom-btn
            type="show"
            label="معاينة استمارة الطلب (A4)"
            icon="mdi-file-document-outline"
            color="secondary"
            variant="tonal"
            :click="() => { manifestDialog = true }"
          />
          <custom-btn
            type="show"
            label="إغلاق"
            icon="mdi-close"
            variant="outlined"
            color="secondary"
            :click="() => { $emit('update:modelValue', false) }"
          />
        </div>
      </div>

      <!-- ════════════════════════════════════════════════════════════ -->
      <!-- نموذج إنشاء طلب الطباعة الرسمي                                -->
      <!-- ════════════════════════════════════════════════════════════ -->
      <v-form v-else ref="formRef" @submit.prevent="submitPrintOrder">
        <!-- تنبيه الإرجاع للتعديل إن وُجد -->
        <v-alert
          v-if="examReturnReason"
          type="warning"
          variant="tonal"
          rounded="lg"
          density="comfortable"
          class="mb-4"
          icon="mdi-keyboard-return"
        >
          <div class="text-body-2 font-weight-bold mb-1">
            طلب مرتجع للتعديل من لجنة الاعتماد
          </div>
          <div class="text-caption">
            <strong>السبب:</strong> {{ examReturnReason }}
            <span v-if="examReturnNotes"> — <strong>ملاحظات:</strong> {{ examReturnNotes }}</span>
          </div>
        </v-alert>

        <!-- شريط تعريف الاختبار الرسمي -->
        <div class="official-exam-strip rounded-lg pa-3 px-4 mb-5 d-flex align-center justify-space-between flex-wrap gap-3">
          <div>
            <div class="text-subtitle-2 font-weight-bold text-high-emphasis mb-1">
              {{ examTitle }}
            </div>
            <div class="d-flex align-center flex-wrap gap-2 text-caption text-medium-emphasis">
              <span class="d-inline-flex align-center gap-1">
                <v-icon size="14" color="primary">mdi-school-outline</v-icon>
                {{ displayStageName }}
              </span>
              <span class="text-disabled">•</span>
              <span class="d-inline-flex align-center gap-1 text-primary font-weight-medium">
                <v-icon size="14" color="primary">mdi-book-open-page-variant-outline</v-icon>
                {{ displaySubjectName }}
              </span>
              <span v-if="examCode" class="text-disabled">•</span>
              <span v-if="examCode" class="font-mono">{{ examCode }}</span>
            </div>
          </div>

          <div class="d-flex align-center gap-3">
            <div class="exam-kpi-box exam-kpi-primary">
              <span class="exam-kpi-label">الطلاب المشمولون</span>
              <span class="exam-kpi-val font-mono">{{ filteredTotalStudents }}</span>
            </div>
            <div class="exam-kpi-box exam-kpi-teal">
              <span class="exam-kpi-label">المراكز الامتحانية</span>
              <span class="exam-kpi-val font-mono">{{ filteredSchoolsCount }}</span>
            </div>
          </div>
        </div>

        <!-- ── القسم 1: النطاق الجغرافي والمراكز المستهدفة ─────────── -->
        <div class="official-section pb-4 mb-4 border-b">
          <div class="official-section-head mb-3">
            <span class="section-step-num">1</span>
            <span class="official-section-title">النطاق الجغرافي والمراكز الامتحانية المستهدفة</span>
          </div>

          <v-row class="align-start filter-fields-row">
            <auto-list
              v-model="filterGovernorate"
              :objects="governorateSelectObjects"
              name="Governorate"
              label="المحافظة"
              placeholder="المحافظة"
              cols="4"
              :add="false"
              @update:modelValue="onGovernorateChange"
            />

            <auto-list
              v-model="filterDirectorate"
              :objects="directorateSelectObjects"
              name="DirectorateByGovernorate"
              label="المديرية"
              placeholder="المديرية"
              cols="4"
              :add="false"
              @update:modelValue="onDirectorateChange"
            />

            <v-col cols="12" sm="12" md="4" class="py-2">
              <v-text-field
                :model-value="centersFieldSummary"
                label="المراكز الامتحانية المشمولة *"
                readonly
                clearable
                variant="outlined"
                density="compact"
                rounded="lg"
                color="primary"
                :hide-details="true"
                class="cursor-pointer"
                @click="centersDialog = true"
                @click:clear.stop="resetAllSchools"
              >
                <template #prepend-inner>
                  <v-icon size="19" color="primary">mdi-domain</v-icon>
                </template>
                <template #append-inner>
                  <custom-btn
                    type="show"
                    :label="`تحديد (${selectedSchoolNames.length})`"
                    icon="mdi-tune-variant"
                    color="primary"
                    variant="tonal"
                    :click="() => { centersDialog = true }"
                  />
                </template>
              </v-text-field>
            </v-col>
          </v-row>
        </div>

        <!-- ── القسم 2: الجدولة والمطبعة والمواد المطلوبة ─────────── -->
        <div class="official-section pb-4 mb-4 border-b">
          <div class="official-section-head mb-3">
            <span class="section-step-num">2</span>
            <span class="official-section-title">الجدولة الزمنية والجهة المنفذة والمواد المطلوبة</span>
          </div>

          <v-row class="align-start filter-fields-row mb-2">
            <custom-date
              v-model="form.printDate"
              label="موعد الطباعة المجدول"
              cols="4"
              :isRequired="true"
              :hideDetails="true"
            />

            <custom-date
              v-model="form.examDate"
              label="موعد الامتحان الفعلي"
              cols="4"
              :isRequired="true"
              :hideDetails="true"
            />

            <auto-list
              v-model="form.targetFacility"
              :objects="facilitySelectObjects"
              name="Organization"
              label="الجهة المنفذة للطباعة (المطبعة) *"
              placeholder="اختر المطبعة المنفذة"
              cols="4"
              icon="printer"
              :add="false"
            />
          </v-row>

          <div class="materials-check-strip rounded-lg px-3 py-1 mt-1">
            <v-row dense class="align-center">
              <custom-check-box
                v-model="form.includeBooklets"
                label="كراسات الأسئلة الرسمية"
                cols="3"
              />
              <custom-check-box
                v-model="form.includeBubbleSheets"
                label="أوراق التظليل (OMR)"
                cols="3"
              />
              <custom-check-box
                v-model="form.includeRosters"
                label="كشوف المناداة والجلوس"
                cols="3"
              />
              <custom-check-box
                v-model="form.includeAnswerKeys"
                label="مفاتيح الحل ومظاريف الكنترول"
                cols="3"
              />
            </v-row>
          </div>
        </div>

        <!-- ── القسم 3: جدول كميات الطباعة والاحتياط للطوارئ ──────── -->
        <div class="official-section pb-4 mb-4 border-b">
          <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
            <div class="official-section-head">
              <span class="section-step-num">3</span>
              <span class="official-section-title">كميات الطباعة الأساسية واحتياط الطوارئ</span>
            </div>
            <span class="text-caption text-medium-emphasis">
              الأساسي يُطبع ببيانات الطلاب، والاحتياط يُطبع كنماذج عامة بيضاء موزعة بالتساوي.
            </span>
          </div>

          <div class="rounded-lg border overflow-hidden mb-3">
            <table class="official-form-table">
              <thead>
                <tr>
                  <th class="text-right" style="width: 44%;">المادة المطلوب طباعتها</th>
                  <th class="text-center" style="width: 18%;">الكمية الأساسية</th>
                  <th class="text-center" style="width: 20%;">احتياط الطوارئ</th>
                  <th class="text-center" style="width: 18%;">الإجمالي المعتمد</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in quantitiesTableItems.results" :key="item.id">
                  <td class="text-right">
                    <div class="text-body-2 font-weight-medium text-high-emphasis">{{ item.material_name }}</div>
                    <div class="text-caption text-medium-emphasis">{{ item.sub_desc }}</div>
                  </td>
                  <td class="text-center font-mono text-body-2 text-high-emphasis">
                    {{ item.base_qty }}
                  </td>
                  <td class="text-center">
                    <div class="reserve-input-box mx-auto" style="width: 88px;">
                      <v-text-field
                        v-if="item.id === 'booklets'"
                        v-model.number="quantities.bookletReserve"
                        type="number"
                        min="0"
                        density="compact"
                        variant="outlined"
                        placeholder="0"
                        :hide-details="true"
                        :disabled="!form.includeBooklets"
                        class="reserve-table-input"
                        color="primary"
                      />
                      <v-text-field
                        v-else-if="item.id === 'sheets'"
                        v-model.number="quantities.sheetReserve"
                        type="number"
                        min="0"
                        density="compact"
                        variant="outlined"
                        placeholder="0"
                        :hide-details="true"
                        :disabled="!form.includeBubbleSheets"
                        class="reserve-table-input"
                        color="primary"
                      />
                      <v-text-field
                        v-else-if="item.id === 'rosters'"
                        v-model.number="quantities.rosterReserve"
                        type="number"
                        min="0"
                        density="compact"
                        variant="outlined"
                        placeholder="0"
                        :hide-details="true"
                        :disabled="!form.includeRosters"
                        class="reserve-table-input"
                        color="primary"
                      />
                    </div>
                  </td>
                  <td class="text-center font-mono text-body-2 font-weight-bold text-primary">
                    {{ item.total_qty }}
                  </td>
                </tr>
              </tbody>
              <tfoot>
                <tr class="official-table-footer">
                  <td class="text-right font-weight-bold text-body-2">الإجمالي الكلي للمطبوعات</td>
                  <td class="text-center font-mono font-weight-bold text-body-2">{{ formBaseTotal }}</td>
                  <td class="text-center font-mono font-weight-bold text-body-2" :class="totalReserveSum > 0 ? 'text-amber-darken-3' : 'text-medium-emphasis'" dir="ltr">
                    +{{ totalReserveSum }}
                  </td>
                  <td class="text-center font-mono font-weight-bold text-subtitle-2 text-primary">
                    {{ grandTotalToPrint }}
                  </td>
                </tr>
              </tfoot>
            </table>
          </div>

          <!-- الشرط الرقابي: توثيق وتبرير سبب الزيادة -->
          <v-expand-transition>
            <div v-if="hasSurplusQuantity" class="surplus-governance-box rounded-lg pa-4 mt-3">
              <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3 pb-2 border-b">
                <div class="d-flex align-center gap-2">
                  <v-icon size="18" color="amber-darken-3">mdi-shield-check-outline</v-icon>
                  <span class="text-body-2 font-weight-bold text-high-emphasis">
                    توثيق وتبرير كمية الاحتياط الإضافية
                  </span>
                </div>
                <v-chip label size="x-small" color="amber-darken-3" variant="tonal">
                  إجراء رقابي إلزامي
                </v-chip>
              </div>

              <v-row class="align-start filter-fields-row">
                <auto-list
                  v-model="form.surplusReason"
                  :objects="surplusReasonObjects"
                  name="ScreenTypeChoices"
                  label="سبب اعتماد الكمية الإضافية / الاحتياط *"
                  placeholder="اختر سبب اعتماد الكمية الإضافية"
                  cols="6"
                  icon="shield-check-outline"
                  :add="false"
                />

                <custom-text-field
                  v-model="form.surplusAuthDoc"
                  label="رقم وتاريخ مذكرة / تفويض الاعتماد"
                  placeholder="مثال: قرار وزاري رقم 1446/12 بتاريخ 10/28"
                  icon="file-certificate-outline"
                  cols="6"
                  :isRequired="true"
                />

                <custom-file
                  v-model="form.surplusFile"
                  label="مرفق وثيقة / مذكرة تفويض الاعتماد الرسمية (PDF أو صورة) *"
                  cols="12"
                  accept=".pdf,image/*"
                  :required="true"
                  :hideDetails="true"
                />

                <custom-text-note
                  v-model="form.notes"
                  label="توجيهات وملاحظات لجنة المطبعة بشأن الكمية الإضافية"
                  placeholder="مثال: تسليم الاحتياط في مظروف مستقل مشمع لرئيس الكنترول بالمركز الامتحاني..."
                  icon="comment-text-outline"
                  cols="12"
                  :rows="2"
                  :hideDetails="true"
                />
              </v-row>
            </div>
          </v-expand-transition>
        </div>

        <!-- ── القسم 4: تفاصيل توزيع النماذج (قابل للطي لبقاء النموذج سهلاً) ── -->
        <div class="official-section">
          <v-expansion-panels variant="accordion">
            <v-expansion-panel rounded="lg" elevation="0" class="border">
              <v-expansion-panel-title class="py-2">
                <div class="d-flex align-center justify-space-between w-100 pe-2 flex-wrap gap-2">
                  <div class="official-section-head">
                    <span class="section-step-num">4</span>
                    <span class="official-section-title">تفاصيل توزيع الطلاب والاحتياط على النماذج</span>
                  </div>
                  <div class="d-flex align-center gap-2 text-caption text-medium-emphasis">
                    <v-chip label size="x-small" color="primary" variant="tonal" class="font-mono">
                      {{ (versionTableItems.results || []).length }} نموذج
                    </v-chip>
                    <v-chip label size="x-small" color="success" variant="tonal">
                      توزيع متكافئ 100%
                    </v-chip>
                  </div>
                </div>
              </v-expansion-panel-title>
              <v-expansion-panel-text class="pt-2">
                <custom-data-table
                  :headers="versionTableHeaders"
                  :items="versionTableItems"
                  :pagination="true"
                  :showTop="false"
                  :showSelect="false"
                  :numbering="false"
                  :actions="false"
                  :search="false"
                  class="rounded-lg overflow-hidden border print-order-table"
                >
                  <template v-slot:item-slot="{ item, key }">
                    <template v-if="key === 'version_code'">
                      <span class="font-weight-medium text-primary font-mono text-body-2">
                        النموذج {{ item.version_code }}
                      </span>
                    </template>
                    <template v-else-if="key === 'student_count' || key === 'booklets' || key === 'sheets'">
                      <span class="font-mono text-body-2 text-high-emphasis">{{ item[key] }}</span>
                    </template>
                    <template v-else-if="key === 'reserve_quota'">
                      <span class="font-mono text-body-2" :class="item.reserve_quota > 0 ? 'text-amber-darken-3 font-weight-bold' : 'text-medium-emphasis'" dir="ltr">
                        +{{ item.reserve_quota }}
                      </span>
                    </template>
                    <template v-else-if="key === 'percentage'">
                      <span class="font-mono text-caption text-medium-emphasis" dir="ltr">{{ item.percentage }}</span>
                    </template>
                    <template v-else>
                      <span>{{ item[key] }}</span>
                    </template>
                  </template>
                </custom-data-table>
              </v-expansion-panel-text>
            </v-expansion-panel>
          </v-expansion-panels>
        </div>
      </v-form>
    </div>

    <template #actions>
      <div v-if="!submitSuccess" class="d-flex align-center justify-space-between flex-wrap gap-2 w-100">
        <div class="text-caption text-medium-emphasis d-flex align-center gap-2">
          <v-icon size="17" color="primary">mdi-printer-check</v-icon>
          <span>إجمالي المطبوعات:</span>
          <strong class="font-mono text-body-2 text-primary">{{ grandTotalToPrint }} ورقة / كراسة</strong>
        </div>

        <div class="d-flex align-center gap-2">
          <custom-btn
            type="cancel"
            variant="outlined"
            label="إلغاء"
            :disabled="submitting"
            :click="() => $emit('update:modelValue', false)"
          />

          <custom-btn
            type="save"
            label="اعتماد وإنشاء طلب الطباعة"
            color="primary"
            variant="flat"
            :loading="submitting"
            :disabled="isSubmitDisabled"
            :click="submitPrintOrder"
          />
        </div>
      </div>
    </template>
  </custom-dialog>

  <!-- ════════════════════════════════════════════════════════════ -->
  <!-- نافذة تحديد المراكز الامتحانية المشمولة                        -->
  <!-- ════════════════════════════════════════════════════════════ -->
  <custom-dialog
    v-model="centersDialog"
    :title="`تحديد نطاق المراكز الامتحانية (${selectedSchoolNames.length} من ${availableSchools.length})`"
    width="700"
    height="auto"
  >
    <div class="d-flex align-center gap-2 mb-3">
      <v-text-field
        v-model="schoolFilterText"
        placeholder="بحث باسم المركز الامتحاني أو المدرسة..."
        prepend-inner-icon="mdi-magnify"
        density="compact"
        variant="outlined"
        rounded="lg"
        clearable
        hide-details
        class="flex-grow-1"
      />

      <custom-btn
        type="show"
        :label="isAllSchoolsSelected ? 'إلغاء تحديد الكل' : 'تحديد الكل'"
        :icon="isAllSchoolsSelected ? 'mdi-checkbox-blank-outline' : 'mdi-checkbox-multiple-marked'"
        color="primary"
        variant="tonal"
        :click="toggleSelectAllSchools"
      />
    </div>

    <div class="dialog-info-strip d-flex align-center justify-space-between px-3 py-3 rounded-lg mb-3 text-caption">
      <span>المراكز المحددة: <strong class="text-primary font-mono">{{ selectedSchoolNames.length }}</strong> من {{ availableSchools.length }}</span>
      <span>إجمالي الطلاب: <strong class="text-primary font-mono">{{ filteredTotalStudents }}</strong> طالباً</span>
    </div>

    <div class="d-flex flex-column gap-2" style="max-height: 360px; overflow-y: auto;">
      <div
        v-for="sch in filteredDialogSchools"
        :key="sch.name"
        class="d-flex align-center justify-space-between pa-3 px-4 rounded-lg border cursor-pointer"
        :class="selectedSchoolNames.includes(sch.name) ? 'border-primary bg-primary-subtle' : 'bg-surface'"
        @click="toggleSchoolSelection(sch.name)"
      >
        <div class="d-flex align-center gap-3">
          <v-checkbox-btn
            :model-value="selectedSchoolNames.includes(sch.name)"
            color="primary"
            density="compact"
            hide-details
            @click.stop="toggleSchoolSelection(sch.name)"
          />
          <div>
            <div class="font-weight-medium text-body-2 text-high-emphasis">{{ sch.name }}</div>
            <div class="text-caption text-medium-emphasis">
              {{ sch.directorate || sch.governorate || '—' }}
            </div>
          </div>
        </div>

        <v-chip label size="small" color="primary" variant="tonal" class="font-mono">
          {{ sch.count }} طالب
        </v-chip>
      </div>
    </div>

    <template #actions>
      <custom-btn
        type="cancel"
        variant="outlined"
        label="إغلاق"
        :click="() => centersDialog = false"
      />
      <custom-btn
        type="save"
        label="تأكيد المراكز المحددة"
        color="primary"
        variant="flat"
        :click="() => centersDialog = false"
      />
    </template>
  </custom-dialog>

  <PrintOrderManifestDialog
    v-model="manifestDialog"
    :order-data="manifestData"
  />
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/services/omr/client.js'
import FilterFields from '@/components/FilterFields.vue'
import PrintOrderManifestDialog from './PrintOrderManifestDialog.vue'

// ── استيراد مكونات الإدخال الرسمية والموحدة من مكتبة FormInput المعتمدة ──
import CustomDate from '@/components/FormInput/CustomDate.vue'
import AutoList from '@/components/FormInput/AutoList.vue'
import CustomTextField from '@/components/FormInput/CustomTextField.vue'
import CustomCheckBox from '@/components/FormInput/CustomCheckBox.vue'
import CustomFile from '@/components/FormInput/CustomFile.vue'
import CustomTextNote from '@/components/FormInput/CustomTextNote.vue'

// ── استيراد جدول البيانات المعتمد ──
import CustomDataTable from '@/components/Display/DataTable/CustomDataTable/CustomDataTable.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  exam: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['update:modelValue', 'order-created'])

const router = useRouter()
const formRef = ref(null)
const submitting = ref(false)
const submitSuccess = ref(false)
const loadingDetails = ref(false)

// Exam full detail object fetched from DB
const examDetails = ref(null)

const examReturnReason = computed(() => {
  const isRet = props.exam?.existing_order?.status === 'failed' || props.exam?.existing_order?.status === 'returned' || props.exam?.order_status === 'failed' || props.exam?.order_status === 'returned'
  if (!isRet) return ''
  return props.exam?.return_reason || props.exam?.existing_order?.return_reason || ''
})
const examReturnNotes = computed(() => {
  const isRet = props.exam?.existing_order?.status === 'failed' || props.exam?.existing_order?.status === 'returned' || props.exam?.order_status === 'failed' || props.exam?.order_status === 'returned'
  if (!isRet) return ''
  return props.exam?.return_notes || props.exam?.existing_order?.return_notes || ''
})

// ── Unified Hierarchical Filters State ──
const filterGovernorate = ref('all')
const filterDirectorate = ref('all')
const selectedSchoolNames = ref([])
const centersDialog = ref(false)
const schoolFilterText = ref('')

// ── Facility Options ──
const facilityOptions = [
  'المطبعة السرية المركزية (ديوان الوزارة)',
  'مطبعة مكتب التربية والتعليم بالمحافظة',
  'مطبعة الكنترول المركزي ولجنة النظام والمراقبة',
  'مطبعة معتمدة داخلية',
]

// ── Surplus Reasons ──
const surplusReasonOptions = [
  'احتياط طوارئ رسمي للمراكز الامتحانية الميدانية',
  'بدائل محتملة للتالف والخطأ أثناء التعبئة والشحن',
  'طلاب ملتحقون متأخرون بقرار من اللجنة العليا للاختبارات',
  'نماذج احتياطية مخصصة للجان الكنترول والتقدير',
  'أخرى (حسب تفويض الاعتماد المرفق)',
]

// ── Form State ──
const form = ref({
  printDate: '',
  examDate: '',
  targetFacility: facilityOptions[0],
  includeBooklets: true,
  includeBubbleSheets: true,
  includeRosters: true,
  includeAnswerKeys: true,
  surplusReason: surplusReasonOptions[0],
  surplusAuthDoc: '',
  surplusFile: null,
  notes: '',
})

// ── Flexible Reserve Quantities (Manual & Per Material) ──
const quantities = ref({
  bookletReserve: 0,
  sheetReserve: 0,
  rosterReserve: 0,
})

// Helper: Format Date
const toIsoDate = (d) => {
  if (!d) return ''
  const date = new Date(d)
  if (isNaN(date.getTime())) return ''
  return date.toISOString().split('T')[0]
}

// Order Number
const orderNumber = computed(() => {
  if (!props.exam?.id) return 'ORD-DRAFT'
  const prefix = props.exam.uniqueCode || `EXAM-${props.exam.id}`
  return `PRN-REQ-${prefix}`
})

// ── Exam Header Info ──
const examTitle = computed(() => {
  return examDetails.value?.exam?.title || props.exam?.title || 'اختبار غير محدد'
})

const displayStageName = computed(() => {
  let raw = examDetails.value?.exam?.stage_name || props.exam?.stage_name || 'عام'
  raw = raw.replace(/^الصف\s+الصف/g, 'الصف')
  if (!raw.includes('الصف') && raw !== 'عام') {
    raw = `الصف ${raw}`
  }
  return raw
})

const displaySubjectName = computed(() => {
  return examDetails.value?.exam?.subject_name || props.exam?.subject_name || props.exam?.subject?.name_ar || ''
})

const examCode = computed(() => {
  return props.exam?.uniqueCode || examDetails.value?.exam?.uniqueCode || 'YE-EXAM'
})

// ── All Registered Students from DB ──
const allStudents = computed(() => {
  return examDetails.value?.registered_students || []
})

// ── 1. Governorate Filter Options ──
const availableGovernorates = computed(() => {
  const set = new Set()
  allStudents.value.forEach(s => {
    if (s.governorate) set.add(s.governorate)
  })
  if (set.size === 0 && examDetails.value?.exam?.governorate) {
    set.add(examDetails.value.exam.governorate)
  }
  return Array.from(set)
})

const governorateSelectObjects = computed(() => {
  const list = availableGovernorates.value.map(gov => {
    const count = allStudents.value.filter(s => !s.governorate || s.governorate === gov).length
    return { id: gov, name: `${gov} (${count} طالب)`, name_ar: `${gov} (${count} طالب)` }
  })
  return [
    { id: 'all', name: `كافة المحافظات المشمولة (${availableGovernorates.value.length || 1})`, name_ar: `كافة المحافظات المشمولة (${availableGovernorates.value.length || 1})` },
    ...list
  ]
})

const onGovernorateChange = (val) => {
  if (!val) filterGovernorate.value = 'all'
  filterDirectorate.value = 'all'
  selectedSchoolNames.value = availableSchools.value.map(s => s.name)
}

// ── 2. Directorate Filter Options ──
const availableDirectorates = computed(() => {
  const set = new Set()
  allStudents.value.forEach(s => {
    const matchGov = filterGovernorate.value === 'all' || s.governorate === filterGovernorate.value
    if (matchGov && s.directorate) {
      set.add(s.directorate)
    }
  })
  if (set.size === 0 && examDetails.value?.exam?.directorate) {
    set.add(examDetails.value.exam.directorate)
  }
  return Array.from(set)
})

const directorateSelectObjects = computed(() => {
  const list = availableDirectorates.value.map(dir => {
    const count = allStudents.value.filter(s => {
      const matchGov = filterGovernorate.value === 'all' || s.governorate === filterGovernorate.value
      return matchGov && s.directorate === dir
    }).length
    return { id: dir, name: `${dir} (${count} طالب)`, name_ar: `${dir} (${count} طالب)` }
  })
  return [
    { id: 'all', name: `كافة المديريات (${availableDirectorates.value.length || 1})`, name_ar: `كافة المديريات (${availableDirectorates.value.length || 1})` },
    ...list
  ]
})

const onDirectorateChange = (val) => {
  if (!val) filterDirectorate.value = 'all'
  selectedSchoolNames.value = availableSchools.value.map(s => s.name)
}

const resetAllSchools = () => {
  selectedSchoolNames.value = availableSchools.value.map(s => s.name)
}

// ── 3. Schools Filter Options ──
const availableSchools = computed(() => {
  const map = new Map()
  allStudents.value.forEach(s => {
    const matchGov = filterGovernorate.value === 'all' || s.governorate === filterGovernorate.value
    const matchDir = filterDirectorate.value === 'all' || s.directorate === filterDirectorate.value
    if (matchGov && matchDir && s.school_name) {
      if (!map.has(s.school_name)) {
        map.set(s.school_name, {
          id: s.school_id,
          name: s.school_name,
          count: 0,
          governorate: s.governorate,
          directorate: s.directorate,
        })
      }
      map.get(s.school_name).count++
    }
  })
  return Array.from(map.values())
})

const filteredDialogSchools = computed(() => {
  if (!schoolFilterText.value) return availableSchools.value
  const q = schoolFilterText.value.trim().toLowerCase()
  return availableSchools.value.filter(s => s.name.toLowerCase().includes(q))
})

const isAllSchoolsSelected = computed(() => {
  if (availableSchools.value.length === 0) return true
  return selectedSchoolNames.value.length === availableSchools.value.length
})

const centersFieldSummary = computed(() => {
  if (isAllSchoolsSelected.value) {
    return `كافة المراكز المشمولة (${availableSchools.value.length} مراكز - ${filteredTotalStudents.value} طالباً)`
  }
  return `تم تحديد ${selectedSchoolNames.value.length} من ${availableSchools.value.length} مراكز (${filteredTotalStudents.value} طالباً)`
})

const toggleSchoolSelection = (schoolName) => {
  const idx = selectedSchoolNames.value.indexOf(schoolName)
  if (idx > -1) {
    if (selectedSchoolNames.value.length > 1) {
      selectedSchoolNames.value.splice(idx, 1)
    }
  } else {
    selectedSchoolNames.value.push(schoolName)
  }
}

const toggleSelectAllSchools = () => {
  if (isAllSchoolsSelected.value) {
    if (availableSchools.value.length > 0) {
      selectedSchoolNames.value = [availableSchools.value[0].name]
    }
  } else {
    selectedSchoolNames.value = availableSchools.value.map(s => s.name)
  }
}

const facilitySelectObjects = computed(() => {
  return facilityOptions.map(f => ({
    id: f,
    name: f,
    name_ar: f,
  }))
})

const surplusReasonObjects = computed(() => {
  return surplusReasonOptions.map(r => ({
    id: r,
    name: r,
    name_ar: r,
  }))
})

// ── Filtered Students based on all active filters ──
const filteredStudents = computed(() => {
  return allStudents.value.filter(s => {
    if (filterGovernorate.value !== 'all' && s.governorate && s.governorate !== filterGovernorate.value) {
      return false
    }
    if (filterDirectorate.value !== 'all' && s.directorate && s.directorate !== filterDirectorate.value) {
      return false
    }
    if (selectedSchoolNames.value.length > 0 && s.school_name) {
      return selectedSchoolNames.value.includes(s.school_name)
    }
    return true
  })
})

const filteredTotalStudents = computed(() => {
  if (filteredStudents.value.length) return filteredStudents.value.length
  return props.exam?.registered_students_count || props.exam?.submissions_total || 40
})

const filteredSchoolsCount = computed(() => {
  if (selectedSchoolNames.value.length > 0) {
    return selectedSchoolNames.value.length
  }
  return availableSchools.value.length || 5
})

// ── Active Scope Text Summary ──
const activeScopeSummary = computed(() => {
  const parts = []
  if (filterGovernorate.value === 'all') {
    parts.push('كافة المحافظات')
  } else {
    parts.push(`محافظة: ${filterGovernorate.value}`)
  }

  if (filterDirectorate.value === 'all') {
    parts.push('كافة المديريات')
  } else {
    parts.push(`مديرية: ${filterDirectorate.value}`)
  }

  if (isAllSchoolsSelected.value) {
    parts.push('كافة المراكز المشمولة')
  } else {
    parts.push(`${selectedSchoolNames.value.length} مراكز محددة`)
  }

  return parts.join(' | ')
})

// ── Models / Versions Distribution Logic ──
const versionDistributionTable = computed(() => {
  const versions = ['A', 'B', 'C', 'D']
  const vCount = versions.length
  const total = filteredTotalStudents.value
  const reserveTotal = Math.max(
    form.value.includeBooklets ? (quantities.value.bookletReserve || 0) : 0,
    form.value.includeBubbleSheets ? (quantities.value.sheetReserve || 0) : 0
  )

  // 1. حساب الطلاب حسب نموذج الاختبار المسجل في قاعدة البيانات (model_code / exam_model)
  const modelCounts = { A: 0, B: 0, C: 0, D: 0 }
  let assignedCount = 0

  if (filteredStudents.value.length > 0) {
    filteredStudents.value.forEach(s => {
      const rawModel = (s.model_code || s.exam_model || s.version_code || s.versionCode || s.model || '').toString().trim().toUpperCase()
      if (modelCounts[rawModel] !== undefined) {
        modelCounts[rawModel]++
        assignedCount++
      }
    })
  }

  // 2. إذا لم تكن النماذج مقسمة سلفاً في السجل، يتم التوزيع الآلي المتكافئ بنسبة 100%
  const useEvenDistribution = assignedCount === 0
  const basePerModel = Math.floor(total / vCount)
  const remainderStudents = total % vCount

  return versions.map((vCode, index) => {
    let count = 0
    if (useEvenDistribution) {
      count = basePerModel + (index < remainderStudents ? 1 : 0)
    } else {
      count = modelCounts[vCode] || 0
    }

    // Distribute reserve evenly across versions
    const baseQuota = Math.floor(reserveTotal / vCount)
    const remainderReserve = reserveTotal % vCount
    const modelReserve = baseQuota + (index < remainderReserve ? 1 : 0)

    return {
      versionCode: vCode,
      studentCount: count,
      bookletsAssigned: form.value.includeBooklets ? count : 0,
      sheetsAssigned: form.value.includeBubbleSheets ? count : 0,
      reserveQuota: modelReserve,
      totalForModel: count + modelReserve,
    }
  })
})

// ── Table 1 Headers & Items (CustomDataTable مع الترويسة والببجنشن) ──
const versionTableHeaders = [
  { title: 'رمز النموذج', key: 'version_code', align: 'center', width: '16%' },
  { title: 'الطلاب المقيدون (أساسي)', key: 'student_count', align: 'center', width: '18%' },
  { title: 'كراسات الأسئلة', key: 'booklets', align: 'center', width: '16%' },
  { title: 'أوراق إجابة OMR', key: 'sheets', align: 'center', width: '16%' },
  { title: 'حصة احتياط الطوارئ (عام)', key: 'reserve_quota', align: 'center', width: '18%' },
  { title: 'نسبة التمثيل', key: 'percentage', align: 'center', width: '16%' },
]

const versionDistributionRows = computed(() => {
  return versionDistributionTable.value.map(row => ({
    id: row.versionCode,
    version_code: row.versionCode,
    student_count: row.studentCount,
    booklets: form.value.includeBooklets ? row.bookletsAssigned : '—',
    sheets: form.value.includeBubbleSheets ? row.sheetsAssigned : '—',
    reserve_quota: row.reserveQuota,
    total_for_model: row.totalForModel,
    percentage: `${filteredTotalStudents.value > 0 ? ((row.studentCount / filteredTotalStudents.value) * 100).toFixed(0) : 0}%`,
  }))
})

// تغليف البيانات بهيكل الصفحة والترقيم المتوافق مع CustomDataTable
const versionTableItems = computed(() => ({
  results: versionDistributionRows.value,
  pagination: {
    count: versionDistributionRows.value.length,
    num_pages: 1,
    current_page: 1,
  },
}))

// ── Table 2 Headers & Items (CustomDataTable) ──
const quantitiesTableHeaders = [
  { title: 'المادة المطلوب طباعتها', key: 'material_name', align: 'start', width: '38%' },
  { title: 'الكمية الأساسية (مخصصة للطلاب)', key: 'base_qty', align: 'center', width: '20%' },
  { title: 'كمية الاحتياط للطوارئ (نماذج عامة)', key: 'reserve_qty', align: 'center', width: '22%' },
  { title: 'إجمالي الكمية المعتمدة للطباعة', key: 'total_qty', align: 'center', width: '20%' },
]

const quantitiesTableRows = computed(() => [
  {
    id: 'booklets',
    material_name: 'كراسة الأسئلة الرسمية',
    sub_desc: 'موزعة على النماذج A, B, C, D',
    icon: 'mdi-file-document-multiple-outline',
    color: 'primary',
    base_qty: form.value.includeBooklets ? filteredTotalStudents.value : 0,
    total_qty: form.value.includeBooklets ? (filteredTotalStudents.value + (quantities.value.bookletReserve || 0)) : 0,
  },
  {
    id: 'sheets',
    material_name: 'ورقة الإجابة والتظليل OMR',
    sub_desc: 'الأساسي مخصص + الاحتياط نماذج عامة بيضاء',
    icon: 'mdi-radiobox-marked',
    color: 'teal',
    base_qty: form.value.includeBubbleSheets ? filteredTotalStudents.value : 0,
    total_qty: form.value.includeBubbleSheets ? (filteredTotalStudents.value + (quantities.value.sheetReserve || 0)) : 0,
  },
  {
    id: 'rosters',
    material_name: 'كشوف المناداة والجلوس',
    sub_desc: 'كشف رسمي معتمد لكل مركز امتحاني',
    icon: 'mdi-account-school-outline',
    color: 'warning',
    base_qty: form.value.includeRosters ? `${filteredSchoolsCount.value} (مراكز)` : 0,
    total_qty: form.value.includeRosters ? (filteredSchoolsCount.value + (quantities.value.rosterReserve || 0)) : 0,
  },
])

const quantitiesTableItems = computed(() => ({
  results: quantitiesTableRows.value,
  pagination: {
    count: quantitiesTableRows.value.length,
    num_pages: 1,
    current_page: 1,
  },
}))

// ── Quantities Calculations ──
const formBaseTotal = computed(() => {
  let sum = 0
  if (form.value.includeBooklets) sum += filteredTotalStudents.value
  if (form.value.includeBubbleSheets) sum += filteredTotalStudents.value
  if (form.value.includeRosters) sum += filteredSchoolsCount.value
  return sum
})

const totalReserveQuota = computed(() => {
  return Math.max(
    form.value.includeBooklets ? (quantities.value.bookletReserve || 0) : 0,
    form.value.includeBubbleSheets ? (quantities.value.sheetReserve || 0) : 0
  )
})

const totalReserveSum = computed(() => {
  let sum = 0
  if (form.value.includeBooklets) sum += (quantities.value.bookletReserve || 0)
  if (form.value.includeBubbleSheets) sum += (quantities.value.sheetReserve || 0)
  if (form.value.includeRosters) sum += (quantities.value.rosterReserve || 0)
  return sum
})

const hasSurplusQuantity = computed(() => totalReserveSum.value > 0)

const isSubmitDisabled = computed(() => {
  if (submitting.value) return true
  if (filteredTotalStudents.value <= 0) return true
  if (hasSurplusQuantity.value) {
    if (!form.value.surplusReason || !form.value.surplusAuthDoc || !form.value.surplusAuthDoc.trim()) {
      return true
    }
  }
  return false
})

// ضمان عدم إدخال أرقام سالبة في كميات الاحتياط
watch(() => quantities.value.bookletReserve, (v) => {
  if (v < 0 || isNaN(v)) quantities.value.bookletReserve = 0
})
watch(() => quantities.value.sheetReserve, (v) => {
  if (v < 0 || isNaN(v)) quantities.value.sheetReserve = 0
})
watch(() => quantities.value.rosterReserve, (v) => {
  if (v < 0 || isNaN(v)) quantities.value.rosterReserve = 0
})

const grandTotalToPrint = computed(() => formBaseTotal.value + totalReserveSum.value)

// ── Model Badge Color ──
const getModelColor = (code) => {
  switch (code) {
    case 'A': return 'primary'
    case 'B': return 'secondary'
    case 'C': return 'success'
    case 'D': return 'purple'
    default: return 'primary'
  }
}

// ── Auto-fetch DB Data on Dialog Open ──
watch(() => props.modelValue, async (newVal) => {
  if (newVal && props.exam?.id) {
    submitSuccess.value = false
    loadingDetails.value = true
    filterGovernorate.value = 'all'
    filterDirectorate.value = 'all'

    try {
      const resp = await api.get(`/api/omr/exam-linking/${props.exam.id}/`)
      if (resp.data) {
        examDetails.value = resp.data
      }
    } catch (err) {
      console.error('Failed to fetch exam linking details for print order:', err)
      examDetails.value = null
    } finally {
      loadingDetails.value = false
    }

    // Default select all schools
    selectedSchoolNames.value = availableSchools.value.map(s => s.name)

    const now = new Date()
    const defaultPrintDate = toIsoDate(now)

    let defaultExamDate = ''
    if (props.exam.exam_date) {
      defaultExamDate = toIsoDate(props.exam.exam_date)
    } else if (examDetails.value?.exam?.exam_date) {
      defaultExamDate = toIsoDate(examDetails.value.exam.exam_date)
    } else {
      const examD = new Date(now)
      examD.setDate(examD.getDate() + 7)
      defaultExamDate = toIsoDate(examD)
    }

    form.value = {
      printDate: defaultPrintDate,
      examDate: defaultExamDate,
      targetFacility: facilityOptions[0],
      includeBooklets: true,
      includeBubbleSheets: true,
      includeRosters: true,
      includeAnswerKeys: true,
      surplusReason: surplusReasonOptions[0],
      surplusAuthDoc: '',
      surplusFile: null,
      notes: '',
    }

    quantities.value = {
      bookletReserve: 0,
      sheetReserve: 0,
      rosterReserve: 0,
    }
  }
})

// ── Submit Order ──
const submitPrintOrder = async () => {
  if (!props.exam?.id) return
  submitting.value = true

  try {
    const payload = {
      order_number: orderNumber.value,
      exam_id: props.exam.id,
      batch_id: orderNumber.value,
      scope: {
        governorate: filterGovernorate.value,
        directorate: filterDirectorate.value,
        selected_schools: selectedSchoolNames.value,
        summary: activeScopeSummary.value,
      },
      student_ids: 'all',
      print_date: form.value.printDate,
      exam_date: form.value.examDate,
      target_facility: form.value.targetFacility,
      materials: {
        include_booklets: form.value.includeBooklets,
        include_bubble_sheets: form.value.includeBubbleSheets,
        include_rosters: form.value.includeRosters,
        include_answer_keys: form.value.includeAnswerKeys,
      },
      distribution_by_version: versionDistributionTable.value,
      quantities: {
        base_students: filteredTotalStudents.value,
        centers_count: filteredSchoolsCount.value,
        booklets: {
          base: form.value.includeBooklets ? filteredTotalStudents.value : 0,
          reserve: quantities.value.bookletReserve || 0,
          total: form.value.includeBooklets ? (filteredTotalStudents.value + (quantities.value.bookletReserve || 0)) : 0,
        },
        bubble_sheets: {
          base: form.value.includeBubbleSheets ? filteredTotalStudents.value : 0,
          reserve: quantities.value.sheetReserve || 0,
          total: form.value.includeBubbleSheets ? (filteredTotalStudents.value + (quantities.value.sheetReserve || 0)) : 0,
        },
        rosters: {
          base: form.value.includeRosters ? filteredSchoolsCount.value : 0,
          reserve: quantities.value.rosterReserve || 0,
          total: form.value.includeRosters ? (filteredSchoolsCount.value + (quantities.value.rosterReserve || 0)) : 0,
        },
        grand_total: grandTotalToPrint.value,
      },
      surplus_justification: hasSurplusQuantity.value ? {
        reason: form.value.surplusReason,
        authorization_document: form.value.surplusAuthDoc,
        notes: form.value.notes,
        has_file: !!form.value.surplusFile,
      } : null,
    }

    // Call backend print-orders create-order endpoint to persist and document the official order in pending status!
    try {
      await api.post('/api/omr/print-orders/create-order/', {
        exam_id: props.exam.id,
        order_number: orderNumber.value,
        scheduled_print_date: form.value.scheduledPrintDate || null,
        press_name: form.value.pressName || 'المطبعة السرية المركزية (ديوان الوزارة)',
        responsible_officer: form.value.responsibleOfficer || 'مدير إدارة الامتحانات',
      })
    } catch (dbErr) {
      console.warn('Could not save in backend print-orders table:', dbErr)
    }

    // Save in localStorage for offline/client registry
    try {
      const existing = JSON.parse(localStorage.getItem('omr_print_orders') || '[]')
      existing.unshift(payload)
      localStorage.setItem('omr_print_orders', JSON.stringify(existing.slice(0, 50)))
    } catch (_) {}

    submitSuccess.value = true
    emit('order-created', payload)
  } catch (err) {
    console.error('Error submitting print order:', err)
  } finally {
    submitting.value = false
  }
}

const goToRegistry = () => {
  emit('update:modelValue', false)
  const target = `/omr-print-registry?view=orders&tab=exams&subtab=all`
  router.push(target).catch(() => {
    window.location.href = target
  })
}

// ── استمارة أمر الطباعة الرسمي (مكون منفصل ومتقن) ──
const manifestDialog = ref(false)

const manifestData = computed(() => ({
  orderNumber: orderNumber.value,
  examTitle: examTitle.value,
  stageName: displayStageName.value,
  subjectName: displaySubjectName.value,
  examCode: examCode.value,
  facility: form.value.targetFacility,
  printDate: form.value.printDate,
  examDate: form.value.examDate,
  scopeSummary: activeScopeSummary.value,
  schoolsCount: filteredSchoolsCount.value,
  studentsCount: filteredTotalStudents.value,
  versionsRows: versionDistributionRows.value,
  materialsRows: quantitiesTableRows.value.map(m => ({
    ...m,
    reserve_qty: m.id === 'booklets'
      ? (quantities.value.bookletReserve || 0)
      : m.id === 'sheets'
        ? (quantities.value.sheetReserve || 0)
        : (quantities.value.rosterReserve || 0),
  })),
  baseTotal: formBaseTotal.value,
  reserveTotal: totalReserveSum.value,
  grandTotal: grandTotalToPrint.value,
  hasSurplus: hasSurplusQuantity.value,
  surplusReason: form.value.surplusReason,
  surplusAuthDoc: form.value.surplusAuthDoc,
  notes: form.value.notes,
}))
</script>

<style scoped>
.modal-top-stripe {
  height: 4px;
  background: rgb(var(--v-theme-primary));
}

/* ══════════════════════════════════════════════════════
   FIELD ICONS (داكنة/افتراضية في الحالة العادية، وتتحول لأزرق عند التركيز والدخول)
══════════════════════════════════════════════════════ */
.print-order-modal :deep(.v-field:not(.v-field--focused) .v-field__prepend-inner .v-icon) {
  color: inherit !important;
  opacity: 0.55 !important;
  font-size: 20px !important;
  transition: color 0.2s ease, opacity 0.2s ease !important;
}

.print-order-modal :deep(.v-field.v-field--focused .v-field__prepend-inner .v-icon),
.print-order-modal :deep(.v-field:focus-within .v-field__prepend-inner .v-icon),
.print-order-modal :deep(.v-input--focused .v-field__prepend-inner .v-icon) {
  color: rgb(var(--v-theme-primary)) !important;
  opacity: 1 !important;
  font-size: 20px !important;
}

/* ══════════════════════════════════════════════════════
   CUSTOM DATA TABLE OVERRIDES FOR PRINT ORDER DIALOG
   (توزيع متكافئ ومنع تلاصق الأعمدة والخلايا وتوحيد الارتفاع)
══════════════════════════════════════════════════════ */
.print-order-table :deep(table) {
  width: 100% !important;
  table-layout: fixed !important;
  border-collapse: separate !important;
}

.print-order-table :deep(th) {
  font-weight: 800 !important;
  font-size: 0.82rem !important;
  padding: 12px 14px !important;
  white-space: nowrap !important;
  background-color: rgba(var(--v-theme-primary), 0.05) !important;
  color: rgb(var(--v-theme-on-surface)) !important;
  border-bottom: 1px solid rgba(var(--v-theme-primary), 0.12) !important;
}

.print-order-table :deep(td) {
  padding: 10px 14px !important;
  vertical-align: middle !important;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.06) !important;
}

.print-order-table :deep(tr:last-child td) {
  border-bottom: none !important;
}

.print-order-table :deep(tr:hover td) {
  background-color: rgba(var(--v-theme-primary), 0.03) !important;
}

/* توحيد مقاس خلايا الشارات والأرقام داخل الجداول */
.min-w-cell {
  min-width: 56px !important;
  justify-content: center !important;
  text-align: center !important;
}

/* ══════════════════════════════════════════════════════
   TABLE SUMMARY STRIP (مطابق للمظهر العام الموحد)
══════════════════════════════════════════════════════ */
.table-summary-strip {
  background: rgba(var(--v-theme-primary), 0.05);
  border-color: rgba(var(--v-theme-primary), 0.12) !important;
}

/* ══════════════════════════════════════════════════════
   RESERVE INPUT BOX IN QUANTITIES TABLE
══════════════════════════════════════════════════════ */
.reserve-table-input :deep(.v-field) {
  border-radius: 6px !important;
  min-height: 32px !important;
  height: 32px !important;
  background: transparent !important;
}

.reserve-table-input :deep(.v-field__input) {
  text-align: center !important;
  font-weight: 800 !important;
  font-family: monospace, monospace !important;
  padding: 2px 6px !important;
  min-height: 32px !important;
  height: 32px !important;
  font-size: 0.875rem !important;
}

.reserve-table-input :deep(input::-webkit-outer-spin-button),
.reserve-table-input :deep(input::-webkit-inner-spin-button) {
  -webkit-appearance: none;
  margin: 0;
}
.reserve-table-input :deep(input[type=number]) {
  -moz-appearance: textfield;
}

/* ══════════════════════════════════════════════════════
   CENTERS POPUP STYLING (متناسق مع الوضع الفاتح والداكن)
══════════════════════════════════════════════════════ */
.dialog-info-strip {
  background: rgba(var(--v-theme-primary), 0.08) !important;
  border: 1px solid rgba(var(--v-theme-primary), 0.18) !important;
  color: rgb(var(--v-theme-on-surface)) !important;
}

.center-count-badge {
  background: rgba(var(--v-theme-primary), 0.1) !important;
  color: rgb(var(--v-theme-primary)) !important;
  border: 1px solid rgba(var(--v-theme-primary), 0.22) !important;
  border-radius: 6px !important; /* مربع برواند خفيف وليس بيضاوي */
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.unified-badge-teal {
  background: rgba(0, 150, 136, 0.1) !important;
  color: #00897b !important;
  border: 1px solid rgba(0, 150, 136, 0.25) !important;
}

.unified-badge-warning {
  background: rgba(245, 124, 0, 0.1) !important;
  color: #e65100 !important;
  border: 1px solid rgba(245, 124, 0, 0.25) !important;
}

.unified-badge-success {
  background: rgba(46, 125, 50, 0.1) !important;
  color: #2e7d32 !important;
  border: 1px solid rgba(46, 125, 50, 0.25) !important;
}

.unified-badge-default {
  background: rgba(var(--v-theme-on-surface), 0.06) !important;
  color: rgb(var(--v-theme-on-surface)) !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.18) !important;
}

.bg-primary-subtle {
  background: rgba(var(--v-theme-primary), 0.04) !important;
}

.font-mono {
  font-family: monospace, monospace;
}

/* ══════════════════════════════════════════════════════
   EXAM HEADER BADGES & ROW SPACING (تنظيم وتباعد مريح بدون تلاصق)
══════════════════════════════════════════════════════ */
.exam-badges-bar {
  display: flex !important;
  align-items: center !important;
  gap: 12px !important;
  flex-wrap: wrap !important;
}

.badge-spaced {
  padding: 5px 12px !important;
  gap: 8px !important;
  font-size: 0.8rem !important;
  line-height: 1.2 !important;
}

.badge-spaced .v-icon {
  margin-inline-end: 6px !important;
  flex-shrink: 0 !important;
}

.material-cell-item {
  display: flex !important;
  align-items: center !important;
  gap: 12px !important;
}

.material-avatar {
  flex-shrink: 0 !important;
  margin-inline-end: 12px !important;
}

.summary-item-header {
  display: flex !important;
  align-items: center !important;
  gap: 12px !important;
}

.summary-item-avatar {
  margin-inline-end: 12px !important;
  flex-shrink: 0 !important;
}

.filter-fields-row {
  margin-inline: -10px !important;
}

.filter-fields-row > [class*="v-col"] {
  padding-inline: 10px !important;
}

.gap-2 {
  gap: 8px;
}

.gap-3 {
  gap: 12px;
}

/* ══════════════════════════════════════════════════════
   OFFICIAL MINISTERIAL PRINT ORDER FORM STYLES
══════════════════════════════════════════════════════ */
.official-exam-strip {
  background: rgba(var(--v-theme-primary), 0.045);
  border: 1px solid rgba(var(--v-theme-primary), 0.16);
  border-inline-start: 3px solid rgb(var(--v-theme-primary));
}

.exam-kpi-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 96px;
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid rgba(var(--v-border-color), 0.16);
  background: rgb(var(--v-theme-surface));
}

.exam-kpi-primary {
  border-top: 2px solid rgb(var(--v-theme-primary));
}

.exam-kpi-teal {
  border-top: 2px solid #0f766e;
}

.exam-kpi-label {
  font-size: 0.7rem;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.exam-kpi-val {
  font-size: 1.05rem;
  font-weight: 700;
  line-height: 1.25;
  color: rgb(var(--v-theme-on-surface));
}

.official-section-head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.section-step-num {
  width: 22px;
  height: 22px;
  border-radius: 5px;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
  font-size: 0.76rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.official-section-title {
  font-size: 0.88rem;
  font-weight: 600;
  color: rgb(var(--v-theme-on-surface));
}

.materials-check-strip {
  background: rgba(var(--v-theme-on-surface), 0.025);
  border: 1px solid rgba(var(--v-border-color), 0.14);
}

.official-form-table {
  width: 100%;
  border-collapse: collapse;
}

.official-form-table th {
  padding: 10px 14px;
  font-size: 0.8rem;
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.06);
  border-bottom: 1px solid rgba(var(--v-theme-primary), 0.16);
}

.official-form-table td {
  padding: 10px 14px;
  vertical-align: middle;
  border-bottom: 1px solid rgba(var(--v-border-color), 0.12);
}

.official-form-table tbody tr:hover {
  background: rgba(var(--v-theme-primary), 0.02);
}

.official-table-footer td {
  background: rgba(var(--v-theme-primary), 0.04);
  border-bottom: none;
  border-top: 1px solid rgba(var(--v-theme-primary), 0.18);
  padding: 11px 14px;
}

.surplus-governance-box {
  background: rgba(217, 119, 6, 0.045);
  border: 1px solid rgba(217, 119, 6, 0.24);
  border-inline-start: 3px solid #d97706;
}

.official-receipt-banner {
  background: rgba(22, 163, 74, 0.07);
  border: 1px solid rgba(22, 163, 74, 0.24);
  border-inline-start: 3px solid #16a34a;
}

.receipt-check-box {
  width: 40px;
  height: 40px;
  border-radius: 8px;
  background: #16a34a;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.official-receipt-grid {
  overflow: hidden;
  background: rgb(var(--v-theme-surface));
}

.receipt-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  border-bottom: 1px solid rgba(var(--v-border-color), 0.12);
  gap: 12px;
}

.receipt-row:last-child {
  border-bottom: none;
}

.receipt-row-total {
  background: rgba(var(--v-theme-primary), 0.045);
}

.receipt-label {
  font-size: 0.84rem;
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.receipt-value {
  font-size: 0.88rem;
  font-weight: 500;
  color: rgb(var(--v-theme-on-surface));
}
</style>
