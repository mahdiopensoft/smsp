<template>
  <div class="official-header-box" :dir="isEnglish ? 'ltr' : 'rtl'">
    <!-- TOP 5 ROWS: 3-Column CSS Grid (11.5% Photo | 65.0% Middle Stack | 23.5% Emblem) -->
    <div class="hdr-top-grid">
      <!-- Right: Student Photo (full height of rows 1-5) -->
      <div class="hdr-cell hdr-photo-col">
        <div class="student-photo-wrap">
          <img v-if="studentPhoto" :src="studentPhoto" alt="صورة الطالب" class="student-photo-img" />
          <div v-else class="photo-placeholder">
            {{ headerPhotoStyle === 'official_print' ? 'صورة شخصية' : 'ختم المركز' }}
          </div>
        </div>
      </div>

      <!-- Center: 3 Vertical Bands (Rows 1-3 + QR | Row 4 Stage | Row 5 Subject & Envelope) -->
      <div class="hdr-middle-stack">
        <!-- Band 1 (Rows 1-3): 79% Metadata + 21% QR Code -->
        <div class="hdr-band-1">
          <div class="hdr-meta-rows">
            <!-- Row 1: المحافظة | val | المديرية | val -->
            <div class="hdr-meta-r1">
              <div class="hdr-cell hdr-label">المحافظة</div>
              <div class="hdr-cell hdr-val">{{ governorate || '' }}</div>
              <div class="hdr-cell hdr-label">المديرية</div>
              <div class="hdr-cell hdr-val hdr-no-end">{{ directorate || '' }}</div>
            </div>
            <!-- Row 2: المركز | val | رقمه | val -->
            <div class="hdr-meta-r2">
              <div class="hdr-cell hdr-label">المركز</div>
              <div class="hdr-cell hdr-val">{{ centerName || '' }}</div>
              <div class="hdr-cell hdr-label">رقمه</div>
              <div class="hdr-cell hdr-val hdr-no-end">{{ centerCode || '' }}</div>
            </div>
            <!-- Row 3: الزمن | 2-line time/date | اليوم | val -->
            <div class="hdr-meta-r3">
              <div class="hdr-cell hdr-label">الزمن</div>
              <div class="hdr-cell hdr-val hdr-time-cell" dir="rtl">
                <div class="hdr-time-line1">{{ timeLine1 || 'ساعتان' }}</div>
                <div v-if="timeLine2" class="hdr-time-line2">{{ timeLine2 }}</div>
              </div>
              <div class="hdr-cell hdr-label">اليوم</div>
              <div class="hdr-cell hdr-val hdr-no-end">{{ dayName || '' }}</div>
            </div>
          </div>

          <!-- QR Code (spans rows 1-3 ONLY, exactly matching macro_header_up.jpg) -->
          <div class="hdr-cell hdr-qr-col hdr-no-end">
            <img v-if="qrDataUrl" :src="qrDataUrl" alt="QR" class="header-qr-img" />
          </div>
        </div>

        <!-- Band 2 (Row 4): Stage Title & Academic Year (ALWAYS Arabic RTL, spans 100% of middle including under QR, BOLD!) -->
        <div class="hdr-band-2 hdr-stage-banner" dir="rtl">
          {{ stageFullTitle }}
        </div>

        <!-- Band 3 (Row 5): اسم المادة | Subject (BOLD) | رقم المظروف | Envelope Val -->
        <div class="hdr-band-3">
          <div class="hdr-cell hdr-label">اسم المادة</div>
          <div class="hdr-cell hdr-val-bold" :dir="isEnglish ? 'ltr' : 'rtl'">{{ (isEnglish ? 'English' : subjectName) || '' }}</div>
          <div class="hdr-cell hdr-label">رقم المظروف</div>
          <div class="hdr-cell hdr-val hdr-no-end">{{ envelopeNo || '1' }}</div>
        </div>
      </div>

      <!-- Authentic Yemeni Ministry Emblem (ALWAYS official Arabic calligraphy & titles even on English exams!) -->
      <div class="hdr-cell hdr-emblem-col hdr-no-end" dir="rtl">
        <img src="/yemen_eagle_official.png" alt="شعار الجمهورية" class="republic-logo" />
        <div class="emblem-text text-center">
          <img src="/yemen_calligraphy.svg" alt="الجمهورية اليمنية" class="yemen-calligraphy-img" />
          <div class="emblem-line-uniform">وزارة التربية والتعليم والبحث العلمي</div>
          <div class="emblem-line-uniform">اللجنة العليا للاختبارات</div>
          <div class="emblem-line-uniform">لجنة المطبعة السرية المركزية</div>
        </div>
      </div>
    </div>

    <!-- ROW 6: Optional Student Bar (Exact 0.0mm vertical alignment with Row 5 above!) -->
    <div v-if="showStudentBar" class="hdr-student-bar">
      <div class="hdr-cell hdr-label">الاسم</div>
      <div class="hdr-cell hdr-val-bold">{{ studentName }}</div>
      <div class="hdr-cell hdr-label">رقم الجلوس</div>
      <div class="hdr-cell hdr-val-bold">{{ seatNumber }}</div>
      <div class="hdr-cell hdr-label">مسلسل</div>
      <div class="hdr-cell hdr-val hdr-no-end">{{ secretNumber }}</div>
    </div>

    <!-- ROW 7: Optional Calculator Policy Strip -->
    <div v-if="calculatorPolicy === 'allowed'" class="calculator-notice-allowed">
      {{ isEnglish ? 'Use of Calculator is Permitted' : 'يسمح باستخدام الآلة الحاسبة' }}
    </div>
    <div v-else-if="calculatorPolicy === 'prohibited'" class="calculator-notice-prohibited-wrap">
      <span class="calculator-notice-prohibited-box">
        {{ isEnglish ? 'Use of Calculator is Prohibited' : 'يمنع استخدام الآلة الحاسبة' }}
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  isEnglish: boolean
  governorate: string
  directorate: string
  centerName: string
  centerCode: string
  timeLine1: string
  timeLine2: string
  dayName: string
  stageLine1: string
  stageLine2: string
  subjectName: string
  envelopeNo: string
  studentName: string
  seatNumber: string
  secretNumber: string
  studentPhoto: string
  modelCode: string
  qrDataUrl: string
  headerPhotoStyle: 'official_print' | 'center_stamp'
  showStudentBar: boolean
  calculatorPolicy: 'none' | 'allowed' | 'prohibited'
}>()

const stageFullTitle = computed(() => {
  const s1 = (props.stageLine1 || 'اختبار الشهادة العامة').trim()
  const s2 = (props.stageLine2 || '').trim()
  return s2 ? `${s1} ${s2}` : s1
})
</script>
