<template>
  <div class="omr-remark-auditor pa-4 pa-md-6" dir="rtl">
    <!-- ── Header Banner ───────────────────────────────────────────── -->
    <v-card class="main-card pa-4 pa-md-5 rounded-2xl border mb-5" elevation="0">
      <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
        <div class="d-flex align-center gap-3">
          <v-avatar size="48" color="teal" variant="tonal" class="rounded-xl">
            <v-icon size="28">mdi-file-compare</v-icon>
          </v-avatar>
          <div>
            <h2 class="text-h6 font-weight-black mb-1">
              مدقّق المقارنة مع Remark Office والمجلد الصناعي الخلفي (Stage 4 Control Suite)
            </h2>
            <p class="text-caption text-medium-emphasis mb-0">
              تدقيق التطابق سؤالاً بسؤال مع مخرجات Remark Office OMR لإثبات الجاهزية الوطنية + إدارة مجلد الماسحات الصناعي الخلفي (24/7 Hot-Folder)
            </p>
          </div>
        </div>

        <v-btn-toggle v-model="activeSection" mandatory rounded="xl" color="teal" density="comfortable">
          <v-btn value="remark" prepend-icon="mdi-file-compare" class="font-weight-bold">
            مدقّق Remark Office
          </v-btn>
          <v-btn value="hotfolder" prepend-icon="mdi-folder-sync-outline" class="font-weight-bold">
            المجلد الصناعي (Hot-Folder)
          </v-btn>
        </v-btn-toggle>
      </div>
    </v-card>

    <!-- ════════════════════════════════════════════════════════════════
         SECTION 1: REMARK OFFICE OMR PARALLEL-RUN DIFF AUDITOR
         ════════════════════════════════════════════════════════════════ -->
    <template v-if="activeSection === 'remark'">
      <v-card class="main-card pa-4 pa-md-5 rounded-2xl border mb-5" elevation="0">
        <div class="text-subtitle-1 font-weight-black mb-4 d-flex align-center gap-2">
          <v-icon color="teal" size="20">mdi-upload-outline</v-icon>
          1. إعداد مقارنة نتائج Remark Office OMR
        </div>

        <v-row dense class="align-center">
          <v-col cols="12" md="3">
            <v-select
              v-model="compareMode"
              :items="compareModeOptions"
              item-title="title"
              item-value="value"
              label="مصدر المقارنة"
              variant="outlined"
              density="comfortable"
              rounded="lg"
              hide-details
            />
          </v-col>

          <v-col v-if="compareMode === 'exam'" cols="12" md="3">
            <v-text-field
              v-model="examIdInput"
              type="text" inputmode="numeric" :maxlength="12" :counter="12" :rules="[$required, $numeric, $max_length(12)]"
              label="رقم الاختبار في النظام (Exam ID) *"
              placeholder="مثال: 29"
              variant="outlined"
              density="comfortable"
              rounded="lg"
              prepend-inner-icon="mdi-identifier"
              hide-details="auto"
            />
          </v-col>

          <v-col v-else cols="12" md="3">
            <v-file-input
              v-model="systemFile"
              accept=".csv,.tsv,.xlsx,.xlsm"
              label="ملف نتائج نظامنا (CSV / Excel) *"
              variant="outlined"
              density="comfortable"
              rounded="lg"
              prepend-icon=""
              prepend-inner-icon="mdi-file-excel-outline"
              show-size
              clearable
              hide-details
            />
          </v-col>

          <v-col cols="12" md="4">
            <v-file-input
              v-model="remarkFile"
              accept=".csv,.tsv,.xlsx,.xlsm"
              label="ملف تصدير Remark Office (CSV / TSV / Excel) *"
              variant="outlined"
              density="comfortable"
              rounded="lg"
              prepend-icon=""
              prepend-inner-icon="mdi-file-delimited-outline"
              show-size
              clearable
              hide-details
            />
          </v-col>

          <v-col cols="12" md="2">
            <custom-btn
              type="show"
              label="تدقيق الآن"
              icon="mdi-check-decagram-outline"
              color="teal"
              variant="flat"
              block
              class="font-weight-black"
              :loading="loadingAudit"
              :disabled="!canRunAudit"
              :click="runRemarkAudit"
            />
          </v-col>
        </v-row>
      </v-card>

      <v-alert v-if="auditError" type="error" variant="tonal" rounded="xl" class="mb-4" closable @click:close="auditError = ''">
        {{ auditError }}
      </v-alert>

      <template v-if="auditReport">
        <!-- Executive Parity KPI Cards -->
        <v-row dense class="mb-5">
          <v-col cols="12" sm="6" md="3">
            <v-card class="main-card pa-4 rounded-2xl border h-100 text-center" elevation="0">
              <div class="text-caption font-weight-bold text-medium-emphasis mb-1">نسبة التطابق على مستوى الأسئلة</div>
              <div
                class="text-h4 font-weight-black font-mono"
                :class="auditSummary.cell_accuracy_pct >= 99.5 ? 'text-success' : 'text-warning'"
              >
                {{ auditSummary.cell_accuracy_pct }}%
              </div>
              <div class="text-caption text-medium-emphasis font-mono mt-1">
                {{ auditSummary.exact_cell_matches }} / {{ auditSummary.total_cells_compared }} خانة متطابقة
              </div>
            </v-card>
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <v-card class="main-card pa-4 rounded-2xl border h-100 text-center" elevation="0">
              <div class="text-caption font-weight-bold text-medium-emphasis mb-1">الطلاب المتطابقون 100%</div>
              <div class="text-h4 font-weight-black font-mono text-primary">
                {{ auditSummary.exact_student_match_pct }}%
              </div>
              <div class="text-caption text-medium-emphasis font-mono mt-1">
                {{ auditSummary.exact_student_match_count }} من أصل {{ auditSummary.matched_students }} طالب مشترك
              </div>
            </v-card>
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <v-card class="main-card pa-4 rounded-2xl border h-100 text-center" elevation="0">
              <div class="text-caption font-weight-bold text-medium-emphasis mb-1">إجمالي الفروقات المكتشفة</div>
              <div
                class="text-h4 font-weight-black font-mono"
                :class="auditSummary.cell_mismatch_count === 0 ? 'text-success' : 'text-error'"
              >
                {{ auditSummary.cell_mismatch_count }}
              </div>
              <div class="text-caption text-medium-emphasis mt-1">
                <span v-if="auditSummary.score_exact_match_pct !== null">
                  تطابق الدرجات: {{ auditSummary.score_exact_match_pct }}% (أقصى فرق {{ auditSummary.max_score_diff }})
                </span>
                <span v-else>مقارنة إجابات تفصيلية</span>
              </div>
            </v-card>
          </v-col>

          <v-col cols="12" sm="6" md="3">
            <v-card class="main-card pa-4 rounded-2xl border h-100 text-center" elevation="0">
              <div class="text-caption font-weight-bold text-medium-emphasis mb-1">تغطية كشف الطلاب</div>
              <div class="text-h5 font-weight-black font-mono text-indigo mt-1">
                Remark: {{ auditSummary.remark_students }} | نظامنا: {{ auditSummary.system_students }}
              </div>
              <div class="text-caption text-medium-emphasis mt-1">
                فقط في Remark: {{ auditSummary.only_in_remark_count }} • فقط في نظامنا: {{ auditSummary.only_in_system_count }}
              </div>
            </v-card>
          </v-col>
        </v-row>

        <!-- Mismatches Table -->
        <v-card class="main-card pa-4 rounded-2xl border" elevation="0">
          <div class="d-flex flex-wrap align-center justify-space-between gap-2 mb-3">
            <div class="text-subtitle-1 font-weight-black d-flex align-center gap-2">
              <v-icon :color="auditSummary.cell_mismatch_count === 0 ? 'success' : 'error'" size="20">
                {{ auditSummary.cell_mismatch_count === 0 ? 'mdi-check-circle' : 'mdi-alert-circle-outline' }}
              </v-icon>
              جدول الفروقات سؤالاً بسؤال ({{ auditReport.mismatches.length }})
            </div>
            <custom-btn
              type="show"
              label="تصدير الفروقات (CSV)"
              icon="mdi-download"
              color="teal"
              variant="tonal"
              v-if="auditReport.mismatches.length > 0"
              class="font-weight-bold"
              :click="exportMismatchesCsv"
            />
          </div>

          <v-alert v-if="auditReport.mismatches.length === 0" type="success" variant="tonal" rounded="xl">
            <strong>تطابق تام 100%!</strong> لا يوجد أي اختلاف واحد بين نتائج Remark Office ونتائج نظامنا في جميع الأسئلة والطلاب المشتركين.
          </v-alert>

          <v-table v-else density="compact" class="rounded-xl border">
            <thead>
              <tr>
                <th class="text-right font-weight-black">رقم الجلوس</th>
                <th class="text-right font-weight-black">الطالب</th>
                <th class="text-center font-weight-black">السؤال</th>
                <th class="text-center font-weight-black">إجابة Remark</th>
                <th class="text-center font-weight-black">إجابة نظامنا</th>
                <th class="text-center font-weight-black">ثقة نظامنا</th>
                <th class="text-center font-weight-black">مراجعة بشرية؟</th>
                <th class="text-center font-weight-black">الدليل المصوّر</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(m, idx) in auditReport.mismatches" :key="idx">
                <td class="font-mono font-weight-black">{{ m.seat_number }}</td>
                <td class="text-caption">{{ m.student_name || '—' }}</td>
                <td class="text-center font-mono font-weight-bold">Q{{ m.question_number }}</td>
                <td class="text-center">
                  <v-chip size="x-small" color="deep-orange" variant="tonal" class="font-mono font-weight-bold">
                    {{ m.remark_raw }}
                  </v-chip>
                </td>
                <td class="text-center">
                  <v-chip size="x-small" color="primary" variant="flat" class="font-mono font-weight-bold">
                    {{ m.system_raw }}
                  </v-chip>
                </td>
                <td class="text-center font-mono text-caption">{{ m.system_confidence_pct }}%</td>
                <td class="text-center">
                  <v-chip size="x-small" :color="m.system_needs_review ? 'warning' : 'grey'" variant="tonal">
                    {{ m.system_needs_review ? 'مُحالة للمراجعة' : 'آلي' }}
                  </v-chip>
                </td>
                <td class="text-center">
                  <custom-btn
                    type="show"
                    label="عرض الورقة"
                    icon="mdi-eye-outline"
                    color="teal"
                    variant="tonal"
                    v-if="m.annotated_url"
                    :click="() => { openProofImage(m) }"
                  />
                  <span v-else class="text-caption text-medium-emphasis">—</span>
                </td>
              </tr>
            </tbody>
          </v-table>
        </v-card>
      </template>
    </template>

    <!-- ════════════════════════════════════════════════════════════════
         SECTION 2: SERVER-SIDE INDUSTRIAL HOT-FOLDER CONSOLE
         ════════════════════════════════════════════════════════════════ -->
    <template v-else>
      <v-alert v-if="hfError" type="error" variant="tonal" rounded="xl" class="mb-4" closable @click:close="hfError = ''">
        {{ hfError }}
      </v-alert>
      <v-alert v-if="hfSuccess" type="success" variant="tonal" rounded="xl" class="mb-4" closable @click:close="hfSuccess = ''">
        {{ hfSuccess }}
      </v-alert>

      <!-- Live Directory Queue Counters -->
      <v-row dense class="mb-5">
        <v-col cols="6" sm="3">
          <v-card class="main-card pa-4 rounded-2xl border text-center" elevation="0">
            <div class="text-caption font-weight-bold text-medium-emphasis">في الانتظار (inbox)</div>
            <div class="text-h4 font-weight-black font-mono text-warning">{{ hfCounts.inbox || 0 }}</div>
          </v-card>
        </v-col>
        <v-col cols="6" sm="3">
          <v-card class="main-card pa-4 rounded-2xl border text-center" elevation="0">
            <div class="text-caption font-weight-bold text-medium-emphasis">قيد المعالجة (processing)</div>
            <div class="text-h4 font-weight-black font-mono text-primary">{{ hfCounts.processing || 0 }}</div>
          </v-card>
        </v-col>
        <v-col cols="6" sm="3">
          <v-card class="main-card pa-4 rounded-2xl border text-center" elevation="0">
            <div class="text-caption font-weight-bold text-medium-emphasis">مؤرشفة ومكتملة (done)</div>
            <div class="text-h4 font-weight-black font-mono text-success">{{ hfCounts.done || 0 }}</div>
          </v-card>
        </v-col>
        <v-col cols="6" sm="3">
          <v-card class="main-card pa-4 rounded-2xl border text-center" elevation="0">
            <div class="text-caption font-weight-bold text-medium-emphasis">معزولة للفحص (failed)</div>
            <div class="text-h4 font-weight-black font-mono text-error">{{ hfCounts.failed || 0 }}</div>
          </v-card>
        </v-col>
      </v-row>

      <!-- Server Folder Config & Manual Sweep -->
      <v-card class="main-card pa-4 pa-md-5 rounded-2xl border mb-5" elevation="0">
        <div class="d-flex flex-wrap align-center justify-space-between gap-2 mb-3">
          <div>
            <div class="text-subtitle-1 font-weight-black">إعدادات مجلد الماسحات الصناعي على الخادم</div>
            <div class="text-caption font-mono text-medium-emphasis" dir="ltr">
              Inbox: {{ hfStatus.inbox_dir || '—' }}
            </div>
          </div>
          <div class="d-flex gap-2">
            <custom-btn
              type="show"
              label="تحديث الحالة"
              icon="mdi-refresh"
              variant="outlined"
              :loading="loadingHf"
              :click="fetchHotFolder"
            />
            <custom-btn
              type="show"
              label="مسح وتصحيح مجلد inbox الآن"
              icon="mdi-play-speed"
              color="teal"
              variant="flat"
              class="font-weight-black"
              :loading="scanningHf"
              :click="triggerHotFolderSweep"
            />
          </div>
        </div>

        <v-row dense class="align-center mt-2">
          <v-col cols="12" sm="4">
            <v-text-field
              v-model="hfConfig.default_exam_id"
              type="text" inputmode="numeric" :maxlength="12" :counter="12" :rules="[$required, $numeric, $max_length(12)]"
              label="رقم الاختبار الافتراضي (اختياري)"
              variant="outlined"
              density="comfortable"
              rounded="lg"
              hide-details="auto"
            />
          </v-col>
          <v-col cols="12" sm="4">
            <v-text-field
              v-model="hfConfig.default_template_id"
              label="القالب الافتراضي (AUTO أو رقم القالب)"
              variant="outlined"
              density="comfortable"
              rounded="lg"
              hide-details
            />
          </v-col>
          <v-col cols="12" sm="2">
            <v-text-field
              v-model.number="hfConfig.dpi"
              type="number"
              min="72"
              max="600"
              :rules="[v => v === null || v === '' || (Number(v) >= 72 && Number(v) <= 600) || 'الدقة يجب أن تكون بين 72 و 600 DPI']"
              label="الدقة DPI"
              variant="outlined"
              density="comfortable"
              rounded="lg"
              hide-details="auto"
            />
          </v-col>
          <v-col cols="12" sm="2">
            <custom-btn
              type="show"
              label="حفظ الإعدادات"
              icon="mdi-check"
              color="primary"
              variant="tonal"
              block
              class="font-weight-bold"
              :loading="savingHf"
              :click="saveHotFolderConfig"
            />
          </v-col>
        </v-row>

        <v-sheet rounded="xl" class="pa-3 mt-4 border" style="background: rgba(15, 23, 42, 0.92); color: #e2e8f0;" dir="ltr">
          <div class="text-caption font-mono">
            # 24/7 Background Daemon Command (systemd / Windows Service):<br />
            python manage.py run_omr_hotfolder --exam-id {{ hfConfig.default_exam_id || 29 }} --template-id {{ hfConfig.default_template_id || 'AUTO' }} --interval 3
          </div>
        </v-sheet>
      </v-card>

      <!-- Recent Hot-Folder History -->
      <v-card class="main-card pa-4 rounded-2xl border" elevation="0">
        <div class="text-subtitle-1 font-weight-black mb-3">
          سجل آخر الملفات المعالجة من المجلد الصناعي (مع منع التكرار SHA-256)
        </div>
        <div v-if="!hfHistory.length" class="py-8 text-center text-medium-emphasis text-caption">
          لم تتم معالجة أي ملفات من مجلد الخادم بعد. انسخ أي ملف PDF / TIFF / JPG إلى مجلد inbox ثم اضغط «مسح وتصحيح مجلد inbox الآن» أو شغّل خدمة الخلفية.
        </div>
        <v-table v-else density="compact" class="rounded-xl border">
          <thead>
            <tr>
              <th class="text-right font-weight-black">الوقت</th>
              <th class="text-right font-weight-black">اسم الملف</th>
              <th class="text-center font-weight-black">بصمة SHA-256</th>
              <th class="text-center font-weight-black">الأوراق</th>
              <th class="text-center font-weight-black">الزمن</th>
              <th class="text-center font-weight-black">الحالة</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(h, idx) in hfHistory" :key="idx">
              <td class="font-mono text-caption">{{ h.timestamp }}</td>
              <td class="font-weight-bold text-caption">{{ h.filename }}</td>
              <td class="text-center font-mono text-caption">{{ h.sha256 }}</td>
              <td class="text-center font-mono">{{ h.sheets_processed ?? '—' }}</td>
              <td class="text-center font-mono text-caption">{{ h.elapsed_ms ? `${h.elapsed_ms} ms` : '—' }}</td>
              <td class="text-center">
                <v-chip
                  size="x-small"
                  :color="h.status === 'completed' ? 'success' : (h.status === 'duplicate_skipped' ? 'info' : 'error')"
                  variant="flat"
                  class="font-weight-bold"
                >
                  {{ h.status === 'completed' ? 'مكتمل' : (h.status === 'duplicate_skipped' ? 'مكرر (تخطي)' : 'فشل') }}
                </v-chip>
              </td>
            </tr>
          </tbody>
        </v-table>
      </v-card>
    </template>

    <!-- Proof Sheet Dialog -->
    <v-dialog v-model="proofDialog" max-width="1100">
      <v-card rounded="xl" class="pa-3">
        <div class="d-flex align-center justify-space-between px-2 pb-2 mb-2 border-b">
          <div class="text-subtitle-2 font-weight-black">{{ proofTitle }}</div>
          <custom-btn
            type="show"
            :isIcon="true"
            icon="mdi-close"
            variant="text"
            :click="() => { proofDialog = false }"
          />
        </div>
        <v-img v-if="proofUrl" :src="proofUrl" max-height="78vh" contain class="rounded-lg bg-grey-lighten-4" />
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { omrTelemetryAPI } from '@/services/omr/endpoints'
import settings from '../../../../settings'

const activeSection = ref('remark')

// ── Remark Auditor State ────────────────────────────────────────────────────
const compareMode = ref('exam')
const compareModeOptions = [
  { title: 'مقارنة مع قاعدة بيانات اختبار (Exam ID)', value: 'exam' },
  { title: 'مقارنة ملفين مباشرة (Remark ضد ملف CSV/Excel)', value: 'files' },
]
const examIdInput = ref('')
const remarkFile = ref(null)
const systemFile = ref(null)
const loadingAudit = ref(false)
const auditError = ref('')
const auditReport = ref(null)

const proofDialog = ref(false)
const proofUrl = ref('')
const proofTitle = ref('')

const singleRemarkFile = computed(() => (Array.isArray(remarkFile.value) ? remarkFile.value[0] : remarkFile.value))
const singleSystemFile = computed(() => (Array.isArray(systemFile.value) ? systemFile.value[0] : systemFile.value))
const auditSummary = computed(() => auditReport.value?.summary || {})

const canRunAudit = computed(() => {
  if (!singleRemarkFile.value) return false
  if (compareMode.value === 'exam') return Boolean(String(examIdInput.value || '').trim())
  return Boolean(singleSystemFile.value)
})

async function runRemarkAudit() {
  if (!canRunAudit.value) return
  loadingAudit.value = true
  auditError.value = ''
  try {
    const fd = new FormData()
    fd.append('remark_file', singleRemarkFile.value)
    if (compareMode.value === 'exam') {
      fd.append('exam_id', String(examIdInput.value).trim())
    } else {
      fd.append('system_file', singleSystemFile.value)
    }
    const res = await omrTelemetryAPI.runRemarkAudit(fd)
    auditReport.value = res?.data ?? res
  } catch (err) {
    auditError.value = err?.response?.data?.error || err?.message || 'تعذر تنفيذ المقارنة مع Remark Office'
  } finally {
    loadingAudit.value = false
  }
}

function openProofImage(m) {
  const token = localStorage.getItem('access_token') || localStorage.getItem('token') || ''
  const base = (settings?.apiBaseUrl || '').replace(/\/$/, '')
  const sep = m.annotated_url.includes('?') ? '&' : '?'
  proofUrl.value = `${base}${m.annotated_url}${token ? `${sep}token=${encodeURIComponent(token)}` : ''}`
  proofTitle.value = `ورقة الطالب ${m.seat_number} — السؤال Q${m.question_number} (Remark: ${m.remark_raw} | نظامنا: ${m.system_raw})`
  proofDialog.value = true
}

function exportMismatchesCsv() {
  const rows = auditReport.value?.mismatches || []
  if (!rows.length) return
  const headers = ['seat_number', 'student_name', 'question_number', 'remark_answer', 'system_answer', 'confidence_pct', 'needs_review']
  const lines = [headers.join(',')]
  for (const r of rows) {
    lines.push([
      r.seat_number,
      `"${String(r.student_name || '').replace(/"/g, '""')}"`,
      r.question_number,
      r.remark_raw,
      r.system_raw,
      r.system_confidence_pct,
      r.system_needs_review ? 'YES' : 'NO',
    ].join(','))
  }
  const blob = new Blob(['\uFEFF' + lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `remark_diff_audit_${Date.now()}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

// ── Hot-Folder Console State ────────────────────────────────────────────────
const loadingHf = ref(false)
const savingHf = ref(false)
const scanningHf = ref(false)
const hfError = ref('')
const hfSuccess = ref('')
const hfStatus = ref({})
const hfConfig = reactive({
  default_exam_id: '',
  default_template_id: 'AUTO',
  dpi: 300,
})

const hfCounts = computed(() => hfStatus.value?.counts || {})
const hfHistory = computed(() => hfStatus.value?.recent_history || [])

async function fetchHotFolder() {
  loadingHf.value = true
  hfError.value = ''
  try {
    const res = await omrTelemetryAPI.getHotFolderStatus()
    const data = res?.data ?? res
    hfStatus.value = data
    if (data?.config) {
      hfConfig.default_exam_id = data.config.default_exam_id ?? ''
      hfConfig.default_template_id = data.config.default_template_id || 'AUTO'
      hfConfig.dpi = data.config.dpi || 300
    }
  } catch (err) {
    hfError.value = err?.response?.data?.error || err?.message || 'تعذر قراءة حالة مجلد الخادم'
  } finally {
    loadingHf.value = false
  }
}

async function saveHotFolderConfig() {
  savingHf.value = true
  hfError.value = ''
  hfSuccess.value = ''
  try {
    await omrTelemetryAPI.saveHotFolderConfig({
      default_exam_id: hfConfig.default_exam_id || null,
      default_template_id: hfConfig.default_template_id || 'AUTO',
      dpi: hfConfig.dpi || 300,
    })
    hfSuccess.value = 'تم حفظ إعدادات مجلد الماسحات الصناعي بنجاح'
    await fetchHotFolder()
  } catch (err) {
    hfError.value = err?.response?.data?.error || err?.message || 'تعذر حفظ الإعدادات'
  } finally {
    savingHf.value = false
  }
}

async function triggerHotFolderSweep() {
  scanningHf.value = true
  hfError.value = ''
  hfSuccess.value = ''
  try {
    const res = await omrTelemetryAPI.triggerHotFolderScan({
      exam_id: hfConfig.default_exam_id || null,
      template_id: hfConfig.default_template_id || 'AUTO',
      dpi: hfConfig.dpi || 300,
    })
    const data = res?.data ?? res
    const sw = data?.sweep || {}
    if (data?.hotfolder) hfStatus.value = data.hotfolder
    hfSuccess.value = `اكتملت دورة الفحص: ملفات معالجة=${sw.processed?.length || 0} | مكررة=${sw.duplicates?.length || 0} | فاشلة=${sw.failed?.length || 0}`
  } catch (err) {
    hfError.value = err?.response?.data?.error || err?.message || 'فشلت دورة الفحص'
  } finally {
    scanningHf.value = false
  }
}

watch(activeSection, (val) => {
  if (val === 'hotfolder') fetchHotFolder()
})

onMounted(() => {
  fetchHotFolder()
})
</script>

<style scoped>
.omr-remark-auditor {
  direction: rtl;
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border-color: rgba(var(--v-border-color), 0.14) !important;
}

.font-mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
</style>
