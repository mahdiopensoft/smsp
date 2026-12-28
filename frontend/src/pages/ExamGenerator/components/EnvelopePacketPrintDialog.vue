<template>
  <CustomDialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    width="95vw"
    height="92vh"
    :title="dialogTitle"
    :subTitle="dialogSubtitle"
    :showClose="true"
  >
    <div v-if="envelope" class="packet-dialog-shell">
      <!-- Top Control & Confirmation Strip (Clean Grouped Toolbar) -->
      <div class="d-print-none packet-toolbar rounded-xl border border-slate-200 bg-white pa-3 px-4 mb-3">
        <div class="d-flex align-center justify-space-between flex-wrap gap-3">
          <!-- Right Group: Track Switcher + Envelope Info -->
          <div class="d-flex align-center gap-3 flex-wrap">
            <div class="packet-mode-switch pa-1 rounded-xl">
              <button
                type="button"
                class="packet-mode-btn"
                :class="{ 'is-active': activePacketType === 'questions' }"
                @click="switchPacketType('questions')"
              >
                <v-icon size="15">mdi-file-document-outline</v-icon>
                أوراق الأسئلة
                <v-icon v-if="envelope.questions_printed" size="14" color="success">mdi-check-circle</v-icon>
              </button>
              <button
                type="button"
                class="packet-mode-btn"
                :class="{ 'is-active': activePacketType === 'omr_sheets' }"
                @click="switchPacketType('omr_sheets')"
              >
                <v-icon size="15">mdi-checkbox-marked-circle-outline</v-icon>
                أوراق التظليل (OMR)
                <v-icon v-if="envelope.omr_printed" size="14" color="success">mdi-check-circle</v-icon>
              </button>
            </div>

            <div class="packet-meta-pill">
              <span class="font-mono font-weight-bold text-primary">{{ students.length }} ورقة</span>
              <span class="meta-dot">•</span>
              <span>{{ effectiveOrder === 'descending' ? 'ترتيب عكسي (Face-Up)' : 'ترتيب تصاعدي (Face-Down)' }}</span>
            </div>
          </div>

          <!-- Left Group: Organized Functional Groups (Layout + Options | Export + Print | Confirm) -->
          <div class="d-flex align-center gap-2 flex-wrap">
            <!-- Group 1: Paper Size + Pack Options Menu -->
            <div class="toolbar-cluster">
              <div v-if="activePacketType === 'questions'" class="packet-mode-switch pa-1 rounded-lg">
                <button
                  type="button"
                  class="packet-mode-btn is-compact"
                  :class="{ 'is-active': questionLayout === 'a3' }"
                  @click="questionLayout = 'a3'"
                >
                  A3 وزاري
                </button>
                <button
                  type="button"
                  class="packet-mode-btn is-compact"
                  :class="{ 'is-active': questionLayout === 'a4' }"
                  @click="questionLayout = 'a4'"
                >
                  A4 صفحتان
                </button>
              </div>

              <div v-else class="packet-mode-switch pa-1 rounded-lg">
                <button
                  type="button"
                  class="packet-mode-btn is-compact"
                  :class="{ 'is-active': omrLayout === 'compact_a5' }"
                  @click="omrLayout = 'compact_a5'"
                >
                  A5 عرضي
                </button>
                <button
                  type="button"
                  class="packet-mode-btn is-compact"
                  :class="{ 'is-active': omrLayout === 'full_a4' }"
                  @click="omrLayout = 'full_a4'"
                >
                  A4 عرضي
                </button>
              </div>

              <v-menu
                v-model="optionsMenuOpen"
                :close-on-content-click="false"
                location="bottom end"
                offset="6"
              >
                <template #activator="{ props: menuProps }">
                  <v-btn
                    v-bind="menuProps"
                    variant="tonal"
                    color="secondary"
                    density="comfortable"
                    rounded="lg"
                    prepend-icon="mdi-tune-variant"
                    append-icon="mdi-chevron-down"
                    class="font-weight-bold toolbar-uniform-btn"
                  >
                    خيارات الحزمة
                  </v-btn>
                </template>
                <v-card rounded="xl" elevation="10" class="border pa-4" min-width="290">
                  <div class="d-flex align-center gap-2 mb-3 pb-2 border-b">
                    <v-icon size="18" color="primary">mdi-tune-variant</v-icon>
                    <span class="text-subtitle-2 font-weight-black">خيارات تجهيز الحزمة</span>
                  </div>
                  <div class="d-flex flex-column gap-3">
                    <div>
                      <div class="text-caption font-weight-bold text-medium-emphasis mb-1">موضع تقرير المظروف</div>
                      <v-select
                        v-model="reportPlacement"
                        :items="reportPlacementOptions"
                        item-title="title"
                        item-value="value"
                        density="compact"
                        variant="outlined"
                        hide-details
                      />
                    </div>
                    <div>
                      <div class="text-caption font-weight-bold text-medium-emphasis mb-1">عدد الأوراق في ملف PDF</div>
                      <v-select
                        v-model="pdfBatchCount"
                        :items="pdfBatchCountOptions"
                        item-title="title"
                        item-value="value"
                        density="compact"
                        variant="outlined"
                        hide-details
                      />
                    </div>
                  </div>
                </v-card>
              </v-menu>
            </div>

            <div class="toolbar-divider"></div>

            <!-- Group 2: Export PDF & Print Actions -->
            <div class="toolbar-cluster">
              <custom-btn
                type="show"
                :label="exportingBatchPdf ? (printPhaseText || `تجهيز PDF (${pdfProgressText})...`) : `تنزيل PDF (${effectivePdfCount})`"
                icon="mdi-file-pdf-box"
                color="secondary"
                variant="outlined"
                class="font-weight-bold"
                :loading="exportingBatchPdf"
                :disabled="loading || !students.length || printingAll"
                :click="exportEnvelopeBatchPdf"
              />
              <custom-btn
                type="add"
                :label="printingAll ? (printPhaseText || 'جاري التجهيز...') : `طباعة الحزمة (${students.length} ورقة)`"
                icon="mdi-printer-outline"
                color="primary"
                class="font-weight-bold"
                :loading="printingAll"
                :disabled="loading || !students.length || exportingBatchPdf"
                :click="printEntireEnvelopePacket"
              />
              <custom-btn
                type="show"
                label="إرسال مباشر للطابعة"
                icon="mdi-printer-wireless"
                :disabled="loading || !students.length || printingAll || exportingBatchPdf"
                :click="() => $emit('open-direct-print', { envelope, track: activePacketType })"
              />
              <v-chip
                v-if="(printingAll || exportingBatchPdf) && printPhaseText"
                size="small"
                color="primary"
                variant="tonal"
                class="font-weight-medium"
                prepend-icon="mdi-progress-clock"
              >
                {{ printPhaseText }}
              </v-chip>
            </div>

            <div class="toolbar-divider"></div>

            <!-- Group 3: Track Print Confirmation -->
            <custom-btn
              type="show"
              :label="isCurrentTrackConfirmed ? 'تم التوثيق ✓' : confirmTrackLabel"
              :icon="isCurrentTrackConfirmed ? 'mdi-check-decagram' : 'mdi-check-circle-outline'"
              :color="isCurrentTrackConfirmed ? 'success' : 'primary'"
              :variant="isCurrentTrackConfirmed ? 'tonal' : 'outlined'"
              class="font-weight-bold"
              :loading="confirmingTrack"
              :disabled="loading || !students.length"
              :click="confirmCurrentTrackPrinted"
            />
          </div>
        </div>

        <!-- Post-Print Explicit Confirmation Alert -->
        <v-alert
          v-if="awaitingConfirmation && !isCurrentTrackConfirmed"
          type="warning"
          variant="tonal"
          density="compact"
          class="rounded-xl mt-3"
          icon="mdi-printer-check"
        >
          <div class="d-flex align-center justify-space-between flex-wrap gap-2">
            <div class="text-caption font-weight-bold">
              أُرسل أمر الطباعة للـ {{ students.length }} ورقة ({{ envelope.seat_from }} ← {{ envelope.seat_to }}).
              تحقّق من خروج الأوراق سليمة من الطابعة ثم اضغط <strong>«{{ confirmTrackLabel }}»</strong> للتوثيق في قاعدة البيانات.
            </div>
            <div class="d-flex align-center gap-2">
              <custom-btn
                type="add"
                :label="confirmTrackLabel"
                icon="mdi-check"
                color="success"
                class="font-weight-bold"
                :loading="confirmingTrack"
                :click="confirmCurrentTrackPrinted"
              />
              <custom-btn
                type="show"
                label="تسجيل تالف / إعادة طباعة"
                icon="mdi-printer-alert"
                variant="outlined"
                color="warning"
                :click="() => $emit('request-reprint', envelope)"
              />
            </div>
          </div>
        </v-alert>
      </div>

      <!-- Loading State -->
      <div v-if="loading" class="text-center py-12 rounded-2xl border bg-white">
        <v-progress-circular indeterminate color="primary" size="46" class="mb-3" />
        <div class="text-subtitle-2 font-weight-bold">
          جاري تحميل طلاب المظروف ({{ envelope.students_count }} طالب) ونماذجهم الفعلية...
        </div>
        <div v-if="versionsLoadProgress" class="text-caption text-medium-emphasis mt-1">
          {{ versionsLoadProgress }}
        </div>
      </div>

      <!-- Empty State -->
      <div v-else-if="!students.length" class="text-center py-12 rounded-2xl border bg-white text-medium-emphasis">
        <v-icon size="46" class="mb-2">mdi-account-off-outline</v-icon>
        <div class="font-weight-bold">لا يوجد طلاب مرتبطون بهذا المظروف.</div>
      </div>

      <!-- Packet Preview & Full Print Host -->
      <div v-else>
        <!-- Preview Pagination Bar (Hidden during print) -->
        <div
          v-if="!renderingAllForPrint && totalPages > 1"
          class="d-print-none d-flex align-center justify-space-between flex-wrap gap-2 mb-3 px-2"
        >
          <span class="text-caption font-weight-bold text-medium-emphasis">
            عرض المعاينة: الأوراق {{ pageStartIndex + 1 }} – {{ Math.min(pageStartIndex + perPage, students.length) }} من إجمالي {{ students.length }} ورقة
            (زر «طباعة الحزمة» يطبع جميع الـ {{ students.length }} ورقة دفعة واحدة)
          </span>
          <v-pagination
            v-model="currentPage"
            :length="totalPages"
            total-visible="7"
            density="compact"
            rounded="lg"
            active-color="primary"
          />
        </div>

        <!-- Scrollable Preview Wrapper (Never Clipped During Print) -->
        <div class="packet-sheets-scroller">
          <div ref="printContainerRef" class="packet-print-inner">
            <!-- OPTIONAL START-OF-ENVELOPE REPORT SHEET (Full-Page Official Ministry Report matching exact sheet size) -->
            <div v-if="showReportAtStart" class="packet-sheet-page packet-report-sheet">
              <div class="env-rep-card yemeni-official-question-paper" dir="rtl">
                <div class="env-rep-hdr-grid">
                  <div class="env-rep-hdr-right">
                    <img src="/yemen_calligraphy.svg" alt="الجمهورية اليمنية" class="env-rep-calligraphy" />
                    <div class="env-rep-gov">{{ ministryName }}</div>
                    <div class="env-rep-sub">اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية</div>
                  </div>
                  <div class="env-rep-hdr-center">
                    <img src="/yemen_eagle_official.png" alt="شعار الجمهورية اليمنية" class="env-rep-eagle" />
                  </div>
                  <div class="env-rep-hdr-left">
                    <div class="env-rep-badge">
                      {{ activePacketType === 'questions' ? 'تقرير بداية مظروف — أوراق الأسئلة' : 'تقرير بداية مظروف — أوراق الإجابة (OMR)' }}
                    </div>
                    <div class="env-rep-meta font-mono">رمز المظروف: {{ envelope.envelope_code }}</div>
                    <div class="env-rep-meta">تاريخ الطباعة: {{ printTimestamp }}</div>
                  </div>
                </div>

                <div class="env-rep-stage-bar">
                  {{ stageTitle }} — {{ subjectName }} {{ examYear ? `(${examYear})` : '' }}
                </div>

                <table class="env-rep-tbl">
                  <tbody>
                    <tr>
                      <th>المحافظة</th>
                      <td>{{ envelope.governorateName || '—' }}</td>
                      <th>المديرية</th>
                      <td>{{ envelope.directorateName || '—' }}</td>
                      <th>رقم المظروف</th>
                      <td class="env-rep-big font-mono">{{ envelope.envelope_number }}</td>
                    </tr>
                    <tr>
                      <th>المركز الامتحاني</th>
                      <td colspan="3" class="env-rep-bold">{{ envelope.examCenterName || '—' }}</td>
                      <th>رمز المركز</th>
                      <td class="env-rep-big font-mono">{{ envelope.examCenterCode || '—' }}</td>
                    </tr>
                    <tr>
                      <th>من رقم جلوس</th>
                      <td class="env-rep-big font-mono">{{ envelope.seat_from }}</td>
                      <th>إلى رقم جلوس</th>
                      <td class="env-rep-big font-mono">{{ envelope.seat_to }}</td>
                      <th>إجمالي الأوراق</th>
                      <td class="env-rep-huge font-mono">{{ envelope.total_sheets }}</td>
                    </tr>
                    <tr>
                      <th>من رقم تسلسلي</th>
                      <td class="font-mono env-rep-bold">{{ envelope.serial_from }}</td>
                      <th>إلى رقم تسلسلي</th>
                      <td class="font-mono env-rep-bold">{{ envelope.serial_to }}</td>
                      <th>تفصيل الأوراق</th>
                      <td class="font-mono">أساسي: {{ envelope.students_count }} | احتياط: {{ envelope.reserve_count }}</td>
                    </tr>
                    <tr>
                      <th>ترتيب الطباعة</th>
                      <td colspan="2">{{ effectiveOrder === 'descending' ? 'عكسي (نهاية المظروف ← 1)' : 'تصاعدي (1 ← نهاية المظروف)' }}</td>
                      <th>مقاس الورق</th>
                      <td colspan="2" class="font-mono">{{ activePacketType === 'questions' ? (questionLayout === 'a3' ? 'A3 أفقي (عمودين)' : 'A4 عمودي') : (omrLayout === 'full_a4' ? 'A4 أفقي' : 'A5 أفقي') }}</td>
                    </tr>
                    <tr v-if="activePacketType === 'questions'">
                      <th>توزيع النماذج</th>
                      <td colspan="5" class="font-mono env-rep-models">{{ envelopeModelsSummaryText }}</td>
                    </tr>
                  </tbody>
                </table>

                <table v-if="activePacketType === 'questions'" class="env-rep-sign-tbl">
                  <thead>
                    <tr>
                      <th>مسؤول الطباعة السرية</th>
                      <th>المراجع والفاحص</th>
                      <th>مسؤول التغليف والفرز</th>
                      <th>ختم المطبعة السرية</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                      <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                      <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                      <td class="env-rep-stamp-cell"></td>
                    </tr>
                  </tbody>
                </table>
                <table v-else class="env-rep-sign-tbl">
                  <thead>
                    <tr>
                      <th>ترتيب وسلسلة</th>
                      <th>فحص ومقابلة</th>
                      <th>إدخال آلي (التصحيح)</th>
                      <th>ختم المطبعة السرية</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                      <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                      <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                      <td class="env-rep-stamp-cell"></td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div
              v-for="(st, idx) in renderedStudents"
              :key="`${activePacketType}-${st.id}-${idx}`"
              class="packet-sheet-page"
            >
            <!-- Non-printable Student Strip Header in Preview -->
            <div class="d-print-none student-preview-strip d-flex align-center justify-space-between flex-wrap ga-3 px-4 py-2 mb-2 rounded-lg">
              <div class="d-flex align-center flex-wrap ga-2">
                <v-chip size="small" color="primary" variant="flat" class="font-mono font-weight-medium flex-shrink-0 px-3">#{{ st.envelope_serial }}</v-chip>
                <span class="student-strip-name">{{ st.studentName }}</span>
                <span class="text-medium-emphasis">•</span>
                <span class="student-strip-meta">جلوس: <strong class="font-mono text-primary">{{ st.seatNumber }}</strong></span>
                <span v-if="st.secretNumber" class="student-strip-meta"><span class="text-medium-emphasis me-2">•</span>سري: <strong class="font-mono">{{ st.secretNumber }}</strong></span>
                <v-chip size="small" color="info" variant="tonal" class="font-mono font-weight-medium flex-shrink-0 ms-1">نموذج {{ st.versionCode }}</v-chip>
              </div>
              <span class="student-strip-location d-flex align-center ga-1"><v-icon size="15" color="primary">mdi-office-building-outline</v-icon>{{ st.committeeName }} — {{ st.schoolName }}</span>
            </div>

            <!-- STREAM A: REAL OFFICIAL YEMENI MINISTRY OMR SHEET (A5 / A4) -->
            <div v-if="activePacketType === 'omr_sheets'" class="omr-sheet-frame mx-auto bg-white" :class="omrLayout === 'full_a4' ? 'omr-frame-a4' : ''">
              <YemeniMinistrySheet
                :layout-mode="omrLayout"
                :student-name="st.studentName"
                :seat-number="st.seatNumber"
                :serial-number="st.secretNumber || st.versionCode"
                :model-code="st.versionCode"
                :exam-subject="subjectName"
                :subject-code="subjectCode"
                :exam-stage-title="stageTitle"
                :exam-year="examYear"
                :center-name="st.examCenterName"
                :center-code="st.examCenterCode"
                :envelope-no="st.envelopeNumber"
                :governorate="st.governorateName"
                :directorate="st.directorateName"
                :emblem-type="emblemType"
                :ministry-name="ministryName"
                :barcode-value="st.barcodeValue"
                :qr-value="st.qrValue"
                :total-questions="getVersionQuestionsCount(st.versionId)"
                :sections="getVersionOmrSections(st.versionId)"
                :interactive="false"
              />
            </div>

            <!-- STREAM B: REAL OFFICIAL YEMENI MINISTRY QUESTION PAPER (A3 / A4) -->
            <div v-else class="question-paper-frame mx-auto bg-white">
              <YemeniOfficialQuestionPaper
                :exam-title="exam?.title || ''"
                :exam-subject="subjectName"
                :stage-title="stageTitle"
                :exam-year="examYear"
                :governorate="st.governorateName"
                :directorate="st.directorateName"
                :center-name="st.examCenterName"
                :center-code="st.examCenterCode"
                :envelope-no="st.envelopeNumber"
                :student-name="st.studentName"
                :seat-number="st.seatNumber"
                :secret-number="st.secretNumber"
                :student-photo="st.studentPhoto || ''"
                :model-code="st.versionCode"
                :reference-code="st.versionCode"
                :total-score="getVersionTotalMarks(st.versionId)"
                :questions="getVersionQuestions(st.versionId)"
                :default-layout="questionLayout"
                :is-blank-mode="false"
                :hide-toolbar="true"
                :show-student-bar="true"
              />
            </div>
          </div>

          <!-- OPTIONAL END-OF-ENVELOPE REPORT SHEET (Full-Page Official Ministry Report matching exact sheet size) -->
          <div v-if="showReportAtEnd" class="packet-sheet-page packet-report-sheet">
            <div class="env-rep-card yemeni-official-question-paper" dir="rtl">
              <div class="env-rep-hdr-grid">
                <div class="env-rep-hdr-right">
                  <img src="/yemen_calligraphy.svg" alt="الجمهورية اليمنية" class="env-rep-calligraphy" />
                  <div class="env-rep-gov">{{ ministryName }}</div>
                  <div class="env-rep-sub">اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية</div>
                </div>
                <div class="env-rep-hdr-center">
                  <img src="/yemen_eagle_official.png" alt="شعار الجمهورية اليمنية" class="env-rep-eagle" />
                </div>
                <div class="env-rep-hdr-left">
                  <div class="env-rep-badge">
                    {{ activePacketType === 'questions' ? 'تقرير نهاية مظروف — أوراق الأسئلة' : 'تقرير نهاية مظروف — أوراق الإجابة (OMR)' }}
                  </div>
                  <div class="env-rep-meta font-mono">رمز المظروف: {{ envelope.envelope_code }}</div>
                  <div class="env-rep-meta">تاريخ الطباعة: {{ printTimestamp }}</div>
                </div>
              </div>

              <div class="env-rep-stage-bar">
                {{ stageTitle }} — {{ subjectName }} {{ examYear ? `(${examYear})` : '' }}
              </div>

              <table class="env-rep-tbl">
                <tbody>
                  <tr>
                    <th>المحافظة</th>
                    <td>{{ envelope.governorateName || '—' }}</td>
                    <th>المديرية</th>
                    <td>{{ envelope.directorateName || '—' }}</td>
                    <th>رقم المظروف</th>
                    <td class="env-rep-big font-mono">{{ envelope.envelope_number }}</td>
                  </tr>
                  <tr>
                    <th>المركز الامتحاني</th>
                    <td colspan="3" class="env-rep-bold">{{ envelope.examCenterName || '—' }}</td>
                    <th>رمز المركز</th>
                    <td class="env-rep-big font-mono">{{ envelope.examCenterCode || '—' }}</td>
                  </tr>
                  <tr>
                    <th>من رقم جلوس</th>
                    <td class="env-rep-big font-mono">{{ envelope.seat_from }}</td>
                    <th>إلى رقم جلوس</th>
                    <td class="env-rep-big font-mono">{{ envelope.seat_to }}</td>
                    <th>إجمالي الأوراق</th>
                    <td class="env-rep-huge font-mono">{{ envelope.total_sheets }}</td>
                  </tr>
                  <tr>
                    <th>من رقم تسلسلي</th>
                    <td class="font-mono env-rep-bold">{{ envelope.serial_from }}</td>
                    <th>إلى رقم تسلسلي</th>
                    <td class="font-mono env-rep-bold">{{ envelope.serial_to }}</td>
                    <th>تفصيل الأوراق</th>
                    <td class="font-mono">أساسي: {{ envelope.students_count }} | احتياط: {{ envelope.reserve_count }}</td>
                  </tr>
                  <tr>
                    <th>ترتيب الطباعة</th>
                    <td colspan="2">{{ effectiveOrder === 'descending' ? 'عكسي (نهاية المظروف ← 1)' : 'تصاعدي (1 ← نهاية المظروف)' }}</td>
                    <th>مقاس الورق</th>
                    <td colspan="2" class="font-mono">{{ activePacketType === 'questions' ? (questionLayout === 'a3' ? 'A3 أفقي (عمودين)' : 'A4 عمودي') : (omrLayout === 'full_a4' ? 'A4 أفقي' : 'A5 أفقي') }}</td>
                  </tr>
                  <tr v-if="activePacketType === 'questions'">
                    <th>توزيع النماذج</th>
                    <td colspan="5" class="font-mono env-rep-models">{{ envelopeModelsSummaryText }}</td>
                  </tr>
                </tbody>
              </table>

              <table v-if="activePacketType === 'questions'" class="env-rep-sign-tbl">
                <thead>
                  <tr>
                    <th>مسؤول الطباعة السرية</th>
                    <th>المراجع والفاحص</th>
                    <th>مسؤول التغليف والفرز</th>
                    <th>ختم المطبعة السرية</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                    <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                    <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                    <td class="env-rep-stamp-cell"></td>
                  </tr>
                </tbody>
              </table>
              <table v-else class="env-rep-sign-tbl">
                <thead>
                  <tr>
                    <th>ترتيب وسلسلة</th>
                    <th>فحص ومقابلة</th>
                    <th>إدخال آلي (التصحيح)</th>
                    <th>ختم المطبعة السرية</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                    <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                    <td class="env-rep-sign-cell">الاسم:<br /><br />التوقيع:</td>
                    <td class="env-rep-stamp-cell"></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
          </div>
        </div>
      </div>
    </div>

    <template #actions>
      <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-2">
        <div class="d-flex align-center gap-2 text-caption text-medium-emphasis">
          <v-icon size="15" :color="envelope?.questions_printed ? 'success' : 'grey'">
            {{ envelope?.questions_printed ? 'mdi-check-circle' : 'mdi-circle-outline' }}
          </v-icon>
          <span>الأسئلة</span>
          <span>•</span>
          <v-icon size="15" :color="envelope?.omr_printed ? 'success' : 'grey'">
            {{ envelope?.omr_printed ? 'mdi-check-circle' : 'mdi-circle-outline' }}
          </v-icon>
          <span>OMR</span>
          <span>•</span>
          <v-icon size="15" :color="envelope?.label_printed ? 'success' : 'grey'">
            {{ envelope?.label_printed ? 'mdi-check-circle' : 'mdi-circle-outline' }}
          </v-icon>
          <span>الليبل</span>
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
import { ref, computed, watch, nextTick } from 'vue'
import { examsService } from '@/services/examsService'
import YemeniMinistrySheet from '@/components/omr_templates/YemeniMinistrySheet.vue'
import YemeniOfficialQuestionPaper from '@/components/omr_templates/YemeniOfficialQuestionPaper.vue'
import { saveAs } from 'file-saver'
import { buildOfficialQuestionPaperPrintCss } from '@/components/omr_templates/questionPaperPrintStyles'
import { nextAnimationFrames, waitForPrintReady } from '@/utils/waitForPrintReady'
import {
  assembleVdpTemplatesFromCache,
  buildOmrLayoutSignature,
  buildStudentRosterPayload,
  extractAndCacheVdpReps,
  planVdpStagingReps,
} from '@/utils/envelopeTemplateExport'
import { exportBatchQuestionPapersPdf, exportBatchSvgSheetsPdf } from '@/components/omr_templates/questionPaperExporter'
import { printElementInIframe } from '../utils/dialogPrintHelper'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  exam: { type: Object, required: true },
  envelope: { type: Object, default: null },
  packetType: { type: String, default: 'omr_sheets' }, // 'omr_sheets' | 'questions'
  sheetOrder: { type: String, default: 'ascending' },
  defaultQuestionLayout: { type: String, default: 'a3' },
  defaultOmrLayout: { type: String, default: 'compact_a5' },
})

const emit = defineEmits(['update:modelValue', 'track-confirmed', 'request-reprint', 'open-direct-print'])

const loading = ref(false)
const printingAll = ref(false)
const exportingBatchPdf = ref(false)
const pdfProgressText = ref('')
const pdfBatchCount = ref(5)
const reportPlacement = ref('end') // 'end' | 'start' | 'none'
const reportPlacementOptions = [
  { title: 'تقرير في النهاية', value: 'end' },
  { title: 'تقرير في البداية', value: 'start' },
  { title: 'بدون تقرير', value: 'none' },
]

const showReportAtStart = computed(() =>
  reportPlacement.value === 'start' && (renderingUniqueTemplates.value || renderingAllForPrint.value || currentPage.value === 1)
)
const showReportAtEnd = computed(() =>
  reportPlacement.value === 'end' && (renderingUniqueTemplates.value || renderingAllForPrint.value || currentPage.value === totalPages.value)
)
const printTimestamp = computed(() => {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}/${pad(d.getMonth() + 1)}/${pad(d.getDate())} — ${pad(d.getHours())}:${pad(d.getMinutes())}`
})

const envelopeModelsSummaryText = computed(() => {
  const ms = props.envelope?.models_summary || {}
  const entries = Object.entries(ms)
  return entries.length ? entries.map(([k, v]) => `${k}:${v}`).join('  |  ') : '—'
})
const pdfExportSliceLimit = ref(null)
const confirmingTrack = ref(false)
const renderingAllForPrint = ref(false)
const renderingUniqueTemplates = ref(false)
const stagingUniqueStudents = ref([])
const printPhaseText = ref('')
const awaitingConfirmation = ref(false)
const optionsMenuOpen = ref(false)
const versionsLoadProgress = ref('')

const activePacketType = ref(props.packetType || 'omr_sheets')
const questionLayout = ref(props.defaultQuestionLayout === 'a4' ? 'a4' : 'a3')
const omrLayout = ref(props.defaultOmrLayout === 'full_a4' ? 'full_a4' : 'compact_a5')
const effectiveOrder = ref(props.sheetOrder || 'ascending')
const students = ref([])
const versionQuestionsMap = ref({})
const versionMarksMap = ref({})
const currentPage = ref(1)
const printContainerRef = ref(null)

const perPage = computed(() => (activePacketType.value === 'omr_sheets' ? 6 : 3))
const totalPages = computed(() => Math.max(1, Math.ceil(students.value.length / perPage.value)))
const pageStartIndex = computed(() => (currentPage.value - 1) * perPage.value)

const pdfBatchCountOptions = computed(() => {
  const total = students.value.length || 0
  const base = [
    { title: '5 أوراق', value: 5 },
    { title: '10 أوراق', value: 10 },
    { title: '20 ورقة', value: 20 },
    { title: `الكل (${total})`, value: 0 },
  ]
  return base
})

const effectivePdfCount = computed(() => {
  const total = students.value.length
  if (!total) return 0
  if (!pdfBatchCount.value || pdfBatchCount.value <= 0) return total
  return Math.min(total, pdfBatchCount.value)
})

const uniqueVersionStudents = computed(() => {
  const seen = new Set()
  const out = []
  for (const st of students.value) {
    const vid = String(st.versionId || '')
    if (!vid || seen.has(vid)) continue
    seen.add(vid)
    out.push(st)
  }
  return out
})

const renderedStudents = computed(() => {
  if (renderingUniqueTemplates.value) {
    return stagingUniqueStudents.value
  }
  if (pdfExportSliceLimit.value !== null) {
    return students.value.slice(0, pdfExportSliceLimit.value)
  }
  if (renderingAllForPrint.value) return students.value
  return students.value.slice(pageStartIndex.value, pageStartIndex.value + perPage.value)
})

const dialogTitle = computed(() => {
  const code = props.envelope?.envelope_code || ''
  return activePacketType.value === 'questions'
    ? `طباعة حزمة أوراق الأسئلة للمظروف — ${code}`
    : `طباعة حزمة أوراق التظليل (OMR) للمظروف — ${code}`
})

const dialogSubtitle = computed(() => {
  const e = props.envelope
  if (!e) return ''
  return `${e.examCenterName || ''} (${e.examCenterCode || ''}) • نطاق الجلوس: ${e.seat_from} ← ${e.seat_to} • ${e.students_count} طالب`
})

const isCurrentTrackConfirmed = computed(() => {
  if (!props.envelope) return false
  return activePacketType.value === 'questions'
    ? Boolean(props.envelope.questions_printed)
    : Boolean(props.envelope.omr_printed)
})

const confirmTrackLabel = computed(() =>
  activePacketType.value === 'questions'
    ? 'تأكيد خروج أوراق الأسئلة سليمة'
    : 'تأكيد خروج أوراق OMR سليمة'
)

const subjectName = computed(() => props.exam?.subjectName || props.exam?.subject_name || 'المادة الدراسية')
const subjectCode = computed(() => String(props.exam?.subject_id || (typeof props.exam?.subject === 'object' ? props.exam?.subject?.id : props.exam?.subject) || '1'))
const stageTitle = computed(() => {
  const e = props.exam || {}
  const track = String(e.classTrackName || e.class_track_name || e.level_name || '').trim()
  const stage = String(e.stage_name || e.stageName || '').trim()
  if (track.includes('التاسع') || stage.includes('أساس') || stage.includes('اساس')) {
    return track ? `اختبار الشهادة الأساسية (${track})` : 'اختبار الشهادة الأساسية'
  }
  if (track.includes('ثانوي') || track.includes('علمي') || track.includes('أدبي') || stage.includes('ثانوي')) {
    return track ? `اختبار الشهادة الثانوية العامة (${track})` : 'اختبار الشهادة الثانوية العامة'
  }
  if (stage && track) return `اختبار ${stage} (${track})`
  if (track) return `اختبار ${track}`
  if (stage) return `اختبار ${stage}`
  return e.title || 'اختبار الشهادة العامة'
})
const examYear = computed(() => {
  const y = props.exam?.yearName || props.exam?.year_name || ''
  return y && y !== '-' ? String(y) : ''
})
const emblemType = computed(() => {
  const inst = props.exam?.institution_type || 'school'
  if (inst === 'university') return 'university_seal'
  if (inst === 'institute') return 'institute_seal'
  return 'republic_eagle'
})
const ministryName = computed(() => {
  const inst = props.exam?.institution_type || 'school'
  if (inst === 'university') return 'وزارة التعليم العالي والبحث العلمي'
  if (inst === 'institute') return 'وزارة التعليم الفني والتدريب المهني'
  return 'وزارة التربية والتعليم والبحث العلمي'
})

const isTrueFalseQuestion = (q) => {
  const t = String(q?.questionType || q?.question_type || q?.type || '').toLowerCase()
  if (t.includes('true') || t.includes('false') || t.includes('صح') || t.includes('خطأ') || t === 'tf') return true
  const opts = Array.isArray(q?.options) ? q.options : []
  return opts.length === 2 && opts.some(o => ['صح', 'صواب', 'true'].includes(String(o.text || '').trim().toLowerCase()))
}

const isNonOmrQuestion = (q) => {
  const t = String(q?.questionType || q?.question_type || '').toLowerCase().trim()
  return (
    t.includes('essay') ||
    t.includes('short') ||
    t.includes('fill') ||
    t.includes('match') ||
    t.includes('مقالي') ||
    t.includes('إنشائي') ||
    t.includes('انشائي') ||
    t.includes('إجابة قصيرة') ||
    t.includes('اجابة قصيرة') ||
    t.includes('أكمل') ||
    t.includes('توصيل') ||
    t.includes('كتابي') ||
    t.includes('شفوي')
  )
}

const getVersionQuestions = (versionId) => versionQuestionsMap.value[versionId] || []
const getVersionOmrQuestions = (versionId) => getVersionQuestions(versionId).filter((q) => !isNonOmrQuestion(q))
const getVersionQuestionsCount = (versionId) => {
  const omrQs = getVersionOmrQuestions(versionId)
  if (omrQs.length > 0) return omrQs.length
  return getVersionQuestions(versionId).length || props.exam?.questions_count || 50
}
const getVersionTotalMarks = (versionId) => versionMarksMap.value[versionId] || props.exam?.total_marks || 100

const getVersionOmrSections = (versionId) => {
  const qs = getVersionOmrQuestions(versionId)
  if (!qs.length) {
    const total = getVersionQuestionsCount(versionId)
    return total <= 20
      ? [{ id: 'sec1', title: 'أسئلة الاختيار من متعدد', type: 'mcq', from_q: 1, to_q: total, choices: ['1', '2', '3', '4'], mark: 1 }]
      : [
          { id: 'sec1', title: 'القسم الأول: أسئلة الصواب والخطأ', type: 'true_false', from_q: 1, to_q: 20, choices: ['صح', 'خطأ'], mark: 1 },
          { id: 'sec2', title: 'القسم الثاني: أسئلة الاختيار من متعدد', type: 'mcq', from_q: 21, to_q: total, choices: ['1', '2', '3', '4'], mark: 2 },
        ]
  }
  const sorted = [...qs].sort((a, b) => Number(a.orderIndex || 0) - Number(b.orderIndex || 0))
  const groups = []
  sorted.forEach((q, idx) => {
    const qNum = idx + 1
    const qType = isTrueFalseQuestion(q) ? 'true_false' : 'mcq'
    const mark = parseFloat(q.assignedMark || q.defaultMark || q.mark) || 1
    const last = groups[groups.length - 1]
    if (last && last.type === qType) {
      last.to_q = qNum
      last.marksSum += mark
      last.count += 1
    } else {
      groups.push({ type: qType, from_q: qNum, to_q: qNum, marksSum: mark, count: 1 })
    }
  })
  return groups.map((g, i) => ({
    id: `sec_${i + 1}`,
    title: g.type === 'true_false' ? 'أسئلة الصواب والخطأ' : 'أسئلة الاختيار من متعدد',
    type: g.type,
    from_q: g.from_q,
    to_q: g.to_q,
    choices: g.type === 'true_false' ? ['صح', 'خطأ'] : ['1', '2', '3', '4'],
    mark: Math.round((g.marksSum / Math.max(1, g.count)) * 10) / 10,
  }))
}

const loadPacketData = async () => {
  if (!props.envelope?.id || !props.exam?.id) return
  loading.value = true
  awaitingConfirmation.value = false
  currentPage.value = 1
  versionsLoadProgress.value = ''

  try {
    const res = await examsService.getEnvelopeStudents(props.envelope.id, { order: props.sheetOrder || 'ascending' })
    students.value = res?.students || []
    effectiveOrder.value = res?.sheetOrder || props.sheetOrder || 'ascending'

    // Load unique versions referenced in this envelope (cached & batched in parallel)
    const uniqueVersionIds = [...new Set(students.value.map(s => s.versionId).filter(Boolean))]
    const missingIds = uniqueVersionIds.filter(vid => !versionQuestionsMap.value[vid])

    if (missingIds.length > 0) {
      versionsLoadProgress.value = `جاري تجهيز النماذج (${missingIds.length} نموذج)...`
      try {
        const bulkRes = await examsService.getExamVersionsQuestionsBulk(props.exam.id, missingIds)
        const versionsMap = bulkRes?.versions || {}
        missingIds.forEach((vid) => {
          const entry = versionsMap[String(vid)] || versionsMap[vid]
          const qs = entry?.questions || []
          versionQuestionsMap.value[vid] = qs
          versionMarksMap.value[vid] = entry?.total_marks ?? qs.reduce((s, q) => s + (Number(q.assignedMark) || 1), 0)
        })
      } catch (bulkErr) {
        console.warn('Bulk version-questions failed, falling back to batched calls:', bulkErr)
        let loadedCount = 0
        const batchSize = 6
        for (let i = 0; i < missingIds.length; i += batchSize) {
          const slice = missingIds.slice(i, i + batchSize)
          versionsLoadProgress.value = `جاري تجهيز النماذج (${loadedCount} / ${missingIds.length})...`
          await Promise.all(
            slice.map(async (vid) => {
              try {
                const vRes = await examsService.getExamVersionQuestions(props.exam.id, vid)
                const qs = vRes?.questions || []
                versionQuestionsMap.value[vid] = qs
                versionMarksMap.value[vid] = vRes?.total_marks ?? qs.reduce((s, q) => s + (Number(q.assignedMark) || 1), 0)
              } catch (err) {
                console.warn(`Failed loading version ${vid} questions:`, err)
                versionQuestionsMap.value[vid] = []
              }
            })
          )
          loadedCount += slice.length
        }
      }
    }
  } catch (err) {
    console.error('Failed loading envelope packet:', err)
    students.value = []
  } finally {
    loading.value = false
    versionsLoadProgress.value = ''
  }
}

const switchPacketType = (type) => {
  activePacketType.value = type
  currentPage.value = 1
  awaitingConfirmation.value = false
}

const buildVectorPdfPayload = (containerEl, isOmr, extraCss) => {
  const cloned = containerEl.cloneNode(true)
  cloned.querySelectorAll('.d-print-none, .measure-sandbox-hidden, .student-preview-strip').forEach((n) => n.remove())
  const isOmrA4 = omrLayout.value === 'full_a4'
  const isA3 = questionLayout.value === 'a3'
  const widthMm = isOmr ? (isOmrA4 ? 297 : 210) : (isA3 ? 420 : 210)
  const heightMm = isOmr ? (isOmrA4 ? 210 : 148.5) : 297
  return {
    html: `<div id="print-root">${cloned.outerHTML}</div>`,
    extra_css: extraCss,
    width_mm: widthMm,
    height_mm: heightMm,
  }
}

const buildPacketExtraCss = (isOmr, isA3) => {
  if (isOmr) {
    const isOmrA4 = omrLayout.value === 'full_a4'
    const omrW = isOmrA4 ? '297mm' : '210mm'
    const omrH = isOmrA4 ? '210mm' : '148.5mm'
    const omrInnerW = isOmrA4 ? '296.4mm' : '209.6mm'
    const omrInnerH = isOmrA4 ? '209.4mm' : '148.1mm'
    return `
      @font-face { font-family: 'MinistryArabic'; src: url('/fonts/MinistryArabic-Regular.ttf') format('truetype'); font-weight: 400; font-style: normal; }
      @font-face { font-family: 'MinistryArabic'; src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype'); font-weight: 700 900; font-style: normal; }
      @page { size: ${omrW} ${omrH}; margin: 0; }
      *, *::before, *::after { box-sizing: border-box !important; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
      html, body, #print-root, .packet-print-inner { margin: 0 !important; padding: 0 !important; width: ${omrW} !important; height: auto !important; overflow: visible !important; background: #fff !important; }
      .d-print-none, .student-preview-strip { display: none !important; }
      .packet-sheet-page { page-break-after: always !important; break-after: page !important; page-break-inside: avoid !important; break-inside: avoid !important; margin: 0 !important; padding: 0 !important; width: ${omrW} !important; height: ${omrInnerH} !important; overflow: hidden !important; display: flex !important; align-items: center !important; justify-content: center !important; }
      .packet-sheet-page:last-child { page-break-after: auto !important; break-after: auto !important; }
      .omr-sheet-frame { box-shadow: none !important; border: none !important; padding: 0 !important; margin: 0 !important; max-width: none !important; width: ${omrW} !important; height: ${omrInnerH} !important; overflow: hidden !important; display: flex !important; align-items: center !important; justify-content: center !important; }
      .omr-sheet-frame svg { width: ${omrInnerW} !important; height: ${omrInnerH} !important; max-width: 100% !important; max-height: 100% !important; display: block !important; margin: 0 !important; }
      .packet-report-sheet { width: 100% !important; max-width: none !important; height: ${isOmrA4 ? '202mm' : '140mm'} !important; margin: 0 !important; padding: 4mm !important; }
      .env-rep-card { width: 100% !important; height: 100% !important; border: 2.2px solid #000 !important; padding: 6mm 8mm !important; display: flex !important; flex-direction: column !important; justify-content: space-between !important; background: #fff !important; font-family: 'MinistryArabic', 'Traditional Arabic', 'Arial', serif !important; }
      .env-rep-hdr-grid { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 10px; border-bottom: 2px solid #000; padding-bottom: 6px; }
      .env-rep-hdr-right { text-align: center; } .env-rep-calligraphy { height: 28px; display: block; margin: 0 auto 2px; }
      .env-rep-gov { font-size: 15px; font-weight: 700; } .env-rep-sub { font-size: 12.5px; font-weight: 700; color: #1e293b; }
      .env-rep-eagle { height: 68px; width: auto; display: block; margin: 0 auto; } .env-rep-hdr-left { text-align: left; }
      .env-rep-badge { display: inline-block; background: #1e3a5f; color: #fff; padding: 5px 12px; font-size: 14px; font-weight: 700; border-radius: 4px; margin-bottom: 4px; }
      .env-rep-meta { font-size: 12.5px; font-weight: 700; } .env-rep-stage-bar { text-align: center; font-size: 20px; font-weight: 900; padding: 6px 8px; border-top: 1.5px solid #000; border-bottom: 1.5px solid #000; }
      .env-rep-tbl, .env-rep-sign-tbl { width: 100%; border-collapse: collapse; font-size: 14px; }
      .env-rep-tbl th, .env-rep-tbl td, .env-rep-sign-tbl th, .env-rep-sign-tbl td { border: 1.3px solid #000; padding: 6px 8px; text-align: center; vertical-align: middle; }
      .env-rep-tbl th, .env-rep-sign-tbl th { background: #f1f5f9; font-weight: 700; color: #0f2942; }
      .env-rep-big { font-size: 20px; font-weight: 900; } .env-rep-huge { font-size: 24px; font-weight: 900; color: #b91c1c; } .env-rep-bold { font-size: 15.5px; font-weight: 700; }
      .env-rep-sign-cell { text-align: right !important; vertical-align: top !important; height: 54px; font-weight: 700; } .env-rep-stamp-cell { height: 54px; }
    `
  }
  const isLtr = (props.exam?.subjectName || '').toLowerCase().includes('english')
    || (props.exam?.subject_name || '').toLowerCase().includes('english')
  const officialPaperCss = buildOfficialQuestionPaperPrintCss({ isA3, isLtr })
  return `
    ${officialPaperCss}
    @page { size: ${isA3 ? 'A3 landscape' : 'A4 portrait'}; margin: 1.5mm 2mm !important; }
    #print-root, .packet-print-inner { margin: 0 !important; padding: 0 !important; width: 100% !important; height: auto !important; overflow: visible !important; background: #fff !important; }
    .d-print-none, .student-preview-strip, .measure-sandbox-hidden { display: none !important; }
    .packet-sheet-page { page-break-after: always !important; break-after: page !important; margin: 0 !important; padding: 0 !important; width: 100% !important; overflow: visible !important; }
    .packet-sheet-page:last-child { page-break-after: auto !important; break-after: auto !important; }
    .question-paper-frame { box-shadow: none !important; border: none !important; padding: 0 !important; margin: 0 !important; max-width: none !important; width: 100% !important; overflow: visible !important; }
    .a3-spread-mode { width: 100% !important; min-height: auto !important; padding: 0 !important; margin: 0 !important; box-shadow: none !important; }
    .a3-spread-mode .exam-sheet-frame.columns-two { display: grid !important; grid-template-columns: 1fr 1fr !important; gap: 2.5mm !important; width: 100% !important; height: 294mm !important; max-height: 294mm !important; align-items: stretch !important; }
    @font-face { font-family: 'MinistryArabic'; src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype'); font-weight: 700 900; font-style: normal; }
    .packet-report-sheet { width: 100% !important; max-width: none !important; height: ${isA3 ? '290mm' : '288mm'} !important; margin: 0 !important; padding: 6mm !important; }
    .env-rep-card { width: 100% !important; height: 100% !important; border: 2.4px solid #000 !important; padding: 8mm 10mm !important; display: flex !important; flex-direction: column !important; justify-content: space-between !important; background: #fff !important; font-family: 'MinistryArabic', 'Traditional Arabic', 'Arial', serif !important; }
    .env-rep-hdr-grid { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 14px; border-bottom: 2.2px solid #000; padding-bottom: 10px; }
    .env-rep-hdr-right { text-align: center; } .env-rep-calligraphy { height: 38px; display: block; margin: 0 auto 4px; }
    .env-rep-gov { font-size: 19px; font-weight: 700; } .env-rep-sub { font-size: 16px; font-weight: 700; color: #1e293b; }
    .env-rep-eagle { height: 96px; width: auto; display: block; margin: 0 auto; } .env-rep-hdr-left { text-align: left; }
    .env-rep-badge { display: inline-block; background: #1e3a5f; color: #fff; padding: 7px 16px; font-size: 18px; font-weight: 700; border-radius: 4px; margin-bottom: 6px; }
    .env-rep-meta { font-size: 15px; font-weight: 700; margin-top: 2px; } .env-rep-stage-bar { text-align: center; font-size: 28px; font-weight: 900; padding: 10px 12px; border-top: 2px solid #000; border-bottom: 2px solid #000; }
    .env-rep-tbl, .env-rep-sign-tbl { width: 100%; border-collapse: collapse; font-size: 17px; }
    .env-rep-tbl th, .env-rep-tbl td, .env-rep-sign-tbl th, .env-rep-sign-tbl td { border: 1.5px solid #000; padding: 10px 12px; text-align: center; vertical-align: middle; }
    .env-rep-tbl th, .env-rep-sign-tbl th { background: #f1f5f9; font-weight: 700; color: #0f2942; }
    .env-rep-big { font-size: 25px; font-weight: 900; } .env-rep-huge { font-size: 32px; font-weight: 900; color: #b91c1c; } .env-rep-bold { font-size: 19px; font-weight: 700; }
    .env-rep-models { text-align: right !important; font-size: 15px; line-height: 1.7; }
    .env-rep-sign-cell { text-align: right !important; vertical-align: top !important; height: 95px; font-size: 16px; font-weight: 700; } .env-rep-stamp-cell { height: 95px; }
  `
}

const tryRenderUniquePacketPdf = async (targetStudents, title, filename, isOmr, isA3) => {
  const targetVersionIds = new Set(targetStudents.map((st) => String(st.versionId || '')))
  const neededUnique = uniqueVersionStudents.value.filter((st) => targetVersionIds.has(String(st.versionId || '')))
  const isOmrA4 = omrLayout.value === 'full_a4'
  const plan = planVdpStagingReps(neededUnique, {
    examId: props.exam?.id || '0',
    isOmr,
    layoutKey: isOmr ? omrLayout.value : questionLayout.value,
    getOmrSig: (st) => buildOmrLayoutSignature(getVersionQuestionsCount(st.versionId), getVersionOmrSections(st.versionId)),
  })
  const extraCss = buildPacketExtraCss(isOmr, isA3)
  let repHtml = { reportStartHtml: '', reportEndHtml: '' }
  if (plan.missingReps.length > 0 || reportPlacement.value !== 'none') {
    printPhaseText.value = plan.missingReps.length > 0 ? `تجهيز ${plan.missingReps.length} نموذج فريد...` : 'تجهيز تقرير المظروف...'
    await nextAnimationFrames(1)
    stagingUniqueStudents.value = plan.missingReps
    renderingUniqueTemplates.value = true
    await nextTick()
    if (plan.missingReps.length > 0) await waitForPrintReady(printContainerRef.value)
    if (!printContainerRef.value) return null
    repHtml = extractAndCacheVdpReps(printContainerRef.value, plan.missingReps, { isOmr, isA3, isA4: isOmrA4, exam: props.exam, targetStudents, extraCss })
    renderingUniqueTemplates.value = false
    stagingUniqueStudents.value = []
  }
  const tplPayload = assembleVdpTemplatesFromCache(neededUnique, plan, { isOmr, isA3, isA4: isOmrA4, extraCss, ...repHtml })
  printPhaseText.value = `ختم بيانات ${targetStudents.length} طالب (XObject)...`
  const roster = await buildStudentRosterPayload(targetStudents)
  printPhaseText.value = `توليد PDF السريع (${targetStudents.length} ورقة)...`
  return examsService.renderEnvelopeVectorPdf(props.envelope.id, { ...tplPayload, roster, title, filename })
}

const exportEnvelopeBatchPdf = async () => {
  const count = effectivePdfCount.value
  if (!count || exportingBatchPdf.value) return
  exportingBatchPdf.value = true
  pdfProgressText.value = 'PDF...'

  try {
    const isOmr = activePacketType.value === 'omr_sheets'
    const isA3 = questionLayout.value === 'a3'
    const envCode = props.envelope?.envelope_code || 'مظروف'
    const filename = `${isOmr ? 'أوراق_الإجابة' : 'أوراق_الأسئلة'}_${subjectName.value}_${envCode}_${count}.pdf`
    const extraCss = buildPacketExtraCss(isOmr, isA3)

    // Primary Fast Path (Questions & OMR): PDF Form XObject Overlay (mounts ONLY 1-4 unique models!)
    try {
      const blob = await tryRenderUniquePacketPdf(students.value.slice(0, count), filename, filename, isOmr, isA3)
      if (blob) { saveAs(blob, filename); return }
    } catch (vecErr) {
      console.warn('XObject VDP PDF unavailable, falling back:', vecErr)
    } finally {
      renderingUniqueTemplates.value = false
      stagingUniqueStudents.value = []
    }

    pdfExportSliceLimit.value = count
    printPhaseText.value = `تجهيز ${count} ورقة...`
    await nextTick()
    await waitForPrintReady(printContainerRef.value)
    if (!printContainerRef.value) return

    try {
      printPhaseText.value = `توليد PDF (${count} ورقة)...`
      const payload = buildVectorPdfPayload(printContainerRef.value, isOmr, extraCss)
      const blob = await examsService.renderEnvelopeVectorPdf(props.envelope.id, { ...payload, title: filename, filename })
      saveAs(blob, filename)
      return
    } catch (vecErr) {
      console.warn('Server vector PDF unavailable, falling back to browser raster PDF:', vecErr)
    }

    pdfProgressText.value = `0/${count}`
    if (isOmr) {
      const svgs = Array.from(printContainerRef.value.querySelectorAll('.omr-sheet-frame svg')).slice(0, count)
      await exportBatchSvgSheetsPdf(svgs, {
        filenameBase: `أوراق_الإجابة_${subjectName.value}_${envCode}`,
        widthMm: omrLayout.value === 'full_a4' ? 297 : 210,
        heightMm: omrLayout.value === 'full_a4' ? 210 : 148.5,
        dpi: 300,
        onProgress: (done, total) => { pdfProgressText.value = `${done}/${total}` },
      })
    } else {
      const papers = Array.from(printContainerRef.value.querySelectorAll('.yemeni-official-question-paper')).slice(0, count)
      await exportBatchQuestionPapersPdf(papers, {
        filenameBase: `أوراق_الأسئلة_${subjectName.value}_${envCode}`,
        isA3,
        dpi: 300,
        onProgress: (done, total) => { pdfProgressText.value = `${done}/${total}` },
      })
    }
  } catch (err) {
    console.error('Envelope batch PDF export failed:', err)
  } finally {
    renderingUniqueTemplates.value = false
    pdfExportSliceLimit.value = null
    exportingBatchPdf.value = false
    pdfProgressText.value = ''
    printPhaseText.value = ''
  }
}

const openPdfBlobForPrint = (blob, filename) => {
  const pdfUrl = URL.createObjectURL(blob)
  if (!window.open(pdfUrl, '_blank', 'noopener')) saveAs(blob, filename)
  setTimeout(() => URL.revokeObjectURL(pdfUrl), 120000)
}

const printEntireEnvelopePacket = async () => {
  if (!students.value.length || printingAll.value) return
  printingAll.value = true
  const isOmr = activePacketType.value === 'omr_sheets'
  const isA3 = questionLayout.value === 'a3'
  const title = `${isOmr ? 'حزمة_OMR' : 'حزمة_الأسئلة'}_${props.envelope.envelope_code}`

  try {
    // Primary Fast Path (Questions & OMR): PDF Form XObject Overlay
    try {
      const blob = await tryRenderUniquePacketPdf(students.value, title, `${title}.pdf`, isOmr, isA3)
      if (blob) {
        openPdfBlobForPrint(blob, `${title}.pdf`)
        awaitingConfirmation.value = true
        return
      }
    } catch (vecErr) {
      console.warn('XObject VDP print unavailable, falling back:', vecErr)
    } finally {
      renderingUniqueTemplates.value = false
      stagingUniqueStudents.value = []
    }

    // Fast path for OMR (lightweight SVGs) + fallback for Questions
    renderingAllForPrint.value = true
    printPhaseText.value = `تجهيز ${students.value.length} ورقة...`
    await nextTick()
    await waitForPrintReady(printContainerRef.value)

    if (printContainerRef.value) {
      const extraCss = buildPacketExtraCss(isOmr, isA3)
      try {
        printPhaseText.value = `توليد PDF (${students.value.length} ورقة)...`
        const payload = buildVectorPdfPayload(printContainerRef.value, isOmr, extraCss)
        const blob = await examsService.renderEnvelopeVectorPdf(props.envelope.id, {
          ...payload,
          title,
          filename: `${title}.pdf`,
        })
        openPdfBlobForPrint(blob, `${title}.pdf`)
        awaitingConfirmation.value = true
        return
      } catch (vecErr) {
        console.warn('Server vector PDF print unavailable, falling back to iframe print:', vecErr)
      }

      printPhaseText.value = 'فتح معاينة الطباعة...'
      await printElementInIframe(printContainerRef.value, {
        title,
        includeHostStyles: false,
        extraCss,
      })
      awaitingConfirmation.value = true
    }
  } finally {
    renderingUniqueTemplates.value = false
    renderingAllForPrint.value = false
    printingAll.value = false
    printPhaseText.value = ''
  }
}

const confirmCurrentTrackPrinted = async () => {
  if (!props.envelope?.id || confirmingTrack.value) return
  confirmingTrack.value = true
  try {
    const res = await examsService.markEnvelopePrinted(props.envelope.id, {
      document_type: activePacketType.value,
      batch_id: `${props.envelope.envelope_code}-${activePacketType.value.toUpperCase()}`,
    })
    awaitingConfirmation.value = false
    emit('track-confirmed', {
      envelope: res?.envelope || props.envelope,
      document_type: activePacketType.value,
      message: res?.message,
    })
  } catch (err) {
    console.error('Failed confirming envelope print track:', err)
  } finally {
    confirmingTrack.value = false
  }
}

watch(
  () => [props.modelValue, props.envelope?.id, props.packetType],
  ([open]) => {
    if (props.packetType) activePacketType.value = props.packetType
    if (props.defaultQuestionLayout) questionLayout.value = props.defaultQuestionLayout === 'a4' ? 'a4' : 'a3'
    if (props.defaultOmrLayout) omrLayout.value = props.defaultOmrLayout === 'full_a4' ? 'full_a4' : 'compact_a5'
    if (open && props.envelope?.id) {
      loadPacketData()
    }
  },
  { immediate: true }
)
</script>

<style scoped>
.packet-meta-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.035);
  border: 1px solid rgba(var(--v-border-color), 0.14);
  font-size: 0.76rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.meta-dot {
  opacity: 0.45;
}

.toolbar-cluster {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.toolbar-divider {
  width: 1px;
  height: 24px;
  background: rgba(var(--v-border-color), 0.22);
  margin: 0 2px;
}

.toolbar-uniform-btn {
  height: 36px !important;
  font-size: 0.78rem !important;
}

.packet-mode-switch {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: rgba(var(--v-theme-on-surface), 0.045);
  border: 1px solid rgba(var(--v-border-color), 0.14);
}

.packet-mode-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 9px;
  font-size: 0.78rem;
  font-weight: 800;
  color: rgba(var(--v-theme-on-surface), 0.72);
  background: transparent;
  border: none;
  cursor: pointer;
  transition: all 0.16s ease;
}

.packet-mode-btn.is-compact {
  padding: 4px 10px;
  font-size: 0.74rem;
}

.packet-mode-btn.is-active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 1px 5px rgba(0, 0, 0, 0.08);
}

.packet-sheets-scroller {
  max-height: calc(92vh - 245px);
  overflow-y: auto;
  overflow-x: auto;
  padding: 20px 24px;
  background: #e9eef5;
  border: 1px solid #d5dde7;
  border-radius: 16px;
}

.packet-print-inner {
  width: 100%;
}

.packet-sheet-page {
  margin-bottom: 24px;
}

.packet-sheet-page:last-child {
  margin-bottom: 0;
}

.student-preview-strip { background: #f8fafc; border: 1px solid #cbd5e1; border-inline-start: 4px solid rgb(var(--v-theme-primary)); min-height: 44px; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05); }
.student-strip-name { font-size: 0.9rem; font-weight: 700; color: #0f172a; }
.student-strip-meta { font-size: 0.84rem; color: #334155; }
.student-strip-location { font-size: 0.82rem; font-weight: 500; color: #475569; }

.omr-sheet-frame {
  max-width: 900px;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  padding: 12px;
  background: #ffffff;
  box-shadow: 0 10px 28px rgba(15, 23, 42, 0.11);
  overflow-x: auto;
}

.omr-sheet-frame.omr-frame-a4 {
  max-width: 1120px;
}

.question-paper-frame {
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  padding: 14px;
  background: #ffffff;
  box-shadow: 0 10px 28px rgba(15, 23, 42, 0.11);
  overflow-x: auto;
}

.packet-report-sheet {
  margin: 12px auto;
  width: 100%;
  max-width: 100%;
}

.env-rep-card {
  border: 2.2px solid #000000;
  padding: 18px 22px;
  background: #ffffff;
  font-family: 'MinistryArabic', 'Traditional Arabic', 'Arial', serif !important;
  color: #000000;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.env-rep-card * {
  font-family: 'MinistryArabic', 'Traditional Arabic', 'Arial', serif !important;
}

.env-rep-hdr-grid {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 12px;
  border-bottom: 2px solid #000000;
  padding-bottom: 10px;
}

.env-rep-hdr-right { text-align: center; }
.env-rep-calligraphy { height: 32px; display: block; margin: 0 auto 3px auto; }
.env-rep-gov { font-size: 16px !important; font-weight: 700 !important; color: #000000; }
.env-rep-sub { font-size: 13.5px !important; font-weight: 700 !important; color: #1e293b; }
.env-rep-eagle { height: 78px; width: auto; display: block; margin: 0 auto; }
.env-rep-hdr-left { text-align: left; }

.env-rep-badge {
  display: inline-block;
  background: #1e3a5f;
  color: #ffffff;
  padding: 5px 14px;
  border-radius: 5px;
  font-size: 15px !important;
  font-weight: 700 !important;
  margin-bottom: 4px;
}

.env-rep-meta {
  font-size: 13px !important;
  font-weight: 700 !important;
  color: #000000;
}

.env-rep-stage-bar {
  text-align: center;
  font-size: 22px !important;
  font-weight: 900 !important;
  padding: 8px 12px;
  border-top: 1.6px solid #000000;
  border-bottom: 1.6px solid #000000;
  color: #000000;
}

.env-rep-tbl,
.env-rep-sign-tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 14.5px !important;
}

.env-rep-tbl th,
.env-rep-tbl td,
.env-rep-sign-tbl th,
.env-rep-sign-tbl td {
  border: 1.3px solid #000000;
  padding: 7px 10px;
  text-align: center;
  vertical-align: middle;
}

.env-rep-tbl th,
.env-rep-sign-tbl th {
  background: #f1f5f9;
  color: #0f2942;
  font-weight: 700 !important;
}

.env-rep-big {
  font-size: 20px !important;
  font-weight: 900 !important;
  font-family: 'Arial', sans-serif !important;
}

.env-rep-huge {
  font-size: 26px !important;
  font-weight: 900 !important;
  color: #b91c1c;
  font-family: 'Arial', sans-serif !important;
}

.env-rep-bold {
  font-size: 16px !important;
  font-weight: 700 !important;
}

.env-rep-models {
  text-align: right !important;
  font-size: 13.5px !important;
  line-height: 1.6;
}

.env-rep-sign-cell {
  text-align: right !important;
  vertical-align: top !important;
  height: 68px;
  font-weight: 700 !important;
}

.env-rep-stamp-cell {
  height: 68px;
}

.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
