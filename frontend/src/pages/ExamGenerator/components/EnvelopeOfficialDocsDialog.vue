<template>
  <CustomDialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    width="92vw"
    height="90vh"
    :title="dialogTitle"
    :subTitle="dialogSubtitle"
    :showClose="true"
  >
    <div class="official-docs-shell">
      <!-- Top Control & Print Toolbar -->
      <div class="d-print-none docs-toolbar rounded-xl border border-slate-200 bg-white pa-3 px-4 mb-4">
        <div class="d-flex align-center justify-space-between flex-wrap gap-3">
          <!-- Mode Info & Print Options -->
          <div class="d-flex align-center gap-3 flex-wrap">
            <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold">
              <v-icon start size="15">{{ modeIcon }}</v-icon>
              {{ modeSummaryText }}
            </v-chip>

            <!-- Label Size Selector (for label modes) -->
            <div v-if="mode !== 'center_manifest'" class="size-toggle-bar pa-1 rounded-lg">
              <button
                type="button"
                class="size-toggle-btn"
                :class="{ 'is-active': activeLabelSize === 'A5' }"
                @click="activeLabelSize = 'A5'"
              >
                A5 أفقي (قياسي)
              </button>
              <button
                type="button"
                class="size-toggle-btn"
                :class="{ 'is-active': activeLabelSize === 'A4' }"
                @click="activeLabelSize = 'A4'"
              >
                A4 عمودي
              </button>
            </div>

            <!-- Separator Sheet Toggle (for batch_labels mode) -->
            <v-switch
              v-if="mode === 'batch_labels'"
              v-model="showSeparators"
              label="إدراج ورقة فاصلة قبل كل مركز"
              color="primary"
              density="compact"
              hide-details
              class="ms-1"
            />
          </div>

          <!-- Primary Print & Track Confirmation Actions -->
          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="add"
              :label="printing ? 'جاري تجهيز الطباعة...' : printButtonLabel"
              icon="mdi-printer"
              color="primary"
              class="font-weight-bold px-5"
              :loading="printing"
              :disabled="loadingQr || !envelopes.length"
              :click="printDocument"
            />

            <!-- Single-Label Explicit Track Confirmation Button -->
            <custom-btn
              v-if="mode === 'single_label' && primaryEnvelope"
              type="add"
              :label="primaryEnvelope.label_printed ? 'تم توثيق الليبل ✓' : 'توثيق طباعة الليبل ✓'"
              :icon="primaryEnvelope.label_printed ? 'mdi-check-decagram' : 'mdi-check-circle-outline'"
              :color="primaryEnvelope.label_printed ? 'teal-darken-1' : 'success'"
              :variant="primaryEnvelope.label_printed ? 'tonal' : 'flat'"
              class="font-weight-bold"
              :loading="confirmingLabel"
              :click="confirmSingleLabelPrinted"
            />
          </div>
        </div>

        <!-- Post-Print Explicit Confirmation Alert (Single Label) -->
        <v-alert
          v-if="mode === 'single_label' && awaitingConfirmation && primaryEnvelope && !primaryEnvelope.label_printed"
          type="warning"
          variant="tonal"
          density="compact"
          class="rounded-xl mt-3"
          icon="mdi-label-check-outline"
        >
          <div class="d-flex align-center justify-space-between flex-wrap gap-2">
            <div class="text-caption font-weight-bold">
              أُرسل ملصق المظروف <strong class="font-mono">{{ primaryEnvelope.envelope_code }}</strong> إلى الطابعة.
              تحقّق من وضوح النص ورمز QR ثم اضغط <strong>«توثيق طباعة الليبل ✓»</strong> لتسجيل المسار الثالث.
            </div>
            <custom-btn
              type="add"
              label="توثيق طباعة الليبل ✓"
              icon="mdi-check"
              color="success"
              size="small"
              class="font-weight-bold"
              :loading="confirmingLabel"
              :click="confirmSingleLabelPrinted"
            />
          </div>
        </v-alert>
      </div>

      <!-- Loading QR Codes State -->
      <div v-if="loadingQr" class="text-center py-12 rounded-2xl border border-slate-200 bg-white">
        <v-progress-circular indeterminate color="primary" size="42" class="mb-3" />
        <div class="text-body-2 font-weight-bold text-slate-700">جاري تجهيز الوثائق الوزارية ورموز التحقق (QR)...</div>
      </div>

      <!-- Printable Ministerial Preview Canvas -->
      <div v-else class="docs-preview-stage rounded-2xl border border-slate-200 pa-4 pa-md-6">
        <div ref="printableContainerRef" class="official-print-root" dir="rtl">

          <!-- ═══════════════════════════════════════════════════════════ -->
          <!-- MODE A & B: ENVELOPE LABELS (+ OPTIONAL CENTER SEPARATORS)  -->
          <!-- ═══════════════════════════════════════════════════════════ -->
          <template v-if="mode === 'single_label' || mode === 'batch_labels'">
            <div
              v-for="(page, pIdx) in renderedLabelPages"
              :key="page.key"
              class="ministerial-sheet"
              :class="[
                activeLabelSize === 'A5' ? 'sheet-a5-landscape' : 'sheet-a4-portrait',
                { 'is-last-sheet': pIdx === renderedLabelPages.length - 1 }
              ]"
            >
              <!-- ── SUB-TYPE 1: OFFICIAL CENTER SEPARATOR SHEET ── -->
              <div v-if="page.kind === 'separator'" class="sheet-double-frame separator-frame">
                <!-- Official 3-Column Yemeni Letterhead: Right=Ministry | Center=Eagle | Left=Doc Info -->
                <div class="ministry-header-grid is-separator-hdr">
                  <div class="hdr-right-col">
                    <img src="/yemen_calligraphy.svg" alt="الجمهورية اليمنية" class="yemen-calligraphy" />
                    <div class="gov-line-main">{{ headerLine2 }}</div>
                    <div class="gov-line-sub">اللجنة العليا للاختبارات</div>
                    <div class="gov-line-sub">لجنة المطبعة السرية المركزية</div>
                  </div>
                  <div class="hdr-center-col">
                    <img src="/yemen_eagle_official.png" alt="شعار الجمهورية اليمنية" class="republic-eagle is-hero-eagle" />
                  </div>
                  <div class="hdr-left-col is-text-block">
                    <div class="sep-hdr-doc-title">ورقة فاصلة — بداية مركز امتحاني جديد</div>
                    <div class="sep-hdr-exam">{{ examTitleLine }}</div>
                    <div v-if="trackAndYearLine" class="sep-hdr-sub">{{ trackAndYearLine }}</div>
                    <div class="sep-hdr-meta font-mono">
                      رمز المركز: {{ page.centerCode || '—' }} • {{ page.centerEnvelopesCount }} مظروف
                    </div>
                  </div>
                </div>

                <!-- Center Highlight Body -->
                <div class="separator-hero-box">
                  <div class="sep-kicker">يُرجى التحقّق وفصل حزمة هذا المركز قبل بدء طباعة المركز التالي</div>
                  <div class="sep-center-name">
                    {{ page.centerName }}
                    <span v-if="page.centerCode" class="sep-center-code">({{ page.centerCode }})</span>
                  </div>
                  <div class="sep-geo-line">
                    المحافظة: <strong>{{ page.governorateName || '—' }}</strong>
                    <span class="sep-dot">•</span>
                    المديرية: <strong>{{ page.directorateName || '—' }}</strong>
                  </div>

                  <div class="sep-stats-strip">
                    <div class="sep-stat-cell">
                      <span class="sep-stat-lbl">عدد مظاريف المركز</span>
                      <strong class="sep-stat-val font-mono">{{ page.centerEnvelopesCount }}</strong>
                    </div>
                    <div class="sep-stat-cell">
                      <span class="sep-stat-lbl">نطاق أرقام الجلوس</span>
                      <strong class="sep-stat-val font-mono">{{ page.seatFrom }} ← {{ page.seatTo }}</strong>
                    </div>
                    <div class="sep-stat-cell">
                      <span class="sep-stat-lbl">إجمالي الأوراق</span>
                      <strong class="sep-stat-val font-mono">{{ page.centerTotalSheets }} ورقة</strong>
                    </div>
                  </div>
                </div>
              </div>

              <!-- ── SUB-TYPE 2: OFFICIAL ENVELOPE COVER LABEL ── -->
              <div v-else class="sheet-double-frame label-frame">
                <!-- 1. Official 3-Column Yemeni Ministry Header (Clean, Complete, No Extra Boxes) -->
                <div class="ministry-header-grid">
                  <!-- Right: Complete Official Calligraphy & Ministry Hierarchy -->
                  <div class="hdr-right-col">
                    <img src="/yemen_calligraphy.svg" alt="الجمهورية اليمنية" class="yemen-calligraphy" />
                    <div class="gov-line-main">{{ headerLine2 }}</div>
                    <div class="gov-line-sub">اللجنة العليا للاختبارات</div>
                    <div class="gov-line-sub">لجنة المطبعة السرية المركزية</div>
                  </div>

                  <!-- Center: Official Republic Eagle + Direct Ministerial Title -->
                  <div class="hdr-center-col">
                    <img src="/yemen_eagle_official.png" alt="شعار الجمهورية اليمنية" class="republic-eagle" />
                    <div class="official-doc-heading">ملصق مظروف اختبار سري</div>
                    <div class="doc-exam-title">{{ examTitleLine }}</div>
                    <div v-if="trackAndYearLine" class="doc-exam-sub">{{ trackAndYearLine }}</div>
                    <div v-if="isReprint" class="reprint-stamp">نسخة بديلة / معاد طباعتها</div>
                  </div>

                  <!-- Left: Clean QR Code + Code Only (No Nested Card Boxes) -->
                  <div class="hdr-left-col">
                    <div class="qr-clean-stack">
                      <img v-if="qrMap[page.env.envelope_code]" :src="qrMap[page.env.envelope_code]" alt="QR" class="clean-qr-img" />
                      <div class="qr-caption font-mono">{{ page.env.envelope_code }}</div>
                    </div>
                  </div>
                </div>

                <!-- 2. Structured Ministerial Specification Table -->
                <table class="ministerial-spec-table">
                  <tbody>
                    <tr>
                      <th>المحافظة</th>
                      <td>{{ page.env.governorateName || '—' }}</td>
                      <th>المديرية</th>
                      <td>{{ page.env.directorateName || '—' }}</td>
                    </tr>
                    <tr>
                      <th>المركز الامتحاني</th>
                      <td>
                        <strong>{{ page.env.examCenterName || '—' }}</strong>
                        <span v-if="page.env.examCenterCode" class="font-mono code-inline">({{ page.env.examCenterCode }})</span>
                      </td>
                      <th>رقم المظروف</th>
                      <td class="highlight-num font-mono">
                        {{ page.env.envelope_number }} / {{ page.env.total_envelopes_in_center }}
                      </td>
                    </tr>
                    <tr>
                      <th>نطاق أرقام الجلوس</th>
                      <td class="highlight-num font-mono">{{ page.env.seat_from }} ← {{ page.env.seat_to }}</td>
                      <th>التسلسلي العام</th>
                      <td class="font-mono">{{ page.env.serial_from }} ← {{ page.env.serial_to }}</td>
                    </tr>
                    <tr>
                      <th>محتوى الأوراق</th>
                      <td>
                        أساسي: <strong class="font-mono num-md">{{ page.env.students_count }}</strong>
                        <span class="sep-bar">|</span>
                        احتياط: <strong class="font-mono num-md">{{ page.env.reserve_count }}</strong>
                        <span class="sep-bar">|</span>
                        الإجمالي: <strong class="font-mono num-md">{{ page.env.total_sheets }}</strong>
                      </td>
                      <th>اللجان المشمولة</th>
                      <td>{{ formatList(page.env.committees_summary, '، ', 'كافة لجان النطاق') }}</td>
                    </tr>
                    <tr>
                      <th>المدارس المضمومة</th>
                      <td colspan="3">{{ formatList(page.env.schools_summary, ' • ', '—') }}</td>
                    </tr>
                  </tbody>
                </table>

                <!-- 3. Models Distribution Summary inside Envelope -->
                <div class="models-summary-box">
                  <div class="models-summary-hdr">
                    <span>توزيع النماذج الامتحانية داخل المظروف</span>
                    <span class="font-mono models-count-tag">{{ modelEntries(page.env).length }} نموذجاً</span>
                  </div>
                  <div class="models-pills-wrap">
                    <span
                      v-for="([mCode, mCnt]) in modelEntries(page.env)"
                      :key="mCode"
                      class="model-chip-box font-mono"
                    >
                      <strong>{{ mCode }}</strong>: {{ mCnt }}
                    </span>
                    <span v-if="!modelEntries(page.env).length" class="text-caption">—</span>
                  </div>
                </div>

                <!-- 4. Official 3-Column Custody & Sealing Signatures -->
                <div class="signatures-grid">
                  <div class="sign-cell">
                    <div class="sign-title">مسؤول الطباعة والعدّ</div>
                    <div class="sign-line">الاسم / التوقيع: ........................</div>
                  </div>
                  <div class="sign-cell">
                    <div class="sign-title">لجنة التغليف والختم السري</div>
                    <div class="sign-line">الاسم / التوقيع: ........................</div>
                  </div>
                  <div class="sign-cell">
                    <div class="sign-title">استلام رئيس المركز الامتحاني</div>
                    <div class="sign-line">الاسم / التوقيع: ........................</div>
                  </div>
                </div>
              </div>
            </div>
          </template>

          <!-- ═══════════════════════════════════════════════════════════ -->
          <!-- MODE C: CENTER DELIVERY & CUSTODY MANIFEST (A4 LANDSCAPE)   -->
          <!-- ═══════════════════════════════════════════════════════════ -->
          <template v-else-if="mode === 'center_manifest'">
            <div class="ministerial-sheet sheet-a4-landscape is-last-sheet">
              <div class="sheet-double-frame manifest-frame">
                <!-- 1. Official 3-Column Ministry Header (Clean, Complete, No Extra Boxes) -->
                <div class="ministry-header-grid">
                  <div class="hdr-right-col">
                    <img src="/yemen_calligraphy.svg" alt="الجمهورية اليمنية" class="yemen-calligraphy" />
                    <div class="gov-line-main">{{ headerLine2 }}</div>
                    <div class="gov-line-sub">اللجنة العليا للاختبارات</div>
                    <div class="gov-line-sub">لجنة المطبعة السرية المركزية</div>
                  </div>

                  <div class="hdr-center-col">
                    <img src="/yemen_eagle_official.png" alt="شعار الجمهورية اليمنية" class="republic-eagle" />
                    <div class="official-doc-heading">كشف استلام وتسليم مظاريف مركز امتحاني</div>
                    <div class="doc-exam-title">{{ examTitleLine }}</div>
                    <div v-if="trackAndYearLine" class="doc-exam-sub">{{ trackAndYearLine }}</div>
                  </div>

                  <div class="hdr-left-col">
                    <div class="qr-clean-stack">
                      <img v-if="manifestQrDataUrl" :src="manifestQrDataUrl" alt="QR" class="clean-qr-img" />
                      <div class="qr-caption font-mono">مركز {{ resolvedCenterCode || '—' }}</div>
                    </div>
                  </div>
                </div>

                <!-- 2. Center & Dispatch Metadata Strip -->
                <table class="ministerial-spec-table mb-3">
                  <tbody>
                    <tr>
                      <th>المحافظة</th>
                      <td>{{ primaryEnvelope?.governorateName || '—' }}</td>
                      <th>المديرية</th>
                      <td>{{ primaryEnvelope?.directorateName || '—' }}</td>
                      <th>تاريخ الكشف</th>
                      <td class="font-mono">{{ todayFormatted }}</td>
                    </tr>
                    <tr>
                      <th>المركز الامتحاني</th>
                      <td colspan="3">
                        <strong>{{ resolvedCenterName || '—' }}</strong>
                        <span v-if="resolvedCenterCode" class="font-mono code-inline">({{ resolvedCenterCode }})</span>
                      </td>
                      <th>الإجمالي الكلي</th>
                      <td>
                        <strong class="font-mono">{{ envelopes.length }}</strong> مظروف •
                        <strong class="font-mono">{{ manifestTotals.totalSheets }}</strong> ورقة
                      </td>
                    </tr>
                  </tbody>
                </table>

                <!-- 3. Official Manifest Table -->
                <table class="manifest-table">
                  <thead>
                    <tr>
                      <th style="width: 36px;">م</th>
                      <th>رمز المظروف</th>
                      <th>رقم المظروف</th>
                      <th>نطاق أرقام الجلوس</th>
                      <th>اللجان المشمولة</th>
                      <th>أساسي</th>
                      <th>احتياط</th>
                      <th>الإجمالي</th>
                      <th>المحتويات (أسئلة / OMR)</th>
                      <th>مطابقة الختم</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(env, idx) in envelopes" :key="env.id || env.envelope_code || idx">
                      <td class="text-center font-mono">{{ idx + 1 }}</td>
                      <td class="font-mono font-weight-bold">{{ env.envelope_code }}</td>
                      <td class="text-center font-mono">{{ env.envelope_number }} / {{ env.total_envelopes_in_center }}</td>
                      <td class="text-center font-mono font-weight-bold">{{ env.seat_from }} ← {{ env.seat_to }}</td>
                      <td>{{ formatList(env.committees_summary, '، ', '—') }}</td>
                      <td class="text-center font-mono">{{ env.students_count }}</td>
                      <td class="text-center font-mono">{{ env.reserve_count }}</td>
                      <td class="text-center font-mono font-weight-black">{{ env.total_sheets }}</td>
                      <td class="text-center text-caption">
                        {{ env.questions_printed ? '✓ أسئلة' : '☐ أسئلة' }} &nbsp;|&nbsp; {{ env.omr_printed ? '✓ OMR' : '☐ OMR' }}
                      </td>
                      <td class="text-center">☐ سليم ومختوم</td>
                    </tr>
                  </tbody>
                  <tfoot>
                    <tr class="manifest-totals-row">
                      <td colspan="5" class="text-right font-weight-black">الإجمالي العام لمظاريف المركز ({{ envelopes.length }} مظروف)</td>
                      <td class="text-center font-mono font-weight-black">{{ manifestTotals.students }}</td>
                      <td class="text-center font-mono font-weight-black">{{ manifestTotals.reserve }}</td>
                      <td class="text-center font-mono font-weight-black">{{ manifestTotals.totalSheets }}</td>
                      <td colspan="2" class="text-center">يُعتمد عند التطابق التام</td>
                    </tr>
                  </tfoot>
                </table>

                <!-- 4. Official 3-Column Handover Custody Signatures -->
                <div class="signatures-grid mt-4">
                  <div class="sign-cell">
                    <div class="sign-title">مسؤول التسليم بالمطبعة السرية</div>
                    <div class="sign-line">الاسم / التوقيع: ........................</div>
                  </div>
                  <div class="sign-cell">
                    <div class="sign-title">المندوب / اللجنة الأمنية المرافقة</div>
                    <div class="sign-line">الاسم / التوقيع: ........................</div>
                  </div>
                  <div class="sign-cell">
                    <div class="sign-title">رئيس المركز الامتحاني (المستلم)</div>
                    <div class="sign-line">الاسم / التوقيع والختم: .................</div>
                  </div>
                </div>
              </div>
            </div>
          </template>

        </div>
      </div>
    </div>

    <template #actions>
      <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-2">
        <div class="text-caption text-medium-emphasis d-flex align-center gap-2">
          <v-icon size="15" color="primary">mdi-shield-check-outline</v-icon>
          <span>وثيقة رسمية مهيأة للطباعة الفورية عبر المتصفح بدقة متجهية عالية</span>
        </div>
        <custom-btn
          label="إغلاق"
          variant="outlined"
          color="secondary"
          class="font-weight-bold px-5"
          :click="() => $emit('update:modelValue', false)"
        />
      </div>
    </template>
  </CustomDialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import QRCode from 'qrcode'
import { examsService } from '@/services/examsService'
import { printElementInIframe } from '../utils/dialogPrintHelper'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  mode: { type: String, default: 'single_label' }, // 'single_label' | 'batch_labels' | 'center_manifest'
  envelopes: { type: Array, default: () => [] },
  meta: { type: Object, default: () => ({}) },
  labelSize: { type: String, default: 'A5' },
  includeSeparators: { type: Boolean, default: true },
  isReprint: { type: Boolean, default: false },
  centerName: { type: String, default: '' },
  centerCode: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'label-confirmed'])

const loadingQr = ref(false)
const printing = ref(false)
const confirmingLabel = ref(false)
const awaitingConfirmation = ref(false)
const activeLabelSize = ref('A5')
const showSeparators = ref(true)
const qrMap = ref({})
const manifestQrDataUrl = ref('')
const printableContainerRef = ref(null)

const primaryEnvelope = computed(() => props.envelopes?.[0] || null)

const headerLine2 = computed(() => props.meta?.headerLine2 || 'وزارة التربية والتعليم والبحث العلمي')
const headerLine3 = computed(() => props.meta?.headerLine3 || 'اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية')

function cleanMetaPart(val) {
  const s = String(val ?? '').trim()
  if (!s || s === '-' || s === '—' || s === 'null' || s === 'undefined') return ''
  return s
}

const examTitleLine = computed(() => {
  const title = cleanMetaPart(props.meta?.examTitle)
  const subject = cleanMetaPart(props.meta?.subjectName)
  if (!title && !subject) return 'اختبار وزاري'
  if (title && subject && title.includes(subject)) return title
  return [title, subject].filter(Boolean).join(' — ')
})

const trackAndYearLine = computed(() => {
  const parts = [cleanMetaPart(props.meta?.classTrackName), cleanMetaPart(props.meta?.yearName)].filter(Boolean)
  return parts.join(' • ')
})

const resolvedCenterName = computed(() => props.centerName || primaryEnvelope.value?.examCenterName || '')
const resolvedCenterCode = computed(() => props.centerCode || primaryEnvelope.value?.examCenterCode || '')

const todayFormatted = computed(() => {
  const d = new Date()
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}/${m}/${day}`
})

const manifestTotals = computed(() => {
  const list = props.envelopes || []
  return {
    students: list.reduce((s, e) => s + Number(e.students_count || 0), 0),
    reserve: list.reduce((s, e) => s + Number(e.reserve_count || 0), 0),
    totalSheets: list.reduce((s, e) => s + Number(e.total_sheets || 0), 0),
  }
})

const renderedLabelPages = computed(() => {
  const list = props.envelopes || []
  const pages = []
  let lastCenterKey = ''

  // Pre-compute center stats for separator sheets
  const centerStats = new Map()
  for (const env of list) {
    const ck = `${env.examCenterCode || ''}-${env.examCenterName || ''}`
    if (!centerStats.has(ck)) {
      centerStats.set(ck, {
        count: 0,
        totalSheets: 0,
        seatFrom: env.seat_from,
        seatTo: env.seat_to,
      })
    }
    const st = centerStats.get(ck)
    st.count += 1
    st.totalSheets += Number(env.total_sheets || 0)
    if (env.seat_to) st.seatTo = env.seat_to
  }

  for (const env of list) {
    const ck = `${env.examCenterCode || ''}-${env.examCenterName || ''}`
    if (props.mode === 'batch_labels' && showSeparators.value && ck !== lastCenterKey) {
      lastCenterKey = ck
      const st = centerStats.get(ck)
      pages.push({
        kind: 'separator',
        key: `sep-${ck}`,
        centerName: env.examCenterName || '—',
        centerCode: env.examCenterCode || '',
        governorateName: env.governorateName || '',
        directorateName: env.directorateName || '',
        centerEnvelopesCount: env.total_envelopes_in_center || st?.count || 1,
        centerTotalSheets: st?.totalSheets || env.total_sheets || 0,
        seatFrom: st?.seatFrom || env.seat_from || '—',
        seatTo: st?.seatTo || env.seat_to || '—',
      })
    }
    pages.push({
      kind: 'label',
      key: `lbl-${env.id || env.envelope_code}`,
      env,
    })
  }
  return pages
})

const dialogTitle = computed(() => {
  if (props.mode === 'center_manifest') {
    return `كشف تسليم المركز — ${resolvedCenterName.value}`
  }
  if (props.mode === 'single_label' && primaryEnvelope.value) {
    return `ملصق المظروف السري — ${primaryEnvelope.value.envelope_code}`
  }
  return `ملصقات المظاريف الرسمية — ${props.meta?.examTitle || ''}`
})

const dialogSubtitle = computed(() => {
  if (props.mode === 'center_manifest') {
    return `${props.envelopes.length} مظروف • إجمالي ${manifestTotals.value.totalSheets} ورقة • مقاس A4 أفقي`
  }
  if (props.mode === 'single_label' && primaryEnvelope.value) {
    return `${primaryEnvelope.value.examCenterName || ''} • نطاق الجلوس: ${primaryEnvelope.value.seat_from} ← ${primaryEnvelope.value.seat_to}`
  }
  return `${props.envelopes.length} ملصق مظروف • ${showSeparators.value ? 'مع أوراق فاصلة للمراكز' : 'بدون أوراق فاصلة'}`
})

const modeIcon = computed(() => {
  if (props.mode === 'center_manifest') return 'mdi-clipboard-list-outline'
  if (props.mode === 'single_label') return 'mdi-label-outline'
  return 'mdi-label-multiple-outline'
})

const modeSummaryText = computed(() => {
  if (props.mode === 'center_manifest') return `كشف تسليم (${props.envelopes.length} مظروف)`
  if (props.mode === 'single_label') return `ملصق فردي (${activeLabelSize.value})`
  return `${renderedLabelPages.value.length} صفحة طباعة (${activeLabelSize.value})`
})

const printButtonLabel = computed(() => {
  if (props.mode === 'center_manifest') return 'طباعة كشف التسليم'
  if (props.mode === 'single_label') return 'طباعة ملصق المظروف'
  return `طباعة جميع الملصقات (${renderedLabelPages.value.length} صفحة)`
})

function formatList(arr, sep = '، ', fallback = '—') {
  if (!Array.isArray(arr) || !arr.length) return fallback
  return arr.join(sep)
}

function modelEntries(env) {
  return Object.entries(env?.models_summary || {})
}

async function generateQrCodes() {
  loadingQr.value = true
  try {
    if (props.mode === 'center_manifest') {
      const payload = `MANIFEST|EXAM:${props.meta?.examTitle || ''}|CENTER:${resolvedCenterCode.value || resolvedCenterName.value}|ENVS:${props.envelopes.length}|SHEETS:${manifestTotals.value.totalSheets}`
      manifestQrDataUrl.value = await QRCode.toDataURL(payload, {
        errorCorrectionLevel: 'M',
        margin: 1,
        width: 180,
        color: { dark: '#0f172a', light: '#ffffff' },
      })
    } else {
      const nextMap = {}
      await Promise.all(
        (props.envelopes || []).map(async (env) => {
          const payload = `${env.envelope_code}|C:${env.examCenterCode || '-'}|E:${env.envelope_number}/${env.total_envelopes_in_center}|S:${env.seat_from}-${env.seat_to}|N:${env.total_sheets}`
          try {
            nextMap[env.envelope_code] = await QRCode.toDataURL(payload, {
              errorCorrectionLevel: 'M',
              margin: 1,
              width: 180,
              color: { dark: '#0f172a', light: '#ffffff' },
            })
          } catch {
            nextMap[env.envelope_code] = ''
          }
        })
      )
      qrMap.value = nextMap
    }
  } finally {
    loadingQr.value = false
  }
}

async function printDocument() {
  if (!printableContainerRef.value || printing.value) return
  printing.value = true
  try {
    let pageRule = '@page { size: A5 landscape; margin: 6mm; }'
    if (props.mode === 'center_manifest') {
      pageRule = '@page { size: A4 landscape; margin: 8mm; }'
    } else if (activeLabelSize.value === 'A4') {
      pageRule = '@page { size: A4 portrait; margin: 10mm; }'
    }

    const extraCss = `
      @font-face {
        font-family: 'MinistryArabic';
        src: url('/fonts/MinistryArabic-Regular.ttf') format('truetype');
        font-weight: 400;
        font-style: normal;
      }
      @font-face {
        font-family: 'MinistryArabic';
        src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype');
        font-weight: 700;
        font-style: normal;
      }
      ${pageRule}
      html, body {
        margin: 0 !important;
        padding: 0 !important;
        background: #fff !important;
        font-family: 'MinistryArabic', 'Traditional Arabic', 'Tajawal', 'Cairo', sans-serif !important;
        -webkit-print-color-adjust: exact !important;
        print-color-adjust: exact !important;
      }
      .ministerial-sheet {
        margin: 0 auto !important;
        padding: 0 !important;
        box-shadow: none !important;
        border: none !important;
        width: 100% !important;
        max-width: none !important;
        min-height: ${props.mode === 'center_manifest' ? '186mm' : (activeLabelSize.value === 'A4' ? '270mm' : '132mm')} !important;
        page-break-after: always !important;
        break-after: page !important;
      }
      .ministerial-sheet.is-last-sheet {
        page-break-after: auto !important;
        break-after: auto !important;
      }
    `
    await printElementInIframe(printableContainerRef.value, {
      title: dialogTitle.value,
      extraCss,
    })
    if (props.mode === 'single_label') {
      awaitingConfirmation.value = true
    }
  } finally {
    printing.value = false
  }
}

async function confirmSingleLabelPrinted() {
  if (!primaryEnvelope.value?.id) return
  confirmingLabel.value = true
  try {
    const res = await examsService.markEnvelopePrinted(primaryEnvelope.value.id, { document_type: 'label' })
    awaitingConfirmation.value = false
    emit('label-confirmed', {
      envelope: res?.envelope || primaryEnvelope.value,
      message: res?.message || 'تم توثيق طباعة ملصق المظروف بنجاح.',
    })
  } catch (err) {
    console.error('Failed confirming label print:', err)
  } finally {
    confirmingLabel.value = false
  }
}

watch(
  () => [props.modelValue, props.mode, props.envelopes],
  ([isOpen]) => {
    if (isOpen) {
      activeLabelSize.value = (props.labelSize || 'A5').toUpperCase() === 'A4' ? 'A4' : 'A5'
      showSeparators.value = Boolean(props.includeSeparators)
      awaitingConfirmation.value = false
      generateQrCodes()
    }
  },
  { immediate: true, deep: true }
)
</script>

<style>
@font-face {
  font-family: 'MinistryArabic';
  src: url('/fonts/MinistryArabic-Regular.ttf') format('truetype');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: 'MinistryArabic';
  src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}
</style>

<style scoped>
.official-docs-shell {
  display: flex;
  flex-direction: column;
}

.size-toggle-bar {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
}

.size-toggle-btn {
  padding: 5px 12px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: #475569;
  font-size: 0.76rem;
  font-weight: 800;
  cursor: pointer;
  transition: all 0.15s ease;
}

.size-toggle-btn.is-active {
  background: #ffffff;
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
}

.docs-preview-stage {
  background: #f1f5f9;
  max-height: 68vh;
  overflow-y: auto;
}

/* ═══ OFFICIAL MINISTERIAL SHEET STYLING ═══ */
.official-print-root {
  font-family: 'MinistryArabic', 'Traditional Arabic', 'Tajawal', 'Cairo', sans-serif;
  color: #0f172a;
}

.ministerial-sheet {
  background: #ffffff;
  margin: 0 auto 22px auto;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.1);
  border-radius: 4px;
  padding: 10px;
}

.ministerial-sheet.is-last-sheet {
  margin-bottom: 0;
}

.sheet-a5-landscape {
  width: 210mm;
  max-width: 100%;
  min-height: 145mm;
  display: flex;
  flex-direction: column;
}

.sheet-a4-portrait {
  width: 210mm;
  max-width: 100%;
  min-height: 282mm;
  display: flex;
  flex-direction: column;
}

.sheet-a4-landscape {
  width: 285mm;
  max-width: 100%;
  min-height: 196mm;
  display: flex;
  flex-direction: column;
}

.sheet-double-frame {
  flex: 1;
  display: flex;
  flex-direction: column;
  border: 2px solid #0f172a;
  outline: 1px solid #64748b;
  outline-offset: -5px;
  padding: 14px 18px;
  background: #ffffff;
}

/* Proportional breathing room on tall A4 Portrait */
.sheet-a4-portrait .sheet-double-frame {
  padding: 20px 24px;
}

.sheet-a4-portrait .ministerial-spec-table {
  font-size: 13.5px;
  margin-bottom: 16px;
}

.sheet-a4-portrait .ministerial-spec-table th,
.sheet-a4-portrait .ministerial-spec-table td {
  padding: 10px 12px;
}

.sheet-a4-portrait .models-summary-box {
  margin-bottom: 18px;
}

.sheet-a4-portrait .models-pills-wrap {
  padding: 12px 14px;
  gap: 8px;
}

.sheet-a4-portrait .signatures-grid {
  margin-top: auto;
  padding-top: 16px;
}

.sheet-a4-portrait .sign-cell {
  min-height: 82px;
  padding: 10px 12px;
}

.sheet-a4-portrait .separator-hero-box {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 40px 28px;
}

.sheet-a5-landscape .separator-hero-box {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.sheet-a5-landscape .signatures-grid,
.sheet-a4-landscape .signatures-grid {
  margin-top: auto;
}

/* 1. Official 3-Column Yemeni Ministry Header (Tight Right Edge, Balanced Center, Clean Left) */
.ministry-header-grid {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 16px;
  border-bottom: 3px double #0f172a;
  padding-bottom: 10px;
  margin-bottom: 12px;
}

.ministry-header-grid.is-separator-hdr {
  grid-template-columns: 1fr auto 1fr;
}

.hdr-right-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-self: start;
  text-align: center;
  line-height: 1.38;
  min-width: 175px;
}

.yemen-calligraphy {
  height: 32px;
  width: auto;
  max-width: 170px;
  object-fit: contain;
  margin-bottom: 3px;
}

.gov-line-main {
  font-family: 'MinistryArabic', 'Traditional Arabic', serif;
  font-size: 14.5px;
  font-weight: 700;
  color: #0f172a;
  white-space: nowrap;
}

.gov-line-sub {
  font-family: 'MinistryArabic', 'Traditional Arabic', serif;
  font-size: 13px;
  font-weight: 700;
  color: #1e293b;
  white-space: nowrap;
}

.hdr-center-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  line-height: 1.35;
}

.republic-eagle {
  height: 54px;
  width: auto;
  object-fit: contain;
  margin-bottom: 3px;
}

.republic-eagle.is-hero-eagle {
  height: 68px;
  margin-bottom: 0;
}

.official-doc-heading {
  font-family: 'MinistryArabic', 'Traditional Arabic', serif;
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: 0.1px;
  margin-top: 1px;
}

.doc-exam-title {
  font-family: 'MinistryArabic', 'Traditional Arabic', serif;
  font-size: 14.5px;
  font-weight: 700;
  color: #1e293b;
  margin-top: 2px;
}

.doc-exam-sub {
  font-family: 'MinistryArabic', 'Traditional Arabic', serif;
  font-size: 12.5px;
  font-weight: 700;
  color: #475569;
  margin-top: 1px;
}

.reprint-stamp {
  margin-top: 4px;
  border: 1.5px solid #b91c1c;
  color: #b91c1c;
  background: #fef2f2;
  padding: 1px 10px;
  border-radius: 3px;
  font-size: 11px;
  font-weight: 900;
}

/* Left Column: Clean Direct QR Code OR Separator Metadata Block */
.hdr-left-col {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  justify-self: end;
}

.hdr-left-col.is-text-block {
  flex-direction: column;
  align-items: center;
  text-align: center;
  line-height: 1.4;
}

.sep-hdr-doc-title {
  font-family: 'MinistryArabic', 'Traditional Arabic', serif;
  font-size: 14.5px;
  font-weight: 700;
  color: #0f172a;
}

.sep-hdr-exam {
  font-family: 'MinistryArabic', 'Traditional Arabic', serif;
  font-size: 13.5px;
  font-weight: 700;
  color: #1e293b;
}

.sep-hdr-sub {
  font-family: 'MinistryArabic', 'Traditional Arabic', serif;
  font-size: 12px;
  font-weight: 700;
  color: #475569;
}

.sep-hdr-meta {
  font-size: 11px;
  font-weight: 800;
  color: #0f172a;
  margin-top: 2px;
}

.qr-clean-stack {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.clean-qr-img {
  width: 82px;
  height: 82px;
  display: block;
}

.qr-caption {
  font-size: 10.5px;
  font-weight: 800;
  color: #0f172a;
  margin-top: 3px;
  letter-spacing: 0.3px;
}

.sep-center-badge-num {
  font-size: 26px;
  font-weight: 900;
  color: #0f172a;
  line-height: 1.1;
}

/* 2. Specification Table */
.ministerial-spec-table {
  width: 100%;
  border-collapse: collapse;
  margin-bottom: 10px;
  font-size: 12.5px;
}

.ministerial-spec-table th,
.ministerial-spec-table td {
  border: 1px solid #334155;
  padding: 6px 10px;
  text-align: right;
  vertical-align: middle;
}

.ministerial-spec-table th {
  background: #f1f5f9;
  font-weight: 800;
  color: #1e293b;
  width: 16%;
  white-space: nowrap;
}

.ministerial-spec-table td {
  font-weight: 700;
  color: #0f172a;
}

.highlight-num {
  font-size: 16px;
  font-weight: 900;
  color: #0f172a;
}

.num-md {
  font-size: 14px;
  font-weight: 900;
}

.code-inline {
  color: #334155;
  font-size: 12px;
  margin-right: 4px;
}

.sep-bar {
  color: #94a3b8;
  margin: 0 6px;
}

/* 3. Models Distribution Box */
.models-summary-box {
  border: 1px solid #334155;
  border-radius: 3px;
  overflow: hidden;
  margin-bottom: 11px;
}

.models-summary-hdr {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #f1f5f9;
  border-bottom: 1px solid #cbd5e1;
  padding: 4px 10px;
  font-size: 11.5px;
  font-weight: 800;
  color: #1e293b;
}

.models-count-tag {
  font-size: 11px;
  color: #0f172a;
}

.models-pills-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  padding: 7px 10px;
}

.model-chip-box {
  border: 1px solid #64748b;
  background: #f8fafc;
  padding: 1px 7px;
  border-radius: 3px;
  font-size: 11px;
  font-weight: 700;
  color: #0f172a;
}

/* 4. Custody Signatures */
.signatures-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.sign-cell {
  border: 1px solid #334155;
  border-radius: 3px;
  padding: 7px 10px;
  text-align: center;
  min-height: 58px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.sign-title {
  font-size: 11.5px;
  font-weight: 900;
  color: #0f172a;
  background: #f8fafc;
  border-bottom: 1px dashed #cbd5e1;
  padding-bottom: 3px;
  margin-bottom: 14px;
}

.sign-line {
  font-size: 11px;
  font-weight: 700;
  color: #334155;
}

/* ═══ SEPARATOR SHEET HERO ═══ */
.separator-hero-box {
  border: 1.5px dashed #475569;
  background: #f8fafc;
  border-radius: 6px;
  padding: 22px 20px;
  text-align: center;
}

.sep-kicker {
  font-size: 12px;
  font-weight: 800;
  color: #475569;
  margin-bottom: 10px;
}

.sep-center-name {
  font-size: 24px;
  font-weight: 900;
  color: #0f172a;
  margin-bottom: 8px;
}

.sep-center-code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  color: #334155;
}

.sep-geo-line {
  font-size: 14.5px;
  color: #1e293b;
  margin-bottom: 6px;
}

.sep-dot {
  margin: 0 8px;
  color: #94a3b8;
}

.sep-exam-line {
  font-size: 13px;
  font-weight: 700;
  color: #475569;
  margin-bottom: 16px;
}

.sep-stats-strip {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  max-width: 580px;
  margin: 0 auto;
}

.sep-stat-cell {
  background: #ffffff;
  border: 1px solid #334155;
  border-radius: 4px;
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sep-stat-lbl {
  font-size: 11px;
  font-weight: 700;
  color: #475569;
}

.sep-stat-val {
  font-size: 15px;
  font-weight: 900;
  color: #0f172a;
}

/* ═══ CENTER DELIVERY MANIFEST TABLE ═══ */
.manifest-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}

.manifest-table th,
.manifest-table td {
  border: 1px solid #334155;
  padding: 6px 8px;
  vertical-align: middle;
}

.manifest-table thead th {
  background: #e2e8f0;
  color: #0f172a;
  font-weight: 900;
  text-align: center;
  white-space: nowrap;
}

.manifest-table tbody tr:nth-child(even) {
  background: #f8fafc;
}

.manifest-totals-row td {
  background: #e2e8f0 !important;
  font-size: 12.5px;
  border-top: 2px solid #0f172a;
}

.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
