<template>
  <div class="dashboard-wrapper" :class="isDark ? 'is-dark-mode' : 'is-light-mode'">
    <v-progress-linear v-if="loading" indeterminate color="primary" height="4" class="mb-4 rounded-pill" />

    <!-- Unified Top Command Bar: 2 Logical Dashboard Tabs + Sector Filter -->
    <div class="main-card pa-4 rounded-2xl mb-5">
      <div class="d-flex align-center justify-space-between flex-wrap gap-3">
        <!-- Logical 2-Tab Switcher -->
        <div class="d-flex align-center gap-3 flex-wrap">
          <div class="segmented-control dashboard-main-tabs" role="tablist" aria-label="أقسام لوحة القيادة">
            <button
              type="button"
              class="d-inline-flex align-center gap-2"
              :class="{ active: activeTab === 'operations' }"
              @click="activeTab = 'operations'"
            >
              <v-icon size="17">mdi-printer-pos-check-outline</v-icon>
              <span>الاختبارات والمطبعة والتصحيح</span>
            </button>
            <button
              type="button"
              class="d-inline-flex align-center gap-2"
              :class="{ active: activeTab === 'bank' }"
              @click="activeTab = 'bank'"
            >
              <v-icon size="17">mdi-book-education-outline</v-icon>
              <span>بنك الأسئلة والمناهج والتحكيم</span>
              <span v-if="stats.pendingReview > 0" class="tab-alert-pill">
                {{ formatNum(stats.pendingReview) }}
              </span>
            </button>
          </div>

          <span v-if="academicYearLabel" class="text-caption text-medium-emphasis d-none d-xl-inline-flex align-center gap-1">
            <v-icon size="14" color="primary">mdi-calendar-check-outline</v-icon>
            العام الدراسي: <strong>{{ academicYearLabel }}</strong>
          </span>
        </div>

        <!-- Sector Filter (Schools / Universities / Institutes) -->
        <div class="segmented-control sector-segmented" role="tablist" aria-label="تصفية حسب القطاع التعليمي">
          <button
            v-for="sector in sectorOptions"
            :key="sector.value"
            type="button"
            class="d-inline-flex align-center gap-1"
            :class="{ active: selectedInstitution === sector.value }"
            @click="selectedInstitution = sector.value"
          >
            <v-icon size="15">{{ sector.icon }}</v-icon>
            <span>{{ sector.label }}</span>
            <span v-if="sector.count !== null" class="sector-pill-count">
              {{ formatNum(sector.count) }}
            </span>
          </button>
        </div>
      </div>
    </div>

    <!-- ===================================================================== -->
    <!-- TAB 1: EXAM OPERATIONS, GEOGRAPHY, SECRET PRINTING PRESS & OMR/AI     -->
    <!-- ===================================================================== -->
    <div v-if="activeTab === 'operations'" key="tab-operations">
      <!-- 4 Compact Operational KPI Cards -->
      <v-row dense class="mb-5">
        <v-col cols="12" sm="6" lg="3">
          <div class="stat-glass-card stat-compact pa-3 rounded-xl cursor-pointer" @click="navigateTo('ready-exams-archive')">
            <div class="d-flex align-center justify-space-between gap-2">
              <div class="d-flex align-center gap-3 overflow-hidden">
                <div class="stat-icon-wrapper bg-brand-soft flex-shrink-0">
                  <v-icon size="20" color="#064f86">mdi-shield-key-outline</v-icon>
                </div>
                <div class="overflow-hidden">
                  <div class="stat-value font-weight-black text-brand-primary">
                    {{ formatNum(stats.totalVersions) }}
                  </div>
                  <div class="stat-label text-medium-emphasis text-truncate">نماذج اختبارات مشفرة (SHA-256)</div>
                </div>
              </div>
              <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold px-2 flex-shrink-0">
                {{ stats.frozenRate }}% مجمد
              </v-chip>
            </div>
            <div class="stat-footer mt-2 pt-2 border-t border-slate-100 d-flex align-center justify-space-between text-medium-emphasis">
              <span class="text-truncate">عبر {{ formatNum(stats.generatedExams) }} اختبارات معتمدة</span>
              <v-icon size="13" class="flex-shrink-0">mdi-arrow-left</v-icon>
            </div>
          </div>
        </v-col>

        <v-col cols="12" sm="6" lg="3">
          <div class="stat-glass-card stat-compact pa-3 rounded-xl cursor-pointer" @click="navigateTo('exam-centers')">
            <div class="d-flex align-center justify-space-between gap-2">
              <div class="d-flex align-center gap-3 overflow-hidden">
                <div class="stat-icon-wrapper bg-slate-soft flex-shrink-0">
                  <v-icon size="20" color="#0174c8">mdi-map-marker-radius-outline</v-icon>
                </div>
                <div class="overflow-hidden">
                  <div class="stat-value font-weight-black text-brand-deep">
                    {{ formatNum(stats.totalCenters) }}
                  </div>
                  <div class="stat-label text-medium-emphasis text-truncate">المراكز الامتحانية المعتمدة</div>
                </div>
              </div>
              <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold px-2 flex-shrink-0">
                {{ stats.governoratesCount }} محافظة
              </v-chip>
            </div>
            <div class="stat-footer mt-2 pt-2 border-t border-slate-100 d-flex align-center justify-space-between text-medium-emphasis">
              <span class="text-truncate">موزعة على المحافظات</span>
              <v-icon size="13" class="flex-shrink-0">mdi-arrow-left</v-icon>
            </div>
          </div>
        </v-col>

        <v-col cols="12" sm="6" lg="3">
          <div class="stat-glass-card stat-compact pa-3 rounded-xl cursor-pointer" @click="navigateTo('omr-print-registry')">
            <div class="d-flex align-center justify-space-between gap-2">
              <div class="d-flex align-center gap-3 overflow-hidden">
                <div class="stat-icon-wrapper bg-teal-soft flex-shrink-0">
                  <v-icon size="20" color="#0d9488">mdi-printer-pos-check-outline</v-icon>
                </div>
                <div class="overflow-hidden">
                  <div class="stat-value font-weight-black text-brand-teal">
                    {{ formatNum(stats.totalSheets) }}
                  </div>
                  <div class="stat-label text-medium-emphasis text-truncate">إجمالي أوراق المطبعة السرية</div>
                </div>
              </div>
              <v-chip size="x-small" color="#0d9488" variant="tonal" class="font-weight-bold px-2 flex-shrink-0">
                {{ formatNum(stats.totalEnvelopes) }} مظروف
              </v-chip>
            </div>
            <div class="stat-footer mt-2 pt-2 border-t border-slate-100 d-flex align-center justify-space-between text-medium-emphasis">
              <span class="text-truncate">مختوم: {{ formatNum(stats.sealedEnvelopes) }} / {{ formatNum(stats.totalEnvelopes) }} مظروف</span>
              <v-icon size="13" class="flex-shrink-0">mdi-arrow-left</v-icon>
            </div>
          </div>
        </v-col>

        <v-col cols="12" sm="6" lg="3">
          <div class="stat-glass-card stat-compact pa-3 rounded-xl cursor-pointer" @click="navigateTo(stats.omrNeedsReview > 0 ? 'omr-human-review' : 'omr-scanner')">
            <div class="d-flex align-center justify-space-between flex-wrap gap-2">
              <div class="d-flex align-center gap-3 min-w-0">
                <div class="stat-icon-wrapper bg-amber-soft flex-shrink-0">
                  <v-icon size="20" color="#d97706">mdi-qrcode-scan</v-icon>
                </div>
                <div class="min-w-0">
                  <div class="stat-value font-weight-black text-brand-amber">
                    {{ formatNum(stats.totalRegistrations) }}
                  </div>
                  <div class="stat-label text-medium-emphasis text-truncate">الطلاب المسكّنون و OMR</div>
                </div>
              </div>
              <v-chip size="x-small" :color="stats.omrNeedsReview > 0 ? '#d97706' : '#0d9488'" variant="tonal" class="font-weight-bold px-2 flex-shrink-0">
                {{ formatNum(stats.omrBatchesCount) }} دفعة • {{ stats.omrAvgConfidence }}%
              </v-chip>
            </div>
            <div class="stat-footer mt-2 pt-2 border-t border-slate-100 d-flex align-center justify-space-between text-medium-emphasis">
              <span class="text-truncate">تسكين {{ stats.seatingCoverageRate }}% • مراجعة OMR: {{ formatNum(stats.omrNeedsReview) }}</span>
              <v-icon size="13" class="flex-shrink-0">mdi-arrow-left</v-icon>
            </div>
          </div>
        </v-col>
      </v-row>

      <!-- Row A (8 + 4): Geographic Centers + Sovereign Readiness Radial -->
      <DashboardNewChartsSection
        view="geo-readiness"
        :geographic-centers="dashboardData?.geographic_centers"
        :readiness-radial="dashboardData?.readiness_radial"
        :is-dark="isDark"
      />

      <!-- Row B (7 + 5): Secret Print Load by Center + OMR & Student Tracks -->
      <v-row class="mb-6">
        <v-col cols="12" lg="7">
          <DashboardNewChartsSection
            view="print-load"
            :print-load-by-governorate="dashboardData?.print_load_by_governorate || []"
            :print-load-by-center="dashboardData?.print_load_by_center || []"
            :total-sheets="stats.totalSheets"
            :is-dark="isDark"
          />
        </v-col>
        <v-col cols="12" lg="5">
          <DashboardOperationsSection
            view="omr"
            :omr-batches-breakdown="dashboardData?.omr_batches_breakdown || []"
            :omr-stats="{
              avgConfidence: stats.omrAvgConfidence,
              batchesCount: stats.omrBatchesCount,
              needsReview: stats.omrNeedsReview,
            }"
            :student-tracks="dashboardData?.student_tracks || []"
            :is-dark="isDark"
            @navigate="navigateTo"
          />
        </v-col>
      </v-row>

      <!-- Row C (7 + 5): Active Exams & Envelopes + Real Audit Activity Log -->
      <v-row class="mb-4">
        <v-col cols="12" lg="7">
          <DashboardOperationsSection
            view="exams"
            :exams-overview="dashboardData?.exams_overview || []"
            :print-envelopes="dashboardData?.print_envelopes"
            :is-dark="isDark"
            @navigate="navigateTo"
          />
        </v-col>

        <v-col cols="12" lg="5">
          <div class="main-card rounded-2xl overflow-hidden h-100 d-flex flex-column">
            <div class="pa-5 pb-3 d-flex align-center justify-space-between">
              <div>
                <div class="d-flex align-center gap-2 mb-1">
                  <v-icon color="primary">mdi-shield-check-outline</v-icon>
                  <h3 class="text-h6 font-weight-bold">آخر النشاطات في النظام</h3>
                </div>
                <p class="text-caption text-medium-emphasis mb-0">سجل التدقيق والعمليات التشغيلية الحديثة</p>
              </div>
              <v-chip v-if="recentActivities.length" size="small" color="primary" variant="tonal" class="font-weight-bold">
                {{ recentActivities.length }} عمليات
              </v-chip>
            </div>

            <div class="flex-grow-1 px-5 pb-4">
              <div v-if="recentActivities.length === 0" class="text-center py-8 text-medium-emphasis">
                <v-icon size="40" class="mb-2">mdi-clipboard-text-off-outline</v-icon>
                <div>لا يوجد سجل نشاطات حالي</div>
              </div>

              <div class="rq-timeline">
                <div
                  v-for="activity in recentActivities"
                  :key="activity.id"
                  class="rq-item"
                >
                  <span class="rq-node" :style="{ background: activityHex(activity.color) }">
                    <v-icon size="13" color="white">{{ activityIcon(activity.action_badge) }}</v-icon>
                  </span>
                  <div class="rq-body">
                    <div class="d-flex align-start justify-space-between gap-2">
                      <div class="text-body-2 font-weight-bold rq-title" :title="activity.action">
                        {{ activity.action }}
                      </div>
                      <span
                        v-if="activity.action_badge"
                        class="rq-status"
                        :style="{
                          color: activityHex(activity.color),
                          background: activityHex(activity.color) + '1a'
                        }"
                      >
                        {{ activity.action_badge }}
                      </span>
                    </div>
                    <div class="d-flex align-center flex-wrap gap-2 mt-2">
                      <span class="rq-tag d-inline-flex align-center gap-1">
                        <v-icon size="12">mdi-account-outline</v-icon>
                        {{ activity.user }}
                      </span>
                      <span class="rq-time">
                        <v-icon size="12">mdi-clock-outline</v-icon>
                        {{ activity.time }}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </v-col>
      </v-row>
    </div>

    <!-- ===================================================================== -->
    <!-- TAB 2: QUESTION BANK, CURRICULUM, PSYCHOMETRICS & ARBITRATION         -->
    <!-- ===================================================================== -->
    <div v-else key="tab-bank">
      <!-- 4 Compact Academic & Bank KPI Cards -->
      <v-row dense class="mb-5">
        <v-col cols="12" sm="6" lg="3">
          <div class="stat-glass-card stat-compact pa-3 rounded-xl cursor-pointer" @click="navigateTo('question-bank')">
            <div class="d-flex align-center justify-space-between gap-2">
              <div class="d-flex align-center gap-3 overflow-hidden">
                <div class="stat-icon-wrapper bg-brand-soft flex-shrink-0">
                  <v-icon size="20" color="#0174c8">mdi-file-document-multiple-outline</v-icon>
                </div>
                <div class="overflow-hidden">
                  <div class="stat-value font-weight-black text-brand-primary">
                    {{ formatNum(stats.totalQuestions) }}
                  </div>
                  <div class="stat-label text-medium-emphasis text-truncate">إجمالي منظومة الأسئلة</div>
                </div>
              </div>
              <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold px-2 flex-shrink-0">
                {{ stats.ecosystemReadyRate }}% جاهز
              </v-chip>
            </div>
            <div class="stat-footer mt-2 pt-2 border-t border-slate-100 d-flex align-center justify-space-between text-medium-emphasis">
              <span class="text-truncate">بنك: {{ formatNum(stats.bankQuestions) }} • نماذج جاهزة: {{ formatNum(stats.readyModelQuestions) }}</span>
              <v-icon size="13" class="flex-shrink-0">mdi-arrow-left</v-icon>
            </div>
          </div>
        </v-col>

        <v-col cols="12" sm="6" lg="3">
          <div class="stat-glass-card stat-compact pa-3 rounded-xl cursor-pointer" @click="navigateTo('question-bank')">
            <div class="d-flex align-center justify-space-between gap-2">
              <div class="d-flex align-center gap-3 overflow-hidden">
                <div class="stat-icon-wrapper bg-teal-soft flex-shrink-0">
                  <v-icon size="20" color="#0d9488">mdi-check-decagram</v-icon>
                </div>
                <div class="overflow-hidden">
                  <div class="stat-value font-weight-black text-brand-teal">
                    {{ formatNum(stats.approvedQuestions) }}
                  </div>
                  <div class="stat-label text-medium-emphasis text-truncate">أسئلة معتمدة وجاهزة</div>
                </div>
              </div>
              <v-chip size="x-small" color="#0d9488" variant="tonal" class="font-weight-bold px-2 flex-shrink-0">
                {{ stats.ecosystemReadyRate }}%
              </v-chip>
            </div>
            <div class="stat-footer mt-2 pt-2 border-t border-slate-100 d-flex align-center justify-space-between text-medium-emphasis">
              <span class="text-truncate">معتمد في البنك: {{ formatNum(stats.bankApproved) }} سؤال</span>
              <v-icon size="13" class="flex-shrink-0">mdi-arrow-left</v-icon>
            </div>
          </div>
        </v-col>

        <v-col cols="12" sm="6" lg="3">
          <div class="stat-glass-card stat-compact pa-3 rounded-xl cursor-pointer" @click="navigateTo('review-queue')">
            <div class="d-flex align-center justify-space-between gap-2">
              <div class="d-flex align-center gap-3 overflow-hidden">
                <div class="stat-icon-wrapper bg-amber-soft flex-shrink-0">
                  <v-icon size="20" color="#d97706">mdi-clock-fast</v-icon>
                </div>
                <div class="overflow-hidden">
                  <div class="stat-value font-weight-black text-brand-amber">
                    {{ formatNum(stats.pendingReview) }}
                  </div>
                  <div class="stat-label text-medium-emphasis text-truncate">أسئلة بانتظار التحكيم</div>
                </div>
              </div>
              <v-chip size="x-small" :color="stats.pendingReview > 0 ? '#d97706' : '#0d9488'" variant="tonal" class="font-weight-bold px-2 flex-shrink-0">
                {{ stats.pendingReview > 0 ? 'مطلوبة' : 'مستقر' }}
              </v-chip>
            </div>
            <div class="stat-footer mt-2 pt-2 border-t border-slate-100 d-flex align-center justify-space-between text-medium-emphasis">
              <span class="text-truncate">تحتاج قرار لجان المراجعة</span>
              <v-icon size="13" class="flex-shrink-0">mdi-arrow-left</v-icon>
            </div>
          </div>
        </v-col>

        <v-col cols="12" sm="6" lg="3">
          <div class="stat-glass-card stat-compact pa-3 rounded-xl cursor-pointer" @click="navigateTo('lessons')">
            <div class="d-flex align-center justify-space-between gap-2">
              <div class="d-flex align-center gap-3 overflow-hidden">
                <div class="stat-icon-wrapper bg-teal-soft flex-shrink-0">
                  <v-icon size="20" color="#0d9488">mdi-notebook-multiple</v-icon>
                </div>
                <div class="overflow-hidden">
                  <div class="stat-value font-weight-black text-brand-teal">
                    {{ formatNum(curriculumTotals.lessons) }}
                  </div>
                  <div class="stat-label text-medium-emphasis text-truncate">الدروس المغطاة بالمنهج</div>
                </div>
              </div>
              <v-chip size="x-small" color="#0d9488" variant="tonal" class="font-weight-bold px-2 flex-shrink-0">
                {{ formatNum(curriculumTotals.units) }} وحدة
              </v-chip>
            </div>
            <div class="stat-footer mt-2 pt-2 border-t border-slate-100 d-flex align-center justify-space-between text-medium-emphasis">
              <span class="text-truncate">عبر {{ formatNum(curriculumTotals.subjects) }} مواد دراسية</span>
              <v-icon size="13" class="flex-shrink-0">mdi-arrow-left</v-icon>
            </div>
          </div>
        </v-col>
      </v-row>

      <!-- Row A (8 + 4): Questions by Subject + Question Types Donut -->
      <v-row class="mb-6">
        <v-col cols="12" lg="8">
          <div class="main-card pa-6 rounded-2xl h-100 d-flex flex-column">
            <div class="d-flex align-center justify-space-between mb-6">
              <div>
                <div class="d-flex align-center gap-2 mb-1">
                  <v-icon color="primary">mdi-chart-bar-stacked</v-icon>
                  <h3 class="text-h6 font-weight-bold">توزيع الأسئلة حسب المادة</h3>
                </div>
                <p class="text-caption text-medium-emphasis mb-0">نظرة عامة على حجم المحتوى لكل مادة دراسية</p>
              </div>
              <div class="segmented-control">
                <button :class="{ active: chartPeriod === 'week' }" @click="chartPeriod = 'week'">أسبوع</button>
                <button :class="{ active: chartPeriod === 'month' }" @click="chartPeriod = 'month'">شهر</button>
                <button :class="{ active: chartPeriod === 'year' }" @click="chartPeriod = 'year'">سنة</button>
              </div>
            </div>

            <div class="flex-grow-1">
              <VueApexCharts
                v-if="questionsBySubject.length > 0"
                type="bar"
                height="310"
                :options="subjectComboOptions"
                :series="subjectComboSeries"
              />
              <div v-else class="text-center py-12 text-medium-emphasis">
                لا توجد أسئلة مسجلة ضمن هذا القطاع بعد
              </div>
            </div>
          </div>
        </v-col>

        <v-col cols="12" lg="4">
          <div class="main-card pa-6 rounded-2xl h-100 d-flex flex-column justify-space-between">
            <div>
              <div class="d-flex align-center gap-2 mb-1">
                <v-icon color="#0d9488">mdi-chart-donut</v-icon>
                <h3 class="text-h6 font-weight-bold">توزيع أنواع الأسئلة</h3>
              </div>
              <p class="text-caption text-medium-emphasis mb-6">النسبة المئوية حسب نمط السؤال</p>

              <div class="d-flex justify-center my-2">
                <VueApexCharts
                  v-if="questionTypesSeries.length > 0"
                  type="donut"
                  height="215"
                  :options="questionTypesOptions"
                  :series="questionTypesSeries"
                />
                <div v-else class="text-center py-8 text-medium-emphasis">لا توجد بيانات</div>
              </div>

              <div class="legend-list mt-4 d-flex flex-column gap-2">
                <div
                  v-for="type in questionTypes"
                  :key="type.name"
                  class="legend-item pa-2 rounded-lg d-flex align-center justify-space-between"
                >
                  <div class="d-flex align-center gap-2">
                    <span class="legend-dot" :style="{ background: type.color }"></span>
                    <span class="text-body-2 font-weight-medium">{{ type.name }}</span>
                  </div>
                  <div class="d-flex align-center gap-2">
                    <span class="text-body-2 font-weight-black">{{ formatNum(type.count) }}</span>
                    <v-chip size="x-small" variant="tonal" class="font-weight-bold" :color="type.chipColor">
                      {{ type.percentage }}%
                    </v-chip>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </v-col>
      </v-row>

      <!-- Row B (7 + 5): Curriculum Coverage Combo Chart + Recent Questions -->
      <v-row class="mb-6">
        <v-col cols="12" lg="7">
          <DashboardNewChartsSection
            view="curriculum"
            :curriculum-coverage="dashboardData?.curriculum_coverage"
            :is-dark="isDark"
          />
        </v-col>

        <v-col cols="12" lg="5">
          <div class="main-card rounded-2xl overflow-hidden h-100 d-flex flex-column">
            <div class="pa-5 pb-3 d-flex align-center justify-space-between">
              <div>
                <div class="d-flex align-center gap-2 mb-1">
                  <v-icon color="primary">mdi-history</v-icon>
                  <h3 class="text-h6 font-weight-bold">آخر الأسئلة المضافة</h3>
                </div>
                <p class="text-caption text-medium-emphasis mb-0">أحدث الأسئلة التي أُضيفت إلى المنظومة</p>
              </div>
              <v-chip v-if="recentQuestions.length" size="small" color="primary" variant="tonal" class="font-weight-bold">
                {{ recentQuestions.length }} أسئلة
              </v-chip>
            </div>

            <div class="flex-grow-1 px-5 pb-4">
              <div v-if="recentQuestions.length === 0" class="text-center py-8 text-medium-emphasis">
                <v-icon size="40" class="mb-2">mdi-file-hidden</v-icon>
                <div>لا توجد أسئلة مضافة مؤخراً</div>
              </div>

              <div class="rq-timeline">
                <div
                  v-for="question in recentQuestions"
                  :key="question.id"
                  class="rq-item cursor-pointer"
                  @click="navigateTo(question.status === 'قيد المراجعة' ? 'review-queue' : 'question-bank')"
                >
                  <span class="rq-node" :style="{ background: statusHex(question.status) }">
                    <v-icon size="13" color="white">{{ getStatusIcon(question.status) }}</v-icon>
                  </span>
                  <div class="rq-body">
                    <div class="d-flex align-start justify-space-between gap-2">
                      <div class="text-body-2 font-weight-bold rq-title" :title="question.title">
                        {{ question.title }}
                      </div>
                      <span class="rq-status" :style="{ color: statusHex(question.status), background: statusHex(question.status) + '1a' }">
                        {{ getStatusText(question.status) }}
                      </span>
                    </div>
                    <div class="text-caption text-medium-emphasis rq-sub">
                      {{ question.subject }} • {{ question.lesson }}
                    </div>
                    <div class="d-flex align-center flex-wrap gap-2 mt-2">
                      <span class="rq-tag">#{{ question.id }}</span>
                      <span v-if="question.type" class="rq-tag">{{ question.type }}</span>
                      <span v-if="question.difficulty" class="rq-tag">{{ question.difficulty }}</span>
                      <span v-if="question.created_at" class="rq-time">
                        <v-icon size="12">mdi-clock-outline</v-icon>
                        {{ getRelativeTime(question.created_at) }}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </v-col>
      </v-row>

      <!-- Row C (6 + 6): Difficulty Gauge + Bloom Radar -->
      <v-row class="mb-6">
        <v-col cols="12" md="6">
          <DashboardCognitiveCharts view="difficulty" :difficulty="difficultyDistribution" :is-dark="isDark" />
        </v-col>
        <v-col cols="12" md="6">
          <DashboardCognitiveCharts view="bloom" :bloom="bloomDistribution" :is-dark="isDark" />
        </v-col>
      </v-row>

      <!-- Row D (12): Top Contributors Leaderboard -->
      <div class="main-card pa-6 rounded-2xl">
        <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-5">
          <div>
            <div class="d-flex align-center gap-2 mb-1">
              <v-icon color="#d97706">mdi-trophy-variant</v-icon>
              <h3 class="text-h6 font-weight-bold">أكثر المساهمين إنجازاً</h3>
            </div>
            <p class="text-caption text-medium-emphasis mb-0">ترتيب أعضاء الفريق حسب عدد الأسئلة التي أضافوها</p>
          </div>
          <v-chip v-if="topContributors.length" size="small" color="primary" variant="tonal" class="font-weight-bold">
            {{ formatNum(contributorsTotal) }} سؤال من {{ topContributors.length }} مساهمين
          </v-chip>
        </div>

        <div v-if="topContributors.length === 0" class="text-center py-6 text-medium-emphasis">
          <v-icon size="36" class="mb-2">mdi-account-group-outline</v-icon>
          <div>لا يوجد مساهمون بعد</div>
        </div>

        <div class="contributors-grid">
          <div
            v-for="(contributor, idx) in topContributors"
            :key="contributor.id"
            class="contrib-card pa-4 rounded-xl"
            :class="{ 'is-first': idx === 0 }"
          >
            <div class="d-flex align-center gap-3">
              <div class="contrib-avatar-wrap">
                <v-avatar :color="contributor.avatarColor" size="48">
                  <span class="text-subtitle-1 font-weight-black text-white">{{ contributor.initials }}</span>
                </v-avatar>
                <span class="contrib-rank" :class="'rank-' + (idx + 1)">{{ idx + 1 }}</span>
              </div>
              <div class="flex-grow-1 overflow-hidden">
                <div class="text-body-2 font-weight-bold text-truncate">{{ contributor.name }}</div>
                <div class="text-caption text-medium-emphasis text-truncate">{{ contributor.role }}</div>
              </div>
            </div>

            <div class="d-flex align-baseline justify-space-between mt-4 mb-2">
              <div>
                <span class="contrib-count">{{ formatNum(contributor.questionsCount) }}</span>
                <span class="text-caption text-medium-emphasis"> سؤال</span>
              </div>
              <span class="text-caption font-weight-bold" :style="{ color: contributor.avatarColor }">
                {{ contributorShare(contributor) }}% من الإجمالي
              </span>
            </div>

            <div class="contrib-track">
              <div
                class="contrib-fill"
                :style="{ width: contributorBar(contributor) + '%', background: contributor.avatarColor }"
              ></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, getCurrentInstance, ref, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useTheme } from 'vuetify'
import VueApexCharts from 'vue3-apexcharts'
import { bankService } from '@/services/bankService'
import { state } from '@/store/state'
import DashboardNewChartsSection from '@/components/dashboard/DashboardNewChartsSection.vue'
import DashboardOperationsSection from '@/components/dashboard/DashboardOperationsSection.vue'
import DashboardCognitiveCharts from '@/components/dashboard/DashboardCognitiveCharts.vue'

const router = useRouter()
const theme = useTheme()
const instance = getCurrentInstance()

const isDark = computed(() => {
  if (theme.current?.value?.dark) return true
  const name = String(state?.theme?.name_en || '').toLowerCase()
  return Boolean(name && name !== 'lighttheme' && name !== 'light')
})
const loading = ref(false)
const dashboardData = ref(null)
const activeTab = ref('operations')
const chartPeriod = ref('month')
const selectedInstitution = ref('all')

const academicYearLabel = computed(() => dashboardData.value?.context?.academic_year || '')

const sectorOptions = computed(() => {
  const counts = dashboardData.value?.context?.sector_counts || null
  return [
    { value: 'all', label: 'الكل', icon: 'mdi-view-grid-outline', count: counts ? counts.all : null },
    { value: 'school', label: 'المدارس', icon: 'mdi-school-outline', count: counts ? counts.school : null },
    { value: 'university', label: 'الجامعات', icon: 'mdi-town-hall', count: counts ? counts.university : null },
    { value: 'institute', label: 'المعاهد', icon: 'mdi-certificate-outline', count: counts ? counts.institute : null },
  ]
})

function formatNum(val) {
  const n = Number(val ?? 0)
  return Number.isFinite(n) ? n.toLocaleString('en-US') : '0'
}

function navigateTo(routeName) {
  if (!routeName) return
  const clean = String(routeName).replace(/^\/+/, '')
  const navFn = instance?.proxy?.$navigateTo
  if (typeof navFn === 'function') {
    try {
      navFn({ name: clean, blank: false })
      return
    } catch (_) {
      // fallback to router
    }
  }
  router.push(`/${clean}`).catch(() => {})
}

const loadDashboardData = async () => {
  loading.value = true
  try {
    const data = await bankService.getDashboardSummary({
      period: chartPeriod.value,
      institution_type: selectedInstitution.value,
    })
    dashboardData.value = data
  } catch (err) {
    console.error('Failed to load dashboard summary from backend API:', err)
  } finally {
    loading.value = false
  }
}

watch([chartPeriod, selectedInstitution], () => {
  loadDashboardData()
})

onMounted(() => {
  loadDashboardData()
})

// ==================== Computed Stats ====================
const stats = computed(() => {
  const s = dashboardData.value?.stats || {}
  return {
    totalQuestions: s.total_questions ?? 0,
    bankQuestions: s.bank_questions ?? 0,
    readyModelQuestions: s.ready_model_questions ?? 0,
    approvedQuestions: s.approved_questions ?? 0,
    bankApproved: s.bank_approved ?? 0,
    pendingReview: s.pending_questions ?? 0,
    generatedExams: s.generated_exams ?? 0,
    totalVersions: s.total_versions ?? 0,
    frozenRate: s.frozen_rate ?? 0,
    ecosystemReadyRate: s.ecosystem_ready_rate ?? 0,
    totalCenters: s.total_centers ?? 0,
    governoratesCount: s.governorates_count ?? 0,
    totalEnvelopes: s.total_envelopes ?? 0,
    sealedEnvelopes: s.sealed_envelopes ?? 0,
    totalSheets: s.total_sheets ?? 0,
    totalRegistrations: s.total_registrations ?? 0,
    totalStudents: s.total_students ?? 0,
    seatingCoverageRate: s.seating_coverage_rate ?? 0,
    omrBatchesCount: s.omr_batches_count ?? 0,
    omrNeedsReview: s.omr_needs_review ?? 0,
    omrAvgConfidence: s.omr_avg_confidence ?? 0,
  }
})

const curriculumTotals = computed(() => {
  const c = dashboardData.value?.curriculum_coverage || {}
  return {
    units: c.total_units ?? 0,
    lessons: c.total_lessons ?? 0,
    subjects: c.subjects_covered ?? 0,
  }
})

// ==================== Questions by Subject (Interactive ApexCharts Combo) ====================
const questionsBySubject = computed(() => {
  const list = dashboardData.value?.questions_by_subject || []
  return list.map((s) => ({
    name: s.name,
    count: Number(s.count || 0),
    readyModels: Number(s.ready_models_count || 0),
    bankApproved: Number(s.bank_approved || 0),
    bankPending: Number(s.bank_pending || 0),
    bankTotal: Number(s.bank_approved || 0) + Number(s.bank_pending || 0),
  }))
})

const subjectComboSeries = computed(() => [
  {
    name: 'إجمالي الأسئلة',
    data: questionsBySubject.value.map((s) => s.count),
  },
])

const subjectComboOptions = computed(() => ({
  chart: {
    type: 'bar',
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
    toolbar: { show: false },
  },
  theme: { mode: isDark.value ? 'dark' : 'light' },
  colors: ['#0174c8'],
  plotOptions: {
    bar: {
      columnWidth: '42%',
      borderRadius: 9,
      borderRadiusApplication: 'end',
      colors: {
        backgroundBarColors: [isDark.value ? 'rgba(255,255,255,0.05)' : '#f1f5f9'],
        backgroundBarRadius: 9,
      },
      dataLabels: { position: 'top' },
    },
  },
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'vertical',
      shadeIntensity: 0.12,
      gradientToColors: ['#38bdf8'],
      opacityFrom: 0.96,
      opacityTo: 0.88,
      stops: [0, 100],
    },
  },
  dataLabels: {
    enabled: true,
    offsetY: -20,
    formatter: (val) => (val > 0 ? formatNum(val) : '0'),
    style: {
      fontSize: '11px',
      fontWeight: 700,
      colors: [isDark.value ? '#e2e8f0' : '#334155'],
    },
  },
  grid: {
    borderColor: isDark.value ? 'rgba(255,255,255,0.07)' : 'rgba(148,163,184,0.18)',
    strokeDashArray: 4,
    padding: { top: 12 },
  },
  xaxis: {
    categories: questionsBySubject.value.map((s) => s.name),
    axisBorder: { show: false },
    axisTicks: { show: false },
    labels: {
      style: {
        colors: isDark.value ? '#cbd5e1' : '#475569',
        fontSize: '11px',
        fontWeight: 600,
        fontFamily: 'Tajawal, sans-serif',
      },
    },
  },
  yaxis: {
    title: { text: 'إجمالي الأسئلة', style: { color: '#0174c8', fontSize: '11px', fontWeight: 700 } },
    labels: {
      style: { colors: '#64748b', fontSize: '11px' },
      formatter: (val) => formatNum(Math.round(val)),
    },
  },
  tooltip: {
    theme: isDark.value ? 'dark' : 'light',
    y: {
      formatter: (val, opts) => {
        const s = questionsBySubject.value[opts?.dataPointIndex]
        if (!s) return `${formatNum(val)} سؤال`
        return `${formatNum(s.count)} سؤال (نماذج جاهزة: ${formatNum(s.readyModels)} • بنك: ${formatNum(s.bankTotal)})`
      },
    },
  },
}))

// ==================== Question Types (Silky Gradient ApexCharts Donut) ====================
const donutColors = ['#0174c8', '#0d9488', '#f59e0b', '#38bdf8', '#94a3b8']
const donutGradients = ['#38bdf8', '#2dd4bf', '#fcd34d', '#7dd3fc', '#cbd5e1']

const questionTypes = computed(() => {
  if (dashboardData.value?.question_types?.length > 0) {
    return dashboardData.value.question_types.map((t, i) => ({
      name: t.name,
      count: Number(t.count || 0),
      percentage: t.percentage,
      color: donutColors[i % donutColors.length],
      gradientTo: donutGradients[i % donutGradients.length],
      chipColor: ['primary', '#0d9488', '#d97706', 'secondary'][i % 4],
    }))
  }
  return [
    { name: 'اختيار واحد', count: 0, percentage: 0, color: donutColors[0], gradientTo: donutGradients[0], chipColor: 'primary' },
    { name: 'صح وخطأ', count: 0, percentage: 0, color: donutColors[1], gradientTo: donutGradients[1], chipColor: '#0d9488' },
  ]
})

const questionTypesSeries = computed(() =>
  questionTypes.value.map((t) => Number(t.count || 0))
)

const questionTypesOptions = computed(() => ({
  chart: {
    type: 'donut',
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
  },
  theme: { mode: isDark.value ? 'dark' : 'light' },
  labels: questionTypes.value.map((t) => t.name),
  colors: questionTypes.value.map((t) => t.color),
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'diagonal1',
      shadeIntensity: 0.16,
      gradientToColors: questionTypes.value.map((t) => t.gradientTo),
      opacityFrom: 0.96,
      opacityTo: 0.9,
    },
  },
  stroke: { show: true, width: 3, colors: [isDark.value ? '#1e293b' : '#ffffff'] },
  dataLabels: { enabled: false },
  legend: { show: false },
  plotOptions: {
    pie: {
      donut: {
        size: '73%',
        labels: {
          show: true,
          name: {
            show: true,
            fontSize: '11px',
            color: isDark.value ? '#94a3b8' : '#64748b',
            offsetY: 16,
          },
          value: {
            show: true,
            fontSize: '21px',
            fontWeight: 800,
            color: isDark.value ? '#f8fafc' : '#0f172a',
            offsetY: -12,
            formatter: (v) => formatNum(v),
          },
          total: {
            show: true,
            label: 'إجمالي الأسئلة',
            fontSize: '11px',
            fontWeight: 700,
            color: isDark.value ? '#94a3b8' : '#64748b',
            formatter: () => formatNum(stats.value.totalQuestions),
          },
        },
      },
    },
  },
  tooltip: {
    theme: isDark.value ? 'dark' : 'light',
    y: {
      formatter: (val, opts) => {
        const item = questionTypes.value[opts?.seriesIndex]
        return item ? `${formatNum(val)} سؤال (${item.percentage}%)` : `${formatNum(val)} سؤال`
      },
    },
  },
}))

// ==================== Difficulty & Bloom ====================
const difficultyDistribution = computed(() => {
  if (dashboardData.value?.difficulty_distribution?.length > 0) {
    return dashboardData.value.difficulty_distribution
  }
  return [
    { key: 1, name: 'سهل', color: '#0d9488', count: 0, percentage: 0 },
    { key: 2, name: 'متوسط', color: '#0174c8', count: 0, percentage: 0 },
    { key: 3, name: 'صعب', color: '#d97706', count: 0, percentage: 0 },
  ]
})

const bloomDistribution = computed(() => {
  if (dashboardData.value?.bloom_distribution?.length > 0) {
    return dashboardData.value.bloom_distribution
  }
  const bloomColors = {
    'تذكر': '#37adf9',
    'فهم': '#0174c8',
    'تطبيق': '#0d9488',
    'تحليل': '#14b8a6',
    'تقييم': '#d97706',
    'ابتكار': '#064f86',
  }
  return ['تذكر', 'فهم', 'تطبيق', 'تحليل', 'تقييم', 'ابتكار'].map((name) => ({
    name,
    count: 0,
    color: bloomColors[name] || '#64748b',
    percentage: 0,
  }))
})

const getBloomIcon = (name) => {
  const icons = {
    'تذكر': 'mdi-book-open-outline',
    'فهم': 'mdi-lightbulb-outline',
    'تطبيق': 'mdi-cog-outline',
    'تحليل': 'mdi-chart-pie',
    'تقييم': 'mdi-scale-balance',
    'ابتكار': 'mdi-creation',
  }
  return icons[name] || 'mdi-brain'
}

// ==================== Recent Questions & Real Audit Activities ====================
const recentQuestions = computed(() => dashboardData.value?.recent_questions || [])

const recentActivities = computed(() => {
  const backendLogs = dashboardData.value?.recent_activities || []
  if (backendLogs.length > 0) {
    return backendLogs.map((log) => ({
      id: log.id,
      action: log.action,
      action_badge: log.action_badge,
      user: log.user,
      time: log.timestamp ? getRelativeTime(log.timestamp) : log.time,
      color: log.color || 'primary',
    }))
  }
  return []
})

const topContributors = computed(() => {
  const list = dashboardData.value?.top_contributors || []
  return list.map((c) => ({
    ...c,
    questionsCount: c.questions_count ?? c.questionsCount,
    avatarColor: c.avatar_color ?? c.avatarColor ?? '#0174c8',
  }))
})

const contributorsTotal = computed(() => topContributors.value.reduce((a, c) => a + Number(c.questionsCount || 0), 0))
const contributorMax = computed(() => Math.max(...topContributors.value.map((c) => Number(c.questionsCount || 0)), 1))
const contributorShare = (c) => (contributorsTotal.value ? Math.round((Number(c.questionsCount || 0) / contributorsTotal.value) * 1000) / 10 : 0)
const contributorBar = (c) => Math.max((Number(c.questionsCount || 0) / contributorMax.value) * 100, 4)

const getRelativeTime = (timestamp) => {
  if (!timestamp) return 'منذ قليل'
  const date = new Date(timestamp)
  if (isNaN(date.getTime())) return 'منذ قليل'
  const diffMs = Date.now() - date.getTime()
  const diffMins = Math.floor(diffMs / (1000 * 60))
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60))
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24))

  if (diffMins < 1) return 'الآن'
  if (diffMins < 60) return `منذ ${diffMins} دقيقة`
  if (diffHours < 24) return `منذ ${diffHours} ساعة`
  if (diffDays < 7) return `منذ ${diffDays} يوم`
  return date.toLocaleDateString('ar-EG')
}

const getStatusColor = (status) => {
  const colors = {
    'معتمد': '#0d9488',
    'قيد المراجعة': '#d97706',
    'مرفوض': 'secondary',
    'مسودة': 'secondary',
  }
  return colors[status] || 'secondary'
}

const getStatusIcon = (status) => {
  const icons = {
    'معتمد': 'mdi-check-circle',
    'قيد المراجعة': 'mdi-clock-outline',
    'مرفوض': 'mdi-close-circle',
    'مسودة': 'mdi-pencil-outline',
  }
  return icons[status] || 'mdi-file-outline'
}

const getStatusText = (status) => status || 'مسودة'

const statusHex = (status) => ({ 'معتمد': '#0d9488', 'قيد المراجعة': '#d97706', 'مرفوض': '#64748b', 'مسودة': '#64748b' }[status] || '#64748b')

const activityHex = (color) => ({
  teal: '#0d9488',
  amber: '#d97706',
  primary: '#0174c8',
  'brand-deep': '#064f86',
  'brand-mid': '#1b9ef3',
  slate: '#64748b',
}[color] || '#0174c8')

const activityIcon = (badge) => ({
  'اعتماد': 'mdi-check-decagram-outline',
  'إنشاء': 'mdi-plus-circle-outline',
  'استيراد جماعي': 'mdi-database-import-outline',
  'تقديم للمراجعة': 'mdi-send-check-outline',
  'استنساخ': 'mdi-content-copy',
  'تعديل': 'mdi-pencil-outline',
  'طباعة': 'mdi-printer-check',
  'مزامنة': 'mdi-sync',
  'إرجاع للمرحلة السابقة': 'mdi-undo-variant',
  'إلغاء اعتماد': 'mdi-shield-refresh-outline',
  'رفض': 'mdi-close-circle-outline',
  'حذف': 'mdi-trash-can-outline',
}[badge] || 'mdi-shield-check-outline')
</script>

<style scoped>
/* ===== Core Theme Compatible ===== */
.dashboard-wrapper {
  color: rgb(var(--v-theme-on-surface));
}

.cursor-pointer {
  cursor: pointer;
}

/* ===== Stat Glass Cards (Compact) ===== */
.stat-glass-card {
  background: rgb(var(--v-theme-surface)) !important;
  border-radius: 16px !important;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow:
    0 8px 24px -6px rgba(15, 23, 42, 0.09),
    0 2px 8px -2px rgba(15, 23, 42, 0.05) !important;
  transition: all 0.28s cubic-bezier(0.4, 0, 0.2, 1);
}

.stat-glass-card:hover {
  transform: translateY(-3px);
  box-shadow:
    0 16px 32px -8px rgba(1, 116, 200, 0.14),
    0 6px 14px -4px rgba(15, 23, 42, 0.08) !important;
  border-color: rgba(1, 116, 200, 0.24);
}

.stat-icon-wrapper {
  width: 46px;
  height: 46px;
  border-radius: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stat-glass-card.stat-compact {
  padding: 18px 20px !important;
}

.stat-compact .stat-value {
  font-size: 1.55rem !important;
  line-height: 1.25;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.stat-compact .stat-label {
  font-size: 0.84rem !important;
  font-weight: 600;
  margin-top: 2px;
}

.stat-compact .stat-footer {
  font-size: 0.76rem !important;
  gap: 6px;
  margin-top: 12px !important;
  padding-top: 12px !important;
}

/* ===== Main Cards ===== */
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border-radius: 18px !important;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow:
    0 12px 30px -8px rgba(15, 23, 42, 0.10),
    0 4px 12px -3px rgba(15, 23, 42, 0.06) !important;
  transition: box-shadow 0.28s cubic-bezier(0.4, 0, 0.2, 1), border-color 0.28s ease;
}

.main-card:hover {
  box-shadow:
    0 18px 38px -10px rgba(15, 23, 42, 0.14),
    0 6px 16px -4px rgba(1, 116, 200, 0.08) !important;
  border-color: rgba(1, 116, 200, 0.18);
}

/* ===== Segmented Control Switcher & Main Tabs ===== */
.segmented-control {
  display: flex;
  background: rgb(var(--v-theme-background));
  padding: 4px;
  border-radius: 12px;
  gap: 2px;
}

.segmented-control button {
  border: none;
  background: transparent;
  padding: 6px 14px;
  font-size: 0.82rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.7);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.segmented-control button.active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
}

.dashboard-main-tabs button {
  padding: 8px 16px;
  font-weight: 700;
}

.tab-alert-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 18px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(217, 119, 6, 0.14);
  color: #d97706;
  font-size: 0.7rem !important;
  font-weight: 800;
}

.sector-segmented {
  flex-wrap: wrap;
}

.sector-pill-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
}

/* ===== Bar Chart ===== */
.modern-bar-chart {
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
  width: 100%;
  height: 240px;
  gap: 12px;
}

.modern-bar-group {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  height: 100%;
  justify-content: flex-end;
}

.bar-badge {
  font-size: 0.78rem;
  margin-bottom: 6px;
}

.bar-track {
  width: 100%;
  max-width: 44px;
  height: 100%;
  display: flex;
  align-items: flex-end;
  background: rgb(var(--v-theme-background));
  border-radius: 10px 10px 4px 4px;
  overflow: hidden;
}

.bar-fill {
  width: 100%;
  border-radius: 10px 10px 4px 4px;
  position: relative;
  transition: height 1s cubic-bezier(0.4, 0, 0.2, 1);
  animation: growUp 1s ease-out forwards;
}

.bar-glow {
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 40%;
  background: linear-gradient(180deg, rgba(255,255,255,0.3) 0%, transparent 100%);
}

@keyframes growUp {
  from { transform: scaleY(0); transform-origin: bottom; }
  to   { transform: scaleY(1); transform-origin: bottom; }
}

.bar-title {
  margin-top: 8px;
  text-align: center;
  max-width: 78px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ===== Donut Chart ===== */
.donut-chart-box {
  position: relative;
  width: 180px;
  height: 180px;
}

.donut-svg {
  width: 100%;
  height: 100%;
  transform: rotate(-90deg);
}

.donut-ring-segment {
  stroke-linecap: round;
  transition: all 0.5s ease;
}

.donut-center-content {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  text-align: center;
}

.legend-item {
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.12);
  transition: all 0.2s ease;
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

/* ===== Gauges & Bloom ===== */
.gauge-row {
  background: rgb(var(--v-theme-background));
  padding: 12px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.bloom-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 12px;
}

.bloom-card {
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.03);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.bloom-card:hover {
  background: rgb(var(--v-theme-surface));
  border-color: rgba(var(--v-border-color), 0.25);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.06);
  transform: translateY(-3px);
}

.bloom-icon-box {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.bg-brand-soft { background: rgba(1, 116, 200, 0.10) !important; }
.bg-teal-soft  { background: rgba(13, 148, 136, 0.11) !important; }
.bg-amber-soft { background: rgba(217, 119, 6, 0.11) !important; }
.bg-slate-soft { background: rgba(100, 116, 139, 0.10) !important; }
.text-brand-primary { color: #0174c8 !important; }
.text-brand-teal    { color: #0d9488 !important; }
.text-brand-amber   { color: #d97706 !important; }
.text-brand-deep    { color: rgb(var(--v-theme-on-surface)) !important; }

/* ===== Question Row ===== */
.question-item-row {
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.03);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.question-item-row:hover {
  background: rgb(var(--v-theme-surface));
  border-color: rgba(var(--v-border-color), 0.25);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.06);
  transform: translateY(-3px);
}

/* ===== Timeline Activity ===== */
.activity-timeline {
  display: flex;
  flex-direction: column;
}

.activity-dot-wrapper {
  display: flex;
  align-items: flex-start;
  padding-top: 4px;
}

.activity-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.bg-primary     { background-color: #0174c8; }
.bg-teal        { background-color: #0d9488; }
.bg-amber       { background-color: #d97706; }
.bg-brand-deep  { background-color: #064f86; }
.bg-brand-mid   { background-color: #1b9ef3; }
.bg-brand-light { background-color: #7cc9fd; }
.bg-slate       { background-color: #94a3b8; }

/* ===== Leaderboard ===== */
.contributor-rank-card {
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.03);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.contributor-rank-card:hover {
  background: rgb(var(--v-theme-surface));
  border-color: rgba(var(--v-border-color), 0.25);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.06);
  transform: translateY(-3px);
}

.rank-badge {
  font-size: 1.2rem;
}
/* ===== Recent Questions Timeline ===== */
.rq-timeline {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-inline-start: 6px;
}

.rq-timeline::before {
  content: '';
  position: absolute;
  inset-block: 8px;
  inset-inline-start: 17px;
  width: 2px;
  background: rgba(var(--v-border-color), 0.14);
}

.rq-item {
  position: relative;
  display: flex;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 14px;
  border: 1px solid transparent;
  transition: all 0.2s ease;
}

.rq-item:hover {
  background: rgb(var(--v-theme-background));
  border-color: rgba(var(--v-border-color), 0.14);
}

.rq-node {
  position: relative;
  z-index: 1;
  width: 24px;
  height: 24px;
  min-width: 24px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 0 4px rgb(var(--v-theme-surface));
}

.rq-body {
  flex: 1;
  min-width: 0;
}

.rq-title {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  line-height: 1.5;
}

.rq-sub {
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rq-status {
  flex-shrink: 0;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 0.72rem !important;
  font-weight: 700;
}

.rq-tag {
  padding: 1px 8px;
  border-radius: 6px;
  font-size: 0.7rem !important;
  font-weight: 600;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: rgba(var(--v-theme-on-surface), 0.72);
}

.rq-time {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-inline-start: auto;
  font-size: 0.7rem !important;
  color: rgba(var(--v-theme-on-surface), 0.55);
}
/* ===== Contributors ===== */
.contributors-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 14px;
}

.contrib-card {
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.12);
  transition: all 0.25s ease;
}

.contrib-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.06);
  background: rgb(var(--v-theme-surface));
}

.contrib-card.is-first {
  border-color: rgba(217, 119, 6, 0.4);
  background: linear-gradient(180deg, rgba(217, 119, 6, 0.07), transparent 60%), rgb(var(--v-theme-background));
}

.contrib-avatar-wrap {
  position: relative;
}

.contrib-rank {
  position: absolute;
  bottom: -4px;
  inset-inline-end: -4px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.7rem !important;
  font-weight: 800;
  color: #fff;
  box-shadow: 0 0 0 2px rgb(var(--v-theme-surface));
  background: #94a3b8;
}

.contrib-rank.rank-1 { background: #d97706; }
.contrib-rank.rank-2 { background: #64748b; }
.contrib-rank.rank-3 { background: #0174c8; }

.contrib-count {
  font-size: 1.5rem !important;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.contrib-track {
  height: 6px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  overflow: hidden;
}

.contrib-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.6s cubic-bezier(0.4, 0, 0.2, 1);
}
</style>

<style>
/* Soft off-white pearl canvas in Light Mode & full dark canvas in Dark Mode */
.dashboard-wrapper {
  margin: -16px; padding: 16px; min-height: calc(100% + 32px);
}
@media (min-width: 960px) {
  .dashboard-wrapper { margin: -24px; padding: 24px; min-height: calc(100% + 48px); }
}
.app-body-container:has(.dashboard-wrapper.is-light-mode) { background-color: #eef2f8 !important; }
.dashboard-wrapper.is-light-mode { background: linear-gradient(180deg, #eef2f8 0%, #f4f7fc 100%); }
.dashboard-wrapper.is-light-mode .main-card,
.dashboard-wrapper.is-light-mode .stat-glass-card {
  background: linear-gradient(180deg, #ffffff 0%, #fbfdff 100%) !important;
  border: 1px solid #dce4f0 !important;
  box-shadow: 0 10px 26px -8px rgba(15, 23, 42, 0.11), 0 3px 10px -2px rgba(15, 23, 42, 0.06) !important;
}
.dashboard-wrapper.is-light-mode .main-card:hover,
.dashboard-wrapper.is-light-mode .stat-glass-card:hover {
  border-color: #bfd3ec !important;
  box-shadow: 0 16px 34px -10px rgba(1, 116, 200, 0.14), 0 5px 14px -3px rgba(15, 23, 42, 0.08) !important;
}
.dashboard-wrapper.is-light-mode .segmented-control,
.dashboard-wrapper.is-light-mode .legend-item,
.dashboard-wrapper.is-light-mode .legend-row,
.dashboard-wrapper.is-light-mode .bloom-chip,
.dashboard-wrapper.is-light-mode .env-step-card:not(.is-active),
.dashboard-wrapper.is-light-mode .exam-row-card,
.dashboard-wrapper.is-light-mode .contrib-card:not(.is-first),
.dashboard-wrapper.is-light-mode .rq-item:hover {
  background-color: #f3f6fb !important; border-color: #e2e8f2 !important;
}
.app-body-container:has(.dashboard-wrapper.is-dark-mode) { background-color: rgb(var(--v-theme-background)) !important; }
.dashboard-wrapper.is-dark-mode { background: rgb(var(--v-theme-background)); }
.dashboard-wrapper.is-dark-mode .main-card,
.dashboard-wrapper.is-dark-mode .stat-glass-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(255, 255, 255, 0.09) !important;
  box-shadow: 0 12px 28px -8px rgba(0, 0, 0, 0.45), 0 4px 10px -2px rgba(0, 0, 0, 0.30) !important;
}
</style>
