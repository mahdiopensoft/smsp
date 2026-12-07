<template>
  <div class="exam-archive-page">

    <!-- VIEW 1: LIST -->
    <div v-if="!selectedExam">
      <!-- Dedicated Official Screen Header (Ready Models Archive Only) -->
      <div
        v-if="isReadyModelsArchive"
        class="main-card rounded-2xl pa-4 px-5 mb-5 d-flex align-center gap-3"
      >
        <v-avatar color="teal-darken-1" variant="tonal" size="44" class="rounded-xl">
          <v-icon size="24">mdi-file-excel-box</v-icon>
        </v-avatar>
        <div>
          <h1 class="text-h6 font-weight-black mb-0">
            أرشيف وإدارة النماذج الجاهزة (Excel / حزم الوزارة)
          </h1>
          <div class="text-caption text-medium-emphasis mt-0.5">
            إدارة كاملة للنماذج الوزارية المرفوعة: مراجعة النماذج، الاعتماد والتسكين، توزيع المظاريف، الطباعة والملصقات، والتوزيع.
          </div>
        </div>
      </div>

      <!-- Filters -->
      <filter-fields :label="isReadyModelsArchive ? 'خيارات تصفية والبحث في النماذج الجاهزة' : 'خيارات تصفية والبحث في أرشيف الاختبارات'" class="main-card border-0 pa-5 rounded-2xl mb-6">
        <v-row dense class="align-center">
          <!-- Institution Type Selector (مدارس / جامعات / معاهد) -->
          <auto-list
            v-model="filterInstitutionType"
            name="LocalTextOption"
            :objects="institutionTypeOptions"
            cols="3"
            label="نوع المؤسسة التعليمية"
            icon="domain"
            :add="false"
            @update:model-value="onInstitutionTypeChange"
          />

          <!-- الظهور مشروط باختيار نوع المؤسسة: مدارس أو جامعات أو معاهد -->
          <template v-if="filterInstitutionType">
            <!-- 🏫 School Filters -->
            <template v-if="filterInstitutionType === 'school'">
              <auto-list
                v-model="filterStage"
                name="Stage"
                placeholder="المرحلة الدراسية"
                cols="3"
                :add="false"
                @update:model-value="onStageChange"
              />
              <auto-list
                v-model="filterClassTrack"
                name="ClassTrackByStage"
                :param="filterStage"
                placeholder="الصف والمسار"
                cols="3"
                :add="false"
                :disabled="!filterStage"
              />
              <auto-list
                v-model="filterSubject"
                name="Subject"
                :param="subjectFilterParam"
                placeholder="المادة الدراسية"
                cols="3"
                :add="false"
              />
            </template>

            <!-- 🎓 University Filters -->
            <template v-if="filterInstitutionType === 'university'">
              <auto-list
                v-model="filterCollege"
                name="College"
                placeholder="الكلية الجامعية"
                cols="3"
                :add="false"
                @update:model-value="onCollegeChange"
              />
              <auto-list
                v-model="filterDepartment"
                name="DepartmentByCollege"
                :param="filterCollege"
                placeholder="القسم الأكاديمي"
                cols="3"
                :add="false"
                :disabled="!filterCollege"
                @update:model-value="filterSpecialization = null"
              />
              <auto-list
                v-model="filterSpecialization"
                name="Specialization"
                :param="filterDepartment"
                placeholder="التخصص والبرنامج"
                cols="3"
                :add="false"
                :disabled="!filterDepartment"
              />
              <auto-list
                v-model="filterSemesterSubject"
                name="SemesterSubject"
                :param="filterSpecialization"
                placeholder="مقرر الفصل الجامعي"
                cols="3"
                :add="false"
              />
            </template>

            <!-- 🏢 Institute Filters -->
            <template v-if="filterInstitutionType === 'institute'">
              <auto-list
                v-model="filterInstituteField"
                name="InstituteField"
                placeholder="المجال المهني"
                cols="3"
                :add="false"
                @update:model-value="() => { filterInstituteEducationSystem = null; filterInstituteSpecialization = null; filterInstituteCurriculum = null; filterInstituteSubject = null; }"
              />
              <auto-list
                v-model="filterInstituteEducationSystem"
                name="InstituteEducationSystem"
                :param="filterInstituteField"
                placeholder="نظام التعليم"
                cols="3"
                :add="false"
                :disabled="!filterInstituteField"
                @update:model-value="() => { filterInstituteSpecialization = null; filterInstituteCurriculum = null; filterInstituteSubject = null; }"
              />
              <auto-list
                v-model="filterInstituteSpecialization"
                name="InstituteSpecialization"
                :param="filterInstituteSpecParam"
                placeholder="التخصص المهني"
                cols="3"
                :add="false"
                :disabled="!filterInstituteEducationSystem"
                @update:model-value="() => { filterInstituteCurriculum = null; filterInstituteSubject = null; }"
              />
              <auto-list
                v-model="filterInstituteCurriculum"
                name="InstituteCurriculum"
                :param="filterInstituteSpecialization"
                placeholder="الخطة الدراسية"
                cols="3"
                :add="false"
                :disabled="!filterInstituteSpecialization"
                @update:model-value="filterInstituteSubject = null"
              />
              <auto-list
                v-model="filterInstituteSubject"
                name="InstituteSubject"
                :param="filterInstituteCurriculum"
                placeholder="المادة التدريبية"
                cols="3"
                :add="false"
                :disabled="!filterInstituteCurriculum"
              />
            </template>
          </template>

          <!-- Exam Period Filter -->
          <auto-list
            v-model="filterPeriod"
            name="Period"
            placeholder="الفترة الامتحانية"
            cols="3"
            :add="false"
          />

          <!-- Filter Actions -->
          <v-col cols="auto" class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="show"
              label="عرض"
              color="primary"
              class="font-weight-bold px-6 mb-6"
              :click="applyFilters"
            />
            <custom-btn
              type="cancel_filter"
              label="إلغاء الفلترة"
              variant="tonal"
              color="error"
              class="font-weight-bold mb-6"
              :click="resetFilters"
            />
          </v-col>
        </v-row>
      </filter-fields>

      <!-- Table -->
      <div class="main-card rounded-2xl overflow-hidden mb-8">
        <custom-data-table :headers="headers" :items="items" :getData="getData" :customLoading="loading"
          class="bg-transparent" :hasFilter="false" :log="false" :restore="false"
          :actionList="(item) => [
            { title_ar: 'استعراض وإدارة النماذج', title_en: 'View Exam Models', click: () => $router.push({ path: '/exams-models', query: { examId: item.id } }) },
            ...(!item.is_approved ? (
              item.creation_mode === 'imported_models' ? [
                { title_ar: 'إضافة دفعة نماذج (Excel)', title_en: 'Append Excel Models', click: () => $router.push({ path: '/question-bank-import', query: { mode: 'ready-models', examId: item.id, examTitle: item.title } }) },
                { title_ar: 'اعتماد وتسكين الطلاب', title_en: 'Approve & Freeze Models', click: () => confirmApproveExam(item) },
              ] : [
                { title_ar: 'اعتماد وتسكين الطلاب', title_en: 'Approve Exam', click: () => confirmApproveExam(item) },
                { title_ar: 'تعديل الاختبار ومسودته', title_en: 'Edit Exam', click: () => editExam(item) },
              ]
            ) : [
              ...(item.creation_mode === 'imported_models' ? [
                { title_ar: 'الانتقال لمركز الطباعة والمظاريف', title_en: 'Open Print Center', click: () => $router.push({ path: '/omr-print-registry', query: { examId: item.id } }) },
                { title_ar: 'المظاريف والطباعة (داخل الأرشيف)', title_en: 'Envelopes & Printing', click: () => openDashboard(item, 3) },
              ] : [
                { title_ar: 'توزيع وتصدير الاختبار', title_en: 'Dispatch Exam', click: () => $router.push({ path: '/exam-dispatch', query: { examId: item.id } }) },
                ...(item.active_distribution ? [
                  { title_ar: 'الانتقال لمركز الطباعة', title_en: 'Open Print Center', click: () => $router.push({ path: '/omr-print-registry', query: { examId: item.id } }) },
                ] : []),
              ]),
              { title_ar: 'إلغاء الاعتماد (إعادة لمسودة)', title_en: 'Unapprove Exam', click: () => confirmUnapproveExam(item) },
            ]),
            { title_ar: 'تفاصيل الاختبار والمناطق', title_en: 'Exam Details', click: () => openExamDetailsModal(item) },
          ]">
          <template v-slot:header-actions>
            <custom-btn
              v-if="!isReadyModelsArchive"
              type="add"
              label="توليد اختبار جديد"
              icon="mdi-plus-circle-outline"
              color="primary"
              class="font-weight-bold"
              :click="() => $router.push('/exams-create')"
            />
            <custom-btn
              v-else
              type="add"
              label="رفع نماذج جاهزة جديدة"
              icon="mdi-file-excel-box"
              color="teal-darken-1"
              class="font-weight-bold"
              :click="() => $router.push({ path: '/question-bank-import', query: { mode: 'ready-models' } })"
            />
          </template>
          <template v-slot:item-slot="{ item, key }">

            <template v-if="key === 'title'">
              <div class="py-1">
                <div class="d-flex align-center gap-2 flex-wrap">
                  <span class="font-weight-bold text-subtitle-2">{{ item.title }}</span>
                  <v-chip
                    size="x-small"
                    :color="item.creation_mode === 'imported_models' ? 'teal-darken-1' : 'indigo'"
                    variant="tonal"
                    class="font-weight-bold"
                  >
                    <v-icon start size="12">{{ item.creation_mode === 'imported_models' ? 'mdi-file-excel-outline' : 'mdi-database-outline' }}</v-icon>
                    {{ item.creation_mode === 'imported_models' ? 'نماذج جاهزة (Excel)' : 'مولّد من البنك' }}
                  </v-chip>
                </div>
                <div class="text-caption text-medium-emphasis">{{ item.subjectName }}</div>
              </div>
            </template>

            <template v-else-if="key === 'institutionType'">
              <div class="d-flex align-center justify-center text-body-2">
                <span>{{ item.institutionTypeFullLabel }}</span>
              </div>
            </template>

            <template v-else-if="key === 'versionCode'">
              <template v-if="item.versionsList && item.versionsList.length > 5">
                <v-chip
                  size="small"
                  color="primary"
                  variant="tonal"
                  class="font-weight-bold cursor-pointer"
                  @click="$router.push({ path: '/exams-models', query: { examId: item.id } })"
                >
                  {{ item.versionsList.length }} نموذجاً ({{ item.versionsList[0].versionCode }} .. {{ item.versionsList[item.versionsList.length - 1].versionCode }})
                </v-chip>
              </template>
              <span v-else-if="item.versionsList && item.versionsList.length > 0" class="text-body-2 font-mono font-weight-medium">
                {{ item.versionsList.map(v => v.versionCode).join('، ') }}
              </span>
              <span v-else class="text-medium-emphasis">-</span>
            </template>

            <template v-else-if="key === 'questionsCount'">
              <span class="text-body-2">
                {{ item.questionsCount }} سؤال
              </span>
            </template>

            <template v-else-if="key === 'is_approved'">
              <v-chip
                size="small"
                :color="item.is_approved ? 'success' : 'amber-darken-2'"
                variant="tonal"
                class="font-weight-bold"
              >
                {{ item.is_approved ? 'معتمد' : 'بانتظار الاعتماد' }}
              </v-chip>
            </template>

            <template v-else-if="key === 'studentsCount'">
              <div class="d-flex align-center justify-center text-body-2" style="color: #000000 !important;">
                <span>{{ item.studentsCount || 0 }} طالب</span>
              </div>
            </template>

          </template>
        </custom-data-table>
      </div>
    </div>

    <!-- VIEW 2: OFFICIAL EXAM WORKSPACE & SEATING ROSTER -->
    <div v-else class="dash-workspace">
      <!-- Top Official Workspace Header -->
      <div class="dash-header-card mb-5">
        <!-- Breadcrumb & Status Row -->
        <div class="dash-breadcrumb-bar">
          <div class="d-flex align-center gap-2 flex-wrap">
            <button type="button" class="dash-back-link" @click="closeDashboard">
              <v-icon size="16">mdi-arrow-right</v-icon>
              <span>{{ isReadyModelsArchive ? 'أرشيف النماذج الجاهزة' : 'أرشيف الاختبارات' }}</span>
            </button>
            <span class="dash-crumb-sep">/</span>
            <span class="dash-crumb-code font-mono">{{ selectedExam.uniqueCode || `#${selectedExam.id}` }}</span>
            <span
              class="exam-status-pill ms-1"
              :class="selectedExam.is_approved ? 'is-approved' : 'is-draft'"
            >
              <span class="exam-status-dot" />
              {{ selectedExam.is_approved ? 'معتمد رسمياً' : 'مسودة' }}
            </span>
          </div>

          <span class="dash-mode-text">
            {{ selectedExam.creation_mode === 'imported_models' ? 'نماذج جاهزة (Excel)' : 'مولّد من بنك الأسئلة' }}
          </span>
        </div>

        <!-- Title & Restrained Actions Row -->
        <div class="dash-header-main">
          <div class="min-w-0">
            <h1 class="dash-title">{{ selectedExam.title }}</h1>
            <div class="dash-meta-line">
              <span>{{ selectedExam.subjectName || '—' }}</span>
              <template v-if="examDashboardData?.classTrack?.name || selectedExam.classTrackName">
                <span class="dash-meta-dot">•</span>
                <span>{{ examDashboardData?.classTrack?.name || selectedExam.classTrackName }}</span>
              </template>
              <template v-if="selectedExam.yearName && selectedExam.yearName !== '-'">
                <span class="dash-meta-dot">•</span>
                <span>{{ selectedExam.yearName }}</span>
              </template>
              <span class="dash-meta-dot">•</span>
              <span>{{ (selectedExam.versionsList || []).length }} نموذج</span>
              <span class="dash-meta-dot">•</span>
              <span>{{ totalStudentsCount || studentsTableItems.pagination?.count || 0 }} طالب مسكّن</span>
            </div>
          </div>

          <div class="d-flex align-center gap-2 flex-wrap flex-shrink-0">
            <v-btn
              v-if="!selectedExam.is_approved"
              variant="flat"
              color="primary"
              size="small"
              rounded="lg"
              class="font-weight-bold px-4"
              prepend-icon="mdi-check-decagram-outline"
              :loading="approvingExamId === selectedExam.id"
              @click="confirmApproveExam(selectedExam)"
            >
              اعتماد وتسكين الطلاب
            </v-btn>

            <v-btn
              v-if="!selectedExam.is_approved && selectedExam.creation_mode !== 'imported_models'"
              variant="outlined"
              color="secondary"
              size="small"
              rounded="lg"
              class="font-weight-bold"
              :loading="loadingEditId === selectedExam.id"
              prepend-icon="mdi-pencil-outline"
              @click="editExam(selectedExam)"
            >
              تعديل المسودة
            </v-btn>

            <v-menu location="bottom end">
              <template v-slot:activator="{ props }">
                <v-btn
                  v-bind="props"
                  variant="outlined"
                  color="secondary"
                  size="small"
                  rounded="lg"
                  class="font-weight-bold dash-neutral-btn"
                  prepend-icon="mdi-printer-outline"
                  append-icon="mdi-chevron-down"
                >
                  طباعة ومعاينة
                </v-btn>
              </template>
              <v-list density="compact" class="rounded-lg py-1" min-width="200">
                <v-list-item prepend-icon="mdi-file-document-outline" @click="openPrintDialog('questions')">
                  <v-list-item-title class="text-body-2 font-weight-medium">ورقة الأسئلة</v-list-item-title>
                </v-list-item>
                <v-list-item prepend-icon="mdi-key-variant" @click="openPrintDialog('key')">
                  <v-list-item-title class="text-body-2 font-weight-medium">مفتاح الإجابة الرسمي</v-list-item-title>
                </v-list-item>
                <v-list-item prepend-icon="mdi-checkbox-marked-circle-outline" @click="openPrintDialog('sheets')">
                  <v-list-item-title class="text-body-2 font-weight-medium">أوراق التظليل (OMR)</v-list-item-title>
                </v-list-item>
              </v-list>
            </v-menu>

            <v-btn
              variant="tonal"
              color="primary"
              size="small"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-scanner"
              :to="`/omr-exams?open_exam_id=${selectedExam.id}`"
            >
              التصحيح الآلي (OMR)
            </v-btn>
          </div>
        </div>
      </div>

      <!-- Main Workspace Card with Clean Underline Tabs -->
      <div class="dash-workspace-card">
        <v-tabs
          v-model="dashboardTab"
          color="primary"
          align-tabs="start"
          density="comfortable"
          class="dash-tabs-bar px-4"
        >
          <v-tab :value="0" class="dash-tab-item">
            معلومات الاختبار
          </v-tab>
          <v-tab :value="1" class="dash-tab-item">
            النماذج والأسئلة
            <span v-if="(selectedExam.versionsList || []).length" class="dash-tab-count">
              {{ (selectedExam.versionsList || []).length }}
            </span>
          </v-tab>
          <v-tab :value="2" class="dash-tab-item">
            كشف التسكين والطلاب
            <span
              v-if="(totalStudentsCount || studentsTableItems.pagination?.count || 0) > 0"
              class="dash-tab-count"
            >
              {{ totalStudentsCount || studentsTableItems.pagination?.count || 0 }}
            </span>
          </v-tab>
          <v-tab
            v-if="isReadyModelsArchive || selectedExam?.creation_mode === 'imported_models'"
            :value="3"
            class="dash-tab-item"
          >
            المظاريف والطباعة
          </v-tab>
        </v-tabs>

        <v-window v-model="dashboardTab">

          <!-- TAB 1: INFO (Official Ministerial Exam Overview) -->
          <v-window-item :value="0">
            <div class="pa-5">
              <v-row>
                <!-- Official Specification Card -->
                <v-col cols="12" lg="7">
                  <div class="exam-doc-card h-100">
                    <div class="exam-doc-card-head">
                      <span class="exam-doc-card-title">
                        <v-icon size="16" class="me-1">mdi-file-certificate-outline</v-icon>
                        البطاقة الرسمية للاختبار
                      </span>
                      <span class="exam-doc-card-subtitle">
                        {{ selectedExam.creation_mode === 'imported_models' ? 'نماذج جاهزة (Excel)' : 'مولّد من بنك الأسئلة' }}
                      </span>
                    </div>

                    <v-table density="compact" class="official-spec-table bg-transparent">
                      <tbody>
                        <tr>
                          <td class="spec-label">المادة الدراسية</td>
                          <td class="spec-value font-weight-bold">{{ selectedExam.subjectName || '—' }}</td>
                          <td class="spec-label">الصف والمسار</td>
                          <td class="spec-value font-weight-bold">
                            {{ examDashboardData?.classTrack?.name || selectedExam.classTrackName || '—' }}
                          </td>
                        </tr>
                        <tr>
                          <td class="spec-label">عدد النماذج</td>
                          <td class="spec-value font-weight-bold">
                            {{ (selectedExam.versionsList || []).length }} نموذج
                            <span v-if="(selectedExam.versionsList || []).length" class="text-caption font-mono text-medium-emphasis ms-1">
                              ({{ formatVersionsRange(selectedExam) }})
                            </span>
                          </td>
                          <td class="spec-label">الأسئلة / النموذج</td>
                          <td class="spec-value font-weight-bold">{{ selectedExam.questionsCount || 0 }} سؤال</td>
                        </tr>
                        <tr>
                          <td class="spec-label">الطلاب المسكّنون</td>
                          <td class="spec-value font-weight-bold">{{ totalStudentsCount }} طالب</td>
                          <td class="spec-label">حالة الاعتماد</td>
                          <td class="spec-value font-weight-bold">
                            {{ selectedExam.is_approved ? 'معتمد ومجمّد (SHA-256)' : 'مسوّدة بانتظار الاعتماد' }}
                          </td>
                        </tr>
                        <tr>
                          <td class="spec-label">النطاق الجغرافي</td>
                          <td class="spec-value" colspan="3">{{ formatExamGeographicSummary(selectedExam) }}</td>
                        </tr>
                        <tr>
                          <td class="spec-label">توزيع النماذج</td>
                          <td class="spec-value" colspan="3">{{ formatModelsModeLabel(selectedExam) }}</td>
                        </tr>
                      </tbody>
                    </v-table>
                  </div>
                </v-col>

                <!-- Right Card: Difficulty Distribution (Bank) OR Governance & Geographic Readiness (Ready Models) -->
                <v-col cols="12" lg="5">
                  <div class="exam-doc-card h-100">
                    <div class="exam-doc-card-head">
                      <span class="exam-doc-card-title">
                        <v-icon size="16" class="me-1">
                          {{ selectedSetting ? 'mdi-chart-bar' : 'mdi-shield-check-outline' }}
                        </v-icon>
                        {{ selectedSetting ? 'توزيع مستويات الصعوبة' : 'جاهزية التسكين والتغطية الجغرافية' }}
                      </span>
                    </div>

                    <div v-if="selectedSetting" class="pa-4">
                      <div class="mb-4" v-for="diff in difficultyBars" :key="diff.label">
                        <div class="d-flex justify-space-between mb-1">
                          <span class="text-body-2 font-weight-bold">{{ diff.label }}</span>
                          <span class="text-body-2 font-weight-bold font-mono">{{ diff.pct }}%</span>
                        </div>
                        <v-progress-linear :model-value="diff.pct" color="primary" height="8" rounded />
                      </div>
                    </div>

                    <div v-else class="pa-4">
                      <div class="d-flex flex-column gap-3">
                        <div class="dash-check-row">
                          <span class="dash-check-label">تجميد مفاتيح الإجابة (SHA-256)</span>
                          <span class="dash-check-val">
                            <span class="exam-status-dot" :class="selectedExam.is_approved ? 'is-ok' : 'is-wait'" />
                            {{ selectedExam.is_approved ? `${(selectedExam.versionsList || []).length} نموذج مجمّد` : 'بانتظار الاعتماد' }}
                          </span>
                        </div>

                        <div class="dash-check-row">
                          <span class="dash-check-label">تسكين الطلاب على النماذج</span>
                          <span class="dash-check-val">
                            <span class="exam-status-dot" :class="totalStudentsCount > 0 ? 'is-ok' : 'is-wait'" />
                            {{ totalStudentsCount > 0 ? `${totalStudentsCount} طالب مسكّن` : 'غير مسكّن' }}
                          </span>
                        </div>

                        <!-- Clean Geographic Coverage Mini Strip -->
                        <div class="dash-mini-geo-grid">
                          <div class="dash-mini-geo-cell">
                            <div class="dash-mini-geo-val">{{ backendUniqueGovernoratesCount || 0 }}</div>
                            <div class="dash-mini-geo-lbl">محافظة</div>
                          </div>
                          <div class="dash-mini-geo-cell">
                            <div class="dash-mini-geo-val">{{ backendUniqueDirectoratesCount || 0 }}</div>
                            <div class="dash-mini-geo-lbl">مديرية</div>
                          </div>
                          <div class="dash-mini-geo-cell">
                            <div class="dash-mini-geo-val">{{ backendUniqueCentersCount || 0 }}</div>
                            <div class="dash-mini-geo-lbl">مركز امتحاني</div>
                          </div>
                          <div class="dash-mini-geo-cell">
                            <div class="dash-mini-geo-val">{{ backendUniqueSchoolsCount || 0 }}</div>
                            <div class="dash-mini-geo-lbl">مدرسة</div>
                          </div>
                        </div>

                        <div class="d-flex justify-end pt-1" v-if="totalStudentsCount > 0">
                          <v-btn
                            size="small"
                            variant="outlined"
                            color="primary"
                            rounded="lg"
                            class="font-weight-bold"
                            prepend-icon="mdi-account-group-outline"
                            @click="dashboardTab = 2"
                          >
                            الانتقال إلى كشف التسكين
                          </v-btn>
                        </div>
                      </div>
                    </div>
                  </div>
                </v-col>
              </v-row>
            </div>
          </v-window-item>

          <!-- TAB 2: VERSIONS -->
          <v-window-item :value="1">
            <div class="pa-5" style="max-width: 100%; overflow: hidden;">
              <!-- Official Model Switcher Bar (Zero Overflow — scales from 2 to 100+ models) -->
              <div
                v-if="selectedExam.versionsList && selectedExam.versionsList.length"
                class="dash-subbar mb-4"
              >
                <div class="d-flex align-center justify-space-between flex-wrap gap-3">
                  <div class="d-flex align-center gap-2 flex-wrap">
                    <span class="text-caption font-weight-bold text-medium-emphasis">النموذج:</span>
                    <v-btn
                      icon="mdi-chevron-right"
                      size="x-small"
                      variant="outlined"
                      color="secondary"
                      :disabled="activeVersionIndex <= 0"
                      @click="activeVersionIndex = Math.max(0, activeVersionIndex - 1)"
                    />
                    <v-select
                      v-model="activeVersionIndex"
                      :items="modelSelectorItems"
                      item-title="text"
                      item-value="value"
                      density="compact"
                      variant="outlined"
                      hide-details
                      style="min-width: 170px; max-width: 220px;"
                    />
                    <v-btn
                      icon="mdi-chevron-left"
                      size="x-small"
                      variant="outlined"
                      color="secondary"
                      :disabled="activeVersionIndex >= selectedExam.versionsList.length - 1"
                      @click="activeVersionIndex = Math.min(selectedExam.versionsList.length - 1, activeVersionIndex + 1)"
                    />
                    <span class="text-caption font-mono text-medium-emphasis">
                      {{ activeVersionIndex + 1 }} / {{ selectedExam.versionsList.length }}
                    </span>
                  </div>

                  <!-- Sub-tab switch -->
                  <div class="d-flex align-center gap-2 flex-wrap">
                    <v-btn-toggle v-model="versionSubTab" mandatory density="compact" color="primary" variant="outlined" rounded="lg">
                      <v-btn :value="0" size="small" class="font-weight-bold">
                        ورقة الأسئلة
                      </v-btn>
                      <v-btn :value="1" size="small" class="font-weight-bold">
                        مفتاح الإجابة
                      </v-btn>
                    </v-btn-toggle>
                  </div>
                </div>

                <!-- Bounded Horizontal Quick-Jump Rail -->
                <div class="model-pills-rail mt-3 pt-2.5 dash-border-t">
                  <button
                    v-for="(v, idx) in selectedExam.versionsList"
                    :key="v.id || v.versionCode"
                    type="button"
                    class="model-pill-btn"
                    :class="{ 'is-active': activeVersionIndex === idx }"
                    @click="activeVersionIndex = idx"
                  >
                    {{ v.versionCode }}
                  </button>
                </div>
              </div>

              <!-- Model Formal Summary Strip -->
              <div class="dash-model-summary mb-4">
                <div class="d-flex align-center gap-3 flex-wrap">
                  <h4 class="text-subtitle-2 font-weight-bold mb-0">
                    {{ versionSubTab === 0 ? 'ورقة الأسئلة' : 'مفتاح الإجابة المعتمد' }} — نموذج {{ activeVersion?.versionCode || '—' }}
                  </h4>
                  <span class="dash-inline-meta">
                    {{ activeVersion?.questions_count ?? activeVersionQuestions.length }} سؤال
                    • {{ activeVersion?.total_marks ?? versionTotalScore }} درجة
                    <template v-if="selectedExam.is_approved"> • مجمّد SHA-256</template>
                  </span>
                </div>

                <div class="d-flex align-center gap-2 flex-wrap">
                  <v-btn
                    v-if="versionSubTab === 0"
                    size="small"
                    :variant="showCorrectInQuestions ? 'tonal' : 'outlined'"
                    :color="showCorrectInQuestions ? 'primary' : 'secondary'"
                    rounded="lg"
                    class="font-weight-bold"
                    :prepend-icon="showCorrectInQuestions ? 'mdi-eye-check-outline' : 'mdi-eye-outline'"
                    @click="showCorrectInQuestions = !showCorrectInQuestions"
                  >
                    {{ showCorrectInQuestions ? 'إخفاء الإجابات' : 'إظهار الإجابات الصحيحة' }}
                  </v-btn>
                  <v-btn
                    size="small"
                    variant="outlined"
                    color="primary"
                    rounded="lg"
                    class="font-weight-bold"
                    prepend-icon="mdi-printer-outline"
                    @click="openPrintDialog(versionSubTab === 0 ? 'questions' : 'key')"
                  >
                    معاينة وطباعة
                  </v-btn>
                </div>
              </div>

              <div v-if="loadingDashboardVersion" class="exam-doc-card pa-10 text-center">
                <v-progress-circular indeterminate color="primary" size="34" class="mb-3" />
                <div class="text-body-2 font-weight-medium text-medium-emphasis">جاري تحميل أسئلة النموذج...</div>
              </div>

              <v-window v-else v-model="versionSubTab">
                <!-- Question Paper: Clean Formal Ministerial List -->
                <v-window-item :value="0">
                  <div class="exam-doc-card">
                    <div
                      v-for="(q, idx) in activeVersionQuestions"
                      :key="q.id || idx"
                      class="official-q-row"
                    >
                      <div class="d-flex align-start gap-3">
                        <div class="official-q-num">{{ idx + 1 }}</div>
                        <div class="flex-grow-1 min-w-0">
                          <div class="d-flex align-start justify-space-between gap-3">
                            <div class="official-q-stem" v-html="$sanitizeHtml(q.content)" />
                            <span class="official-q-mark flex-shrink-0">
                              {{ q.assignedMark || 1 }} {{ Number(q.assignedMark || 1) === 1 ? 'درجة' : 'درجات' }}
                            </span>
                          </div>

                          <div v-if="q.image" class="mt-2">
                            <img :src="q.image" alt="صورة السؤال" class="official-q-img rounded-lg border" />
                          </div>

                          <div
                            v-if="q.options && q.options.length"
                            class="official-options-grid mt-2"
                            :class="q.options.length <= 2 ? 'is-tf' : 'is-mcq'"
                          >
                            <div
                              v-for="(opt, oIdx) in q.options"
                              :key="oIdx"
                              class="official-option-item"
                              :class="{ 'is-correct': showCorrectInQuestions && opt.isTrue }"
                            >
                              <span class="official-opt-letter">{{ ['أ', 'ب', 'ج', 'د'][oIdx] || (oIdx + 1) }}</span>
                              <span class="official-opt-text">{{ opt.text }}</span>
                              <v-icon
                                v-if="showCorrectInQuestions && opt.isTrue"
                                size="15"
                                color="success"
                                class="ms-auto flex-shrink-0"
                              >
                                mdi-check-circle
                              </v-icon>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>

                    <div v-if="activeVersionQuestions.length === 0" class="text-center text-medium-emphasis pa-8">
                      لا توجد أسئلة لهذا النموذج
                    </div>
                  </div>
                </v-window-item>

                <!-- Answer Key: Quick Reference Grid + Detailed Table -->
                <v-window-item :value="1">
                  <div class="exam-doc-card">
                    <!-- Quick Control Answer Matrix -->
                    <div v-if="activeVersionQuestions.length" class="pa-4 dash-tinted-head dash-border-b">
                      <div class="text-caption font-weight-bold text-medium-emphasis mb-2">
                        ملخص مفتاح التصحيح السريع — نموذج {{ activeVersion?.versionCode }}
                      </div>
                      <div class="answer-key-matrix">
                        <div v-for="(q, idx) in activeVersionQuestions" :key="q.id || idx" class="ak-cell">
                          <span class="ak-num">{{ idx + 1 }}</span>
                          <span class="ak-ans">{{ getCorrectOptionLabel(q) }}</span>
                        </div>
                      </div>
                    </div>

                    <v-table density="compact" class="official-key-table bg-transparent">
                      <thead>
                        <tr>
                          <th class="text-center font-weight-bold" style="width: 72px;">رقم السؤال</th>
                          <th class="text-center font-weight-bold" style="width: 120px;">الرمز الصحيح</th>
                          <th class="font-weight-bold">نص الإجابة المعتمدة</th>
                          <th class="text-center font-weight-bold" style="width: 90px;">الدرجة</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr v-for="(q, idx) in activeVersionQuestions" :key="q.id || idx">
                          <td class="text-center font-mono font-weight-bold">{{ idx + 1 }}</td>
                          <td class="text-center">
                            <span class="dash-model-tag">{{ getCorrectOptionLabel(q) }}</span>
                          </td>
                          <td class="font-weight-medium">{{ getCorrectOptionText(q) }}</td>
                          <td class="text-center font-mono font-weight-bold">{{ q.assignedMark }}</td>
                        </tr>
                      </tbody>
                      <tfoot v-if="activeVersionQuestions.length">
                        <tr class="dash-tinted-head">
                          <td colspan="3" class="text-end font-weight-bold">إجمالي درجات النموذج</td>
                          <td class="text-center font-mono font-weight-bold">{{ versionTotalScore }}</td>
                        </tr>
                      </tfoot>
                    </v-table>
                    <div v-if="activeVersionQuestions.length === 0" class="text-center text-medium-emphasis pa-8">
                      لا توجد أسئلة لهذا النموذج
                    </div>
                  </div>
                </v-window-item>
              </v-window>
            </div>
          </v-window-item>

          <!-- TAB 3: REGISTERED STUDENTS (OFFICIAL SEATING ROSTER) -->
          <v-window-item :value="2">
            <div class="pa-5">
              <!-- Unified 6-Metric Official Registry Strip (Calm Neutral Ink — Zero Rainbow Colors) -->
              <div
                v-if="totalStudentsCount > 0 || (studentsTableItems.results && studentsTableItems.results.length > 0)"
                class="dash-kpi-strip mb-5"
              >
                <div class="dash-kpi-cell is-primary">
                  <div class="dash-kpi-label">إجمالي المسكّنين</div>
                  <div class="dash-kpi-val">{{ totalStudentsCount || studentsTableItems.pagination?.count || 0 }}</div>
                </div>
                <div class="dash-kpi-cell">
                  <div class="dash-kpi-label">المحافظات</div>
                  <div class="dash-kpi-val">{{ backendUniqueGovernoratesCount || 0 }}</div>
                </div>
                <div class="dash-kpi-cell">
                  <div class="dash-kpi-label">المديريات</div>
                  <div class="dash-kpi-val">{{ backendUniqueDirectoratesCount || 0 }}</div>
                </div>
                <div class="dash-kpi-cell">
                  <div class="dash-kpi-label">المراكز الامتحانية</div>
                  <div class="dash-kpi-val">{{ backendUniqueCentersCount || 0 }}</div>
                </div>
                <div class="dash-kpi-cell">
                  <div class="dash-kpi-label">المدارس</div>
                  <div class="dash-kpi-val">{{ backendUniqueSchoolsCount || 0 }}</div>
                </div>
                <div class="dash-kpi-cell">
                  <div class="dash-kpi-label">النماذج الموزعة</div>
                  <div class="dash-kpi-val">{{ (selectedExam.versionsList || []).length }}</div>
                </div>
              </div>

              <!-- Collapsible Geographic Distribution Table -->
              <div
                v-if="geographicBreakdown && geographicBreakdown.length"
                class="exam-doc-card mb-5"
              >
                <div
                  class="exam-doc-card-head cursor-pointer"
                  @click="showGeoBreakdown = !showGeoBreakdown"
                >
                  <span class="exam-doc-card-title">
                    <v-icon size="16" class="me-1">mdi-map-marker-multiple-outline</v-icon>
                    التوزيع الجغرافي على المراكز والمدارس
                    <span class="dash-count-pill ms-2">{{ geographicBreakdown.length }} جهة</span>
                  </span>
                  <v-btn
                    size="x-small"
                    variant="text"
                    color="secondary"
                    class="font-weight-bold"
                    :append-icon="showGeoBreakdown ? 'mdi-chevron-up' : 'mdi-chevron-down'"
                  >
                    {{ showGeoBreakdown ? 'إخفاء الجدول' : 'عرض التوزيع' }}
                  </v-btn>
                </div>

                <v-table v-if="showGeoBreakdown" density="compact" class="official-key-table dash-geo-table bg-transparent">
                  <thead>
                    <tr>
                      <th class="font-weight-bold">المحافظة</th>
                      <th class="font-weight-bold">مكتب المديرية</th>
                      <th class="font-weight-bold">المركز الامتحاني</th>
                      <th class="font-weight-bold">المدرسة</th>
                      <th class="text-center font-weight-bold">الطلاب</th>
                      <th class="text-center font-weight-bold">النماذج</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(row, gIdx) in geographicBreakdown" :key="gIdx">
                      <td class="text-body-2">{{ row.governorateName }}</td>
                      <td class="text-body-2 text-medium-emphasis">{{ row.directorateName }}</td>
                      <td class="text-body-2 font-weight-bold">
                        {{ row.examCenterName }}
                        <span v-if="row.examCenterCode" class="text-caption font-mono text-medium-emphasis ms-1">({{ row.examCenterCode }})</span>
                      </td>
                      <td class="text-body-2">{{ row.schoolName }}</td>
                      <td class="text-center font-mono font-weight-bold">{{ row.studentsCount }}</td>
                      <td class="text-center font-mono text-medium-emphasis">{{ row.modelsCount }}</td>
                    </tr>
                  </tbody>
                </v-table>
              </div>

              <!-- Empty state banner if not approved or 0 students -->
              <v-alert
                v-if="!loadingStudents && totalStudentsCount === 0 && (!studentsTableItems.results || studentsTableItems.results.length === 0)"
                :type="selectedExam.is_approved ? 'info' : 'warning'"
                variant="tonal"
                class="rounded-xl mb-5"
                :icon="selectedExam.is_approved ? 'mdi-account-off-outline' : 'mdi-alert-circle-outline'"
              >
                <div class="font-weight-bold mb-1">
                  {{ selectedExam.is_approved ? 'لا يوجد طلاب مسجلون' : 'الاختبار غير معتمد بعد (قيد المسودة)' }}
                </div>
                <div class="text-body-2 mb-2">
                  <template v-if="!selectedExam.is_approved">
                    لم يتم تسكين وتوزيع الطلاب على نماذج هذا الاختبار لأن الاختبار لا يزال مسودة بانتظار الاعتماد الرسمي. عند اعتماد الاختبار، سيقوم النظام تلقائياً بحصر الطلاب وتسكينهم وتوزيعهم على النماذج وتجميد مفاتيح الإجابة.
                  </template>
                  <template v-else>
                    لم يتم تسجيل أي طلاب في هذا الاختبار. تأكد من أن الاختبار مرتبط بصف دراسي ونطاق جغرافي يحتوي على طلاب مسجلين.
                  </template>
                </div>
                <v-btn
                  v-if="!selectedExam.is_approved || totalStudentsCount === 0"
                  variant="flat"
                  color="primary"
                  size="small"
                  rounded="lg"
                  class="font-weight-bold mt-1"
                  prepend-icon="mdi-check-decagram-outline"
                  :loading="approvingExamId === selectedExam.id"
                  @click="confirmApproveExam(selectedExam)"
                >
                  {{ !selectedExam.is_approved ? 'اعتماد الاختبار وتسكين الطلاب الآن' : 'استكمال تسكين الطلاب على النماذج الآن' }}
                </v-btn>
              </v-alert>

              <!-- Unified Registered Students Roster Card (Single Clean Frame — No Nested Double Borders) -->
              <div class="exam-doc-card">
                <div class="exam-doc-card-head flex-wrap gap-3 py-3">
                  <div class="d-flex align-center gap-2">
                    <v-icon size="17">mdi-account-details-outline</v-icon>
                    <span class="exam-doc-card-title">كشف الطلاب المسكّنين وأرقام الجلوس</span>
                    <span
                      v-if="studentsTableItems.pagination?.count"
                      class="dash-count-pill"
                    >
                      {{ studentsTableItems.pagination.count }} سجل
                    </span>
                  </div>

                  <div class="d-flex align-center gap-2 flex-wrap">
                    <v-select
                      v-if="totalStudentsCount > 0 || (studentsTableItems.results && studentsTableItems.results.length > 0)"
                      v-model="studentsFilterVersion"
                      :items="studentsVersionOptions"
                      item-title="text"
                      item-value="value"
                      label="تصفية بالنموذج"
                      density="compact"
                      variant="outlined"
                      hide-details
                      style="min-width: 175px; max-width: 210px;"
                    />
                    <v-btn
                      variant="outlined"
                      color="secondary"
                      size="small"
                      rounded="lg"
                      class="font-weight-bold dash-neutral-btn"
                      prepend-icon="mdi-refresh"
                      :loading="loadingStudents"
                      @click="fetchRegisteredStudents()"
                    >
                      تحديث
                    </v-btn>
                  </div>
                </div>

                <custom-data-table
                  :headers="studentsHeaders"
                  :items="studentsTableItems"
                  :getData="fetchRegisteredStudents"
                  :customLoading="loadingStudents"
                  :hasFilter="false"
                  :log="false"
                  :restore="false"
                  :showSelect="false"
                  :actions="false"
                  class="bg-transparent"
                >
                  <template v-slot:item-slot="{ item, key }">
                    <!-- Student Name -->
                    <template v-if="key === 'studentName'">
                      <span class="font-weight-bold text-body-2">{{ item.studentName }}</span>
                    </template>

                    <!-- Academic Number -->
                    <template v-else-if="key === 'academicNumber'">
                      <span class="font-mono text-body-2 text-medium-emphasis">{{ item.academicNumber || '—' }}</span>
                    </template>

                    <!-- Seat Number -->
                    <template v-else-if="key === 'seatNumber'">
                      <span class="font-mono font-weight-bold text-body-2">{{ item.seatNumber || '—' }}</span>
                    </template>

                    <!-- Secret Number -->
                    <template v-else-if="key === 'secretNumber'">
                      <span class="font-mono text-caption text-medium-emphasis">{{ item.secretNumber || '—' }}</span>
                    </template>

                    <!-- Version Code -->
                    <template v-else-if="key === 'versionCode'">
                      <span class="dash-model-tag">{{ item.versionCode }}</span>
                    </template>

                    <!-- Exam Center Name -->
                    <template v-else-if="key === 'examCenterName'">
                      <div class="py-1">
                        <div class="text-body-2 font-weight-bold">{{ item.examCenterName || '—' }}</div>
                        <div v-if="item.committeeName && item.committeeName !== '-'" class="text-caption text-medium-emphasis">
                          {{ item.committeeName }}
                        </div>
                      </div>
                    </template>

                    <!-- School Name -->
                    <template v-else-if="key === 'schoolName'">
                      <span class="text-body-2">{{ item.schoolName || '—' }}</span>
                    </template>

                    <!-- Directorate Name -->
                    <template v-else-if="key === 'directorateName'">
                      <span class="text-body-2 text-medium-emphasis">{{ item.directorateName || '—' }}</span>
                    </template>

                    <!-- Governorate Name -->
                    <template v-else-if="key === 'governorateName'">
                      <span class="text-body-2 text-medium-emphasis">{{ item.governorateName || '—' }}</span>
                    </template>

                    <template v-else>
                      {{ item[key] }}
                    </template>
                  </template>
                </custom-data-table>
              </div>
            </div>
          </v-window-item>

          <!-- TAB 4: ENVELOPES, DYNAMIC PRINT SETTINGS, LABELS & REPRINTS (READY MODELS) -->
          <v-window-item :value="3" v-if="isReadyModelsArchive || selectedExam?.creation_mode === 'imported_models'">
            <div class="pa-5">
              <ExamPrintEnvelopesWorkspace
                v-if="selectedExam"
                :exam="selectedExam"
                @open-questions-print="openPrintDialog('questions')"
                @open-omr-print="openPrintDialog('sheets')"
              />
            </div>
          </v-window-item>

        </v-window>
      </div>
    </div>

    <!-- WIDE PRINT & PREVIEW DIALOG (CustomDialog) -->
    <CustomDialog v-model="printPreviewDialog" width="1150" :showClose="true">
      <template #title>
        <div class="d-flex align-center justify-space-between flex-wrap gap-3 w-100 pe-2 d-print-none">
          <div class="d-flex align-center gap-3">
            <v-avatar size="40" :color="printModalType === 'questions' ? 'primary' : printModalType === 'key' ? 'success' : 'teal'" variant="tonal" class="rounded-xl">
              <v-icon size="22">
                {{ printModalType === 'questions' ? 'mdi-file-document-outline' : printModalType === 'key' ? 'mdi-key-variant' : 'mdi-checkbox-marked-circle-outline' }}
              </v-icon>
            </v-avatar>
            <div>
              <div class="text-subtitle-1 font-weight-black">
                {{ printModalType === 'questions' ? 'معاينة وطباعة ورقة الأسئلة' : printModalType === 'key' ? 'معاينة وطباعة مفتاح الإجابة الرسمي' : 'معاينة وطباعة أوراق التظليل الآلية' }}
              </div>
              <div class="text-caption text-medium-emphasis">
                {{ selectedExam?.title }} • كود الاختبار: {{ selectedExam?.uniqueCode }}
              </div>
            </div>
          </div>

          <!-- Controls: Mode Switcher + Version Selector + Print Button -->
          <div class="d-flex align-center gap-2 flex-wrap">
            <!-- Mode Switcher -->
            <v-btn-toggle v-model="printModalType" mandatory density="compact" rounded="lg" color="primary" variant="outlined">
              <v-btn value="questions" class="font-weight-bold" size="small">
                <v-icon start size="16">mdi-file-document-outline</v-icon>
                الأسئلة
              </v-btn>
              <v-btn value="key" class="font-weight-bold" size="small">
                <v-icon start size="16">mdi-key-variant</v-icon>
                مفتاح الحل
              </v-btn>
              <v-btn value="sheets" class="font-weight-bold" size="small">
                <v-icon start size="16">mdi-checkbox-marked-circle-outline</v-icon>
                أوراق التظليل
              </v-btn>
            </v-btn-toggle>

            <!-- Version Selector (if exam has versions) -->
            <div v-if="examDetails?.versions?.length > 1" style="min-width: 160px; max-width: 210px;">
              <auto-list
                v-model="printVersionIndex"
                name="LocalOption"
                :objects="examDetails.versions.map((v, i) => ({ title: `نموذج ${v.versionCode}`, value: i }))"
                cols="12"
                class="pa-0"
                label="النموذج"
                icon="format-list-bulleted-type"
                :add="false"
                :clearable="false"
              />
            </div>

            <!-- Toggle Blank vs Key (Only for Sheets) -->
            <div v-if="printModalType === 'sheets'" class="d-flex align-center border rounded-lg pa-1 bg-slate-50 gap-1">
              <v-btn
                size="small"
                :variant="printSheetMode === 'blank' ? 'flat' : 'text'"
                :color="printSheetMode === 'blank' ? 'primary' : undefined"
                class="font-weight-bold text-caption"
                @click="printSheetMode = 'blank'"
              >
                ورقة الطالب
              </v-btn>
              <v-btn
                size="small"
                :variant="printSheetMode === 'key' ? 'flat' : 'text'"
                :color="printSheetMode === 'key' ? 'secondary' : undefined"
                class="font-weight-bold text-caption"
                @click="printSheetMode = 'key'"
              >
                المفتاح المظلل
              </v-btn>
            </div>

            <!-- Print Action Button -->
            <custom-btn
              label="طباعة الآن"
              icon="mdi-printer"
              color="primary"
              class="font-weight-bold px-4"
              :click="triggerPrint"
            />
          </div>
        </div>
      </template>

      <!-- Scrollable Paper Body -->
      <div class="pa-4 pa-md-6 print-modal-body" style="background-color: #f1f5f9; max-height: 75vh; overflow-y: auto;">
          <div class="printable-exam-sheet pa-8 pa-md-10 rounded-2xl mx-auto" v-if="selectedExam">
            <!-- Exam Paper Header -->
            <div class="exam-paper-header mb-6 pb-4 border-b text-center">
              <div class="text-caption text-medium-emphasis mb-1 font-weight-bold">{{ ministryHeading }}</div>
              <h2 class="text-h4 font-weight-black mb-2">{{ selectedExam?.title }}</h2>
              <div class="text-subtitle-1 font-weight-bold text-primary mb-3" v-if="printModalType === 'key'">
                نموذج مفتاح الإجابة الرسمي المعتمد
              </div>
              <div class="text-subtitle-1 font-weight-bold text-teal mb-3" v-else-if="printModalType === 'sheets'">
                {{ printSheetMode === 'key' ? 'مفتاح الإجابة المظلل الآلي (Bubble Sheet Key)' : 'ورقة إجابة الطالب الآلية (Bubble Sheet Answer Sheet)' }}
              </div>

              <div class="d-flex justify-center flex-wrap gap-3 text-body-2 font-weight-bold mb-3">
                <span class="paper-badge"><strong>المادة:</strong> {{ selectedExam?.subjectName || '-' }}</span>
                <span class="paper-badge" v-if="selectedExam?.yearName && selectedExam.yearName !== '-'"><strong>العام الدراسي:</strong> {{ selectedExam.yearName }}</span>
                <span class="paper-badge"><strong>النموذج:</strong> {{ printVersion?.versionCode || 'A' }}</span>
                <span class="paper-badge" v-if="printModalType !== 'sheets'"><strong>الدرجة الكلية:</strong> {{ printTotalScore }}</span>
                <span class="paper-badge" v-if="printModalType === 'questions'"><strong>الزمن:</strong> ساعتان</span>
              </div>

              <!-- Student Header Box for Questions -->
              <div v-if="printModalType === 'questions'" class="student-info-box pa-3 rounded-xl border d-flex justify-space-between align-center flex-wrap gap-4 text-body-2 mt-4">
                <div class="flex-grow-1 text-start">
                  اسم الطالب: <span class="dotted-underline flex-grow-1 d-inline-block" style="min-width: 250px;"></span>
                </div>
                <div>
                  رقم الجلوس: <span class="dotted-underline d-inline-block" style="min-width: 120px;"></span>
                </div>
                <div>
                  المدرسة: <span class="dotted-underline d-inline-block" style="min-width: 150px;"></span>
                </div>
              </div>

              <!-- Bubble Sheet Header Box -->
              <div v-else-if="printModalType === 'sheets'" class="mt-4 pt-2 border-t text-start">
                <v-row align="center">
                  <v-col cols="8">
                    <div class="d-flex align-center mb-2">
                      <span class="font-weight-bold me-2">اسم الطالب:</span>
                      <div class="dotted-underline flex-grow-1"></div>
                    </div>
                    <div class="d-flex align-center">
                      <span class="font-weight-bold me-2">المدرسة / المركز:</span>
                      <div class="dotted-underline flex-grow-1 me-4"></div>
                      <span class="font-weight-bold me-2">رقم الجلوس:</span>
                      <div class="dotted-underline flex-grow-1"></div>
                    </div>
                  </v-col>
                  <v-col cols="4" class="text-left">
                    <div class="box-border pa-2 text-center rounded-lg border">
                      <span class="text-caption font-weight-bold d-block mb-1">الرقم الأكاديمي / السري</span>
                      <div class="id-grid justify-center d-flex gap-1">
                        <div v-for="n in 6" :key="n" class="id-box"></div>
                      </div>
                    </div>
                  </v-col>
                </v-row>
              </div>
            </div>

            <!-- Content Type 1: Questions Paper -->
            <div v-if="printModalType === 'questions'" class="questions-list d-flex flex-column gap-6">
              <div
                v-for="(q, index) in printQuestions"
                :key="q.id || index"
                class="print-q-card pa-4 rounded-xl border mb-4"
              >
                <div class="d-flex align-start gap-3">
                  <div class="q-number-badge font-weight-black flex-shrink-0">
                    {{ index + 1 }}
                  </div>
                  <div class="flex-grow-1">
                    <div class="d-flex justify-space-between align-center mb-2">
                      <div class="text-body-1 font-weight-bold" v-html="$sanitizeHtml(q.content)"></div>
                      <span class="paper-badge ms-2 text-caption">{{ q.assignedMark }} درجة</span>
                    </div>
                    <div v-if="q.options && q.options.length" class="mt-3">
                      <v-row dense>
                        <v-col
                          v-for="(opt, optIdx) in q.options"
                          :key="opt.id || optIdx"
                          cols="12"
                          sm="6"
                        >
                          <div class="option-pill pa-2 rounded-lg d-flex align-center gap-2 mb-1">
                            <span class="option-circle">{{ ['أ', 'ب', 'ج', 'د'][optIdx] || (optIdx + 1) }}</span>
                            <span class="text-body-2">{{ opt.text }}</span>
                          </div>
                        </v-col>
                      </v-row>
                    </div>
                  </div>
                </div>
              </div>
              <div v-if="printQuestions.length === 0" class="text-center text-medium-emphasis pa-8">
                لا توجد أسئلة مسجلة في هذا النموذج.
              </div>
            </div>

            <!-- Content Type 2: Answer Key -->
            <div v-else-if="printModalType === 'key'" class="answer-key-content">
              <v-table density="comfortable" class="answer-key-table mb-8 border rounded-xl overflow-hidden">
                <thead>
                  <tr class="bg-slate-100">
                    <th class="text-center font-weight-black" style="width: 80px;">#</th>
                    <th class="text-center font-weight-black" style="width: 140px;">الخيار الصحيح</th>
                    <th class="font-weight-black">نص الإجابة الصحيحة</th>
                    <th class="text-center font-weight-black" style="width: 100px;">الدرجة</th>
                    <th class="text-center font-weight-black" style="width: 140px;">المستوى المعرفي</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(q, index) in printQuestions" :key="q.id || index">
                    <td class="text-center font-weight-black">{{ index + 1 }}</td>
                    <td class="text-center">
                      <v-chip size="small" color="success" variant="tonal" class="font-weight-black">
                        {{ getCorrectOptionLabel(q) }}
                      </v-chip>
                    </td>
                    <td class="font-weight-medium">{{ getCorrectOptionText(q) }}</td>
                    <td class="text-center font-weight-bold">{{ q.assignedMark }}</td>
                    <td class="text-center text-caption text-medium-emphasis">{{ q.bloomLevel || '-' }}</td>
                  </tr>
                </tbody>
                <tfoot v-if="printQuestions.length">
                  <tr class="bg-slate-50 font-weight-black">
                    <td colspan="3" class="text-end">إجمالي درجات النموذج</td>
                    <td class="text-center text-primary">{{ printTotalScore }}</td>
                    <td></td>
                  </tr>
                </tfoot>
              </v-table>

              <!-- Signatures -->
              <div class="mt-12 pt-6 border-t border-slate-300">
                <v-row>
                  <v-col cols="4" class="text-center">
                    <p class="font-weight-bold mb-3">توقيع واضع الاختبار</p>
                    <div class="signature-line mx-auto" style="width: 180px; border-bottom: 1px dashed #64748b; height: 30px;"></div>
                  </v-col>
                  <v-col cols="4" class="text-center">
                    <p class="font-weight-bold mb-3">توقيع المراجع والمدقق</p>
                    <div class="signature-line mx-auto" style="width: 180px; border-bottom: 1px dashed #64748b; height: 30px;"></div>
                  </v-col>
                  <v-col cols="4" class="text-center">
                    <p class="font-weight-bold mb-3">اعتماد مدير الاختبارات</p>
                    <div class="signature-line mx-auto" style="width: 180px; border-bottom: 1px dashed #64748b; height: 30px;"></div>
                  </v-col>
                </v-row>
              </div>
            </div>

            <!-- Content Type 3: Bubble Sheets (OMR) -->
            <div v-else-if="printModalType === 'sheets'" class="bubble-sheets-content">
              <!-- Instruction Banner -->
              <div class="d-flex align-center justify-space-between mb-4 pa-3 rounded-xl border bg-slate-50 flex-wrap gap-2">
                <div class="d-flex align-center gap-2 text-caption font-weight-bold">
                  <v-icon size="18" color="primary">mdi-information-outline</v-icon>
                  <span>طريقة التظليل الصحيحة: ظلل الدائرة بالكامل بلون داكن. لا تثني الورقة ولا تضع أي علامات عشوائية.</span>
                </div>
                <div class="d-flex align-center gap-3 text-caption font-weight-bold">
                  <span class="d-flex align-center gap-1">صحيح: <span class="bubble-circle bubble-filled d-inline-flex" style="width: 18px; height: 18px; font-size: 10px;">●</span></span>
                  <span class="d-flex align-center gap-1 text-medium-emphasis">خاطئ: <span class="bubble-circle d-inline-flex" style="width: 18px; height: 18px; font-size: 10px;">✕</span></span>
                </div>
              </div>

              <!-- Bubble Grid Columns -->
              <div class="bubble-grid-container py-4">
                <div
                  v-for="(colQuestions, colIndex) in printBubbleColumns"
                  :key="colIndex"
                  class="bubble-column pa-3 rounded-xl border mb-3"
                >
                  <div
                    v-for="q in colQuestions"
                    :key="q.num"
                    class="bubble-row d-flex align-center justify-space-between mb-2 gap-3"
                  >
                    <span class="q-num font-weight-black text-caption">{{ q.num }}</span>
                    <div class="bubbles d-flex gap-2">
                      <div
                        v-for="(opt, optIdx) in (q.questionType === 'صح وخطأ' ? ['أ', 'ب'] : ['أ', 'ب', 'ج', 'د'])"
                        :key="opt"
                        class="bubble-item text-center"
                      >
                        <div
                          class="bubble-circle font-weight-bold"
                          :class="{ 'bubble-filled': printSheetMode === 'key' && q.correctIndex === optIdx }"
                        >
                          {{ opt }}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div v-if="printQuestions.length === 0" class="text-center text-medium-emphasis pa-8">
                لا توجد أسئلة مسجلة لتوليد ورقة التظليل.
              </div>

              <!-- Footer -->
              <div class="mt-8 pt-4 border-t border-slate-300 d-flex justify-space-between text-caption text-medium-emphasis">
                <span>نظام بنك الأسئلة والتصحيح الآلي المعتمد (OMR)</span>
                <span>كود التحقق: {{ selectedExam?.uniqueCode }} • نموذج {{ printVersion?.versionCode || 'A' }}</span>
              </div>
            </div>

          </div>
      </div>
    </CustomDialog>

    <!-- DIALOG: CONFIRM APPROVAL MODAL (CustomDialog) -->
    <CustomDialog
      v-model="approvalConfirmDialog"
      width="540"
      title="تأكيد اعتماد الاختبار"
      subTitle="تسكين الطلاب على نماذج الاختبار وتجميد مفاتيح الإجابة"
      :showClose="true"
    >
      <div class="text-center py-2">
        <v-avatar color="success" variant="tonal" size="64" class="mb-4 mx-auto">
          <v-icon size="36" color="success">mdi-check-decagram</v-icon>
        </v-avatar>

        <p class="text-body-1 font-weight-bold mb-3 text-slate-800">
          هل أنت متأكد من رغبتك في اعتماد اختبار 
          <span class="text-primary font-weight-black">"{{ examToApprove?.title }}"</span> 
          رسمياً؟
        </p>

        <v-alert type="info" variant="tonal" density="compact" class="rounded-xl text-start mb-2 text-caption">
          <div class="font-weight-bold mb-1">النتائج المترتبة على الاعتماد والتسكين:</div>
          <ul class="ps-4 mb-0">
            <li>حصر الطلاب النشطين المستهدفين وفق الصف/المسار والنطاق الجغرافي المحدد (لا يتم الاعتماد إلا بوجود طلاب للتسكين).</li>
            <li>تسكين وتوزيع الطلاب بالتناوب التسلسلي على جميع نماذج الاختبار وتوليد أرقام الجلوس والأرقام السرية.</li>
            <li>تجميد مفاتيح الإجابة (Answer Keys) ببصمة رقمية مشفرة (SHA-256) وقفل النماذج والأسئلة ضد أي تعديل.</li>
          </ul>
        </v-alert>
      </div>

      <template #actions>
        <custom-btn
          label="إلغاء"
          variant="tonal"
          color="secondary"
          class="font-weight-bold px-4"
          :disabled="approvingExamId !== null"
          :click="() => approvalConfirmDialog = false"
        />
        <custom-btn
          type="add"
          label="تأكيد الاعتماد وتسكين الطلاب"
          icon="mdi-check-decagram"
          color="success"
          class="font-weight-bold px-6"
          :loading="approvingExamId !== null"
          :click="executeApproveExam"
        />
      </template>
    </CustomDialog>

    <!-- DIALOG: CONFIRM UNAPPROVE MODAL (CustomDialog) -->
    <CustomDialog
      v-model="unapproveConfirmDialog"
      width="500"
      title="إلغاء اعتماد الاختبار"
      subTitle="إعادة الاختبار لحالة المسودة وإلغاء تسكين الطلاب"
      :showClose="true"
    >
      <div class="text-center py-2">
        <v-avatar color="warning" variant="tonal" size="64" class="mb-4 mx-auto">
          <v-icon size="36" color="warning">mdi-undo-variant</v-icon>
        </v-avatar>

        <p class="text-body-1 font-weight-bold mb-3 text-slate-800">
          هل ترغب بإلغاء اعتماد اختبار 
          <span class="text-warning-darken-2 font-weight-black">"{{ examToUnapprove?.title }}"</span> 
          وإعادته لمسودة؟
        </p>

        <v-alert type="warning" variant="tonal" density="compact" class="rounded-xl text-start mb-2 text-caption">
          <span class="font-weight-bold text-error">
            تنبيه: سيتم حذف جميع تسجيلات وتسكين الطلاب على هذا الاختبار وإلغاء تجميد مفاتيح الإجابة.
          </span>
        </v-alert>
      </div>

      <template #actions>
        <custom-btn
          label="تراجع"
          variant="tonal"
          color="secondary"
          class="font-weight-bold px-4"
          :disabled="unapprovingExamId !== null"
          :click="() => unapproveConfirmDialog = false"
        />
        <custom-btn
          type="del"
          label="نعم، إلغاء الاعتماد"
          icon="mdi-undo-variant"
          color="warning"
          class="font-weight-bold px-5"
          :loading="unapprovingExamId !== null"
          :click="executeUnapproveExam"
        />
      </template>
    </CustomDialog>

    <!-- MODAL: OFFICIAL EXAM DETAILS & GEOGRAPHIC SCOPE -->
    <CustomDialog
      v-model="detailsDialog"
      width="780"
      :showClose="true"
    >
      <template #title>
        <div class="exam-dialog-title-wrap">
          <div class="d-flex align-center gap-2 flex-wrap">
            <span class="exam-dialog-title-text">
              {{ inspectingExam?.title || 'تفاصيل الاختبار' }}
            </span>
            <span
              class="exam-status-badge"
              :class="inspectingExam?.is_approved ? 'is-approved' : 'is-draft'"
            >
              {{ inspectingExam?.is_approved ? 'معتمد رسمياً' : 'مسودة' }}
            </span>
          </div>
          <div class="exam-meta-line">
            <span>{{ inspectingExam?.institutionTypeMinistry || 'وزارة التربية والتعليم والبحث العلمي' }}</span>
            <span class="exam-meta-sep">|</span>
            <span>الرمز المرجعي: <strong class="font-mono">{{ inspectingExam?.uniqueCode || '—' }}</strong></span>
            <span class="exam-meta-sep">|</span>
            <span>{{ inspectingExam?.creation_mode === 'imported_models' ? 'نماذج جاهزة (Excel)' : 'مولّد من بنك الأسئلة' }}</span>
          </div>
        </div>
      </template>

      <div class="exam-details-sheet" v-if="inspectingExam">
        <!-- 1. Summary Metrics Strip -->
        <div class="exam-kpi-strip">
          <div class="exam-kpi-cell">
            <div class="exam-kpi-label">حالة الاعتماد</div>
            <div class="exam-kpi-value" :class="inspectingExam.is_approved ? 'text-success' : 'text-warning'">
              {{ inspectingExam.is_approved ? 'معتمد' : 'مسودة' }}
            </div>
            <div class="exam-kpi-sub">
              <template v-if="inspectingExam.is_approved && (inspectingExam.approved_by_name || inspectingExam.approved_at)">
                {{ inspectingExam.approved_by_name || '' }}
                <span v-if="inspectingExam.approved_at">({{ formatApprovedDate(inspectingExam.approved_at) }})</span>
              </template>
              <template v-else>بانتظار الاعتماد</template>
            </div>
          </div>

          <div class="exam-kpi-cell">
            <div class="exam-kpi-label">النماذج الامتحانية</div>
            <div class="exam-kpi-value">
              {{ (inspectingExam.versionsList || []).length }} نموذج
            </div>
            <div class="exam-kpi-sub font-mono">
              {{ (inspectingExam.versionsList || []).length ? formatVersionsRange(inspectingExam) : 'لا توجد نماذج' }}
            </div>
          </div>

          <div class="exam-kpi-cell">
            <div class="exam-kpi-label">الأسئلة / النموذج</div>
            <div class="exam-kpi-value">
              {{ inspectingExam.questionsCount || 0 }} سؤال
            </div>
            <div class="exam-kpi-sub">
              {{ hasMeaningfulValue(inspectingExam.total_marks) ? `الدرجة الكلية: ${inspectingExam.total_marks}` : 'موزعة على النماذج' }}
            </div>
          </div>

          <div class="exam-kpi-cell">
            <div class="exam-kpi-label">الطلاب المسكّنون</div>
            <div class="exam-kpi-value" :class="(inspectingExam.studentsCount || 0) > 0 ? 'text-primary' : ''">
              {{ inspectingExam.studentsCount || 0 }} طالب
            </div>
            <div class="exam-kpi-sub">
              {{ (inspectingExam.studentsCount || 0) > 0 ? 'تم التسكين والتوزيع' : 'لم يتم التسكين بعد' }}
            </div>
          </div>
        </div>

        <!-- 2. Academic & Administrative Specifications -->
        <div class="exam-doc-card">
          <div class="exam-doc-card-head">
            <span class="exam-doc-card-title">
              <v-icon size="16" color="primary" class="me-1">mdi-file-document-outline</v-icon>
              البيانات الأكاديمية والتنظيمية
            </span>
            <span class="exam-doc-card-subtitle">
              {{ inspectingExam.institutionTypeFullLabel }}
            </span>
          </div>

          <v-table density="compact" class="official-spec-table bg-transparent">
            <tbody>
              <tr>
                <td class="spec-label">المادة الدراسية</td>
                <td class="spec-value font-weight-bold">{{ inspectingExam.subjectName || '—' }}</td>
                <td class="spec-label">الصف / المسار</td>
                <td class="spec-value font-weight-bold">{{ inspectingExam.classTrackName || inspectingExam.stageName || '—' }}</td>
              </tr>
              <tr>
                <td class="spec-label">المرحلة الدراسية</td>
                <td class="spec-value">{{ inspectingExam.stageName || '—' }}</td>
                <td class="spec-label">العام الدراسي</td>
                <td class="spec-value">
                  {{ hasMeaningfulValue(inspectingExam.yearName || inspectingExam.year_name) ? (inspectingExam.yearName || inspectingExam.year_name) : 'غير محدد' }}
                </td>
              </tr>
              <tr>
                <td class="spec-label">آلية توزيع النماذج</td>
                <td class="spec-value" :colspan="hasMeaningfulValue(inspectingExam.period || inspectingExam.period_name) ? 1 : 3">
                  {{ formatModelsModeLabel(inspectingExam) }}
                </td>
                <template v-if="hasMeaningfulValue(inspectingExam.period || inspectingExam.period_name)">
                  <td class="spec-label">الفترة الامتحانية</td>
                  <td class="spec-value">{{ inspectingExam.period || inspectingExam.period_name }}</td>
                </template>
              </tr>
              <tr v-if="hasMeaningfulValue(inspectingExam.scheduleDate)">
                <td class="spec-label">موعد الاختبار</td>
                <td class="spec-value" colspan="3">
                  {{ inspectingExam.scheduleDate }}
                  <span v-if="hasMeaningfulValue(inspectingExam.scheduleDuration)" class="text-medium-emphasis">
                    — المدة: {{ inspectingExam.scheduleDuration }}
                  </span>
                </td>
              </tr>
            </tbody>
          </v-table>
        </div>

        <!-- 3. Geographic Scope & Targeted Areas -->
        <div class="exam-doc-card">
          <div class="exam-doc-card-head">
            <span class="exam-doc-card-title">
              <v-icon size="16" color="primary" class="me-1">mdi-map-marker-radius-outline</v-icon>
              النطاق الجغرافي والمناطق المستهدفة
            </span>
            <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold">
              {{ inspectingExam.targetedScopesSummary?.level_display || inspectingExam.targetScopeDisplay || 'شامل' }}
            </v-chip>
          </div>

          <v-table density="compact" class="official-spec-table bg-transparent">
            <tbody>
              <tr>
                <td class="spec-label">الدولة</td>
                <td class="spec-value">{{ hasMeaningfulValue(inspectingExam.countryName) ? inspectingExam.countryName : 'الجمهورية اليمنية' }}</td>
                <td class="spec-label">المحافظة</td>
                <td class="spec-value">{{ hasMeaningfulValue(inspectingExam.governorateName) ? inspectingExam.governorateName : 'كافة المحافظات' }}</td>
              </tr>
              <tr v-if="hasMeaningfulValue(inspectingExam.directorateName) || hasMeaningfulValue(inspectingExam.regionName)">
                <td class="spec-label">المديرية</td>
                <td class="spec-value">{{ hasMeaningfulValue(inspectingExam.directorateName) ? inspectingExam.directorateName : 'كافة المديريات' }}</td>
                <td class="spec-label">المنطقة</td>
                <td class="spec-value">{{ hasMeaningfulValue(inspectingExam.regionName) ? inspectingExam.regionName : '—' }}</td>
              </tr>
              <tr>
                <td class="spec-label">ملخص النطاق</td>
                <td class="spec-value" colspan="3">{{ formatExamGeographicSummary(inspectingExam) }}</td>
              </tr>
            </tbody>
          </v-table>

          <div
            v-if="inspectingExam.targetedScopesSummary?.targets?.length"
            class="exam-targets-section"
          >
            <div class="exam-targets-header">
              <span>الجهات والمناطق المحددة ({{ inspectingExam.targetedScopesSummary.targets.length }})</span>
            </div>
            <div class="exam-targets-list">
              <div
                v-for="(target, idx) in inspectingExam.targetedScopesSummary.targets"
                :key="idx"
                class="exam-target-item"
              >
                <span class="exam-target-index">{{ idx + 1 }}</span>
                <span class="exam-target-name">{{ target.name }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Dialog Footer Actions -->
      <template #actions>
        <custom-btn
          label="إغلاق"
          variant="outlined"
          color="secondary"
          class="font-weight-bold px-4"
          :click="() => detailsDialog = false"
        />
        <div class="d-flex align-center gap-2 ms-auto flex-wrap">
          <v-btn
            variant="outlined"
            color="primary"
            rounded="lg"
            class="font-weight-bold"
            prepend-icon="mdi-file-document-multiple-outline"
            @click="() => { const id = inspectingExam?.id; detailsDialog = false; $router.push({ path: '/exams-models', query: { examId: id } }) }"
          >
            إدارة النماذج
          </v-btn>
          <v-btn
            v-if="inspectingExam?.is_approved && (inspectingExam?.studentsCount || 0) > 0"
            variant="tonal"
            color="success"
            rounded="lg"
            class="font-weight-bold"
            prepend-icon="mdi-account-group-outline"
            @click="viewExamFromModal(inspectingExam, 2)"
          >
            كشف التسكين ({{ inspectingExam.studentsCount }})
          </v-btn>
          <custom-btn
            label="لوحة الاختبار"
            icon="monitor-dashboard"
            color="primary"
            class="font-weight-bold"
            :click="() => viewExamFromModal(inspectingExam, 0)"
          />
        </div>
      </template>
    </CustomDialog>
  </div>
</template>

<script>
import { examsService } from '@/services/examsService'
import { academicService } from '@/services/academicService'
import { bankService } from '@/services/bankService'
import ExamPrintEnvelopesWorkspace from './components/ExamPrintEnvelopesWorkspace.vue'

export default {
  name: 'ExamArchiveView',

  components: {
    ExamPrintEnvelopesWorkspace,
  },

  props: {
    mode: {
      type: String,
      default: 'bank_generated', // 'bank_generated' | 'imported_models'
    },
  },

  computed: {
    isReadyModelsArchive() {
      return this.mode === 'imported_models'
    },

    filterInstituteSpecParam() {
      const p = {}
      if (this.filterInstituteField) p.field = this.filterInstituteField
      if (this.filterInstituteEducationSystem) p.education_system = this.filterInstituteEducationSystem
      return Object.keys(p).length ? p : null
    },

    subjectFilterParam() {
      const p = {}
      if (this.filterInstitutionType && this.filterInstitutionType !== 'all') {
        p.institution_type = this.filterInstitutionType
      }
      if (this.filterInstitutionType === 'school') {
        if (this.filterClassTrack) {
          p.class_track = this.filterClassTrack
        } else if (this.filterStage) {
          p.stage = this.filterStage
        }
      } else if (this.filterInstitutionType === 'university') {
        if (this.filterSemesterSubject) {
          p.semester_subject = this.filterSemesterSubject
        } else if (this.filterSpecialization) {
          p.specialization = this.filterSpecialization
        } else if (this.filterDepartment) {
          p.department = this.filterDepartment
        } else if (this.filterCollege) {
          p.college = this.filterCollege
        }
      }
      return Object.keys(p).length > 0 ? p : null
    },

    modelSelectorItems() {
      const list = this.selectedExam?.versionsList || []
      return list.map((v, idx) => ({
        text: `نموذج ${v.versionCode}`,
        value: idx,
      }))
    },

    activeVersion() {
      if (!this.examDetails || !this.examDetails.versions || !this.examDetails.versions.length) return null
      return this.examDetails.versions[this.activeVersionIndex] || this.examDetails.versions[0]
    },

    activeVersionQuestions() {
      if (!this.activeVersion) return []
      return this.activeVersion.questions || []
    },

    versionTotalScore() {
      return this.activeVersionQuestions.reduce((sum, q) => sum + (Number(q.assignedMark) || 0), 0)
    },

    selectedSetting() {
      return this.examDashboardData?.setting || null
    },

    difficultyBars() {
      if (!this.selectedSetting) return []
      return [
        { label: 'سهل', pct: this.selectedSetting.easyPercentage || 0, color: 'success' },
        { label: 'متوسط', pct: this.selectedSetting.mediumPercentage || 0, color: 'warning' },
        { label: 'صعب', pct: this.selectedSetting.hardPercentage || 0, color: 'error' },
      ]
    },

    studentsVersionOptions() {
      const options = [{ text: 'جميع النماذج', value: 'all' }]
      if (this.selectedExam && this.selectedExam.versionsList) {
        this.selectedExam.versionsList.forEach(v => {
          options.push({ text: `نموذج ${v.versionCode}`, value: v.versionCode })
        })
      }
      return options
    },

    printVersion() {
      if (!this.examDetails || !this.examDetails.versions || !this.examDetails.versions.length) return null
      return this.examDetails.versions[this.printVersionIndex] || this.examDetails.versions[0]
    },

    printQuestions() {
      if (!this.printVersion) return []
      return this.printVersion.questions || []
    },

    printTotalScore() {
      return this.printQuestions.reduce((sum, q) => sum + (Number(q.assignedMark) || 0), 0)
    },

    printBubbleColumns() {
      const qs = this.printQuestions || []
      if (qs.length === 0) return []

      const items = qs.map((q, idx) => {
        let correctIndex = -1
        if (q.options && q.options.length) {
          correctIndex = q.options.findIndex(o => o.isTrue)
        } else if (q.questionType === 'صح وخطأ') {
          correctIndex = q.isTrue ? 0 : 1
        }
        return {
          num: idx + 1,
          correctIndex,
          assignedMark: q.assignedMark || 1,
          questionType: q.questionType
        }
      })

      const perCol = 20
      const cols = []
      for (let i = 0; i < items.length; i += perCol) {
        cols.push(items.slice(i, i + perCol))
      }
      return cols
    },

    ministryHeading() {
      if (this.selectedExam?.institution_type === 'institute') {
        return 'الجمهورية اليمنية - وزارة التعليم الفني والتدريب المهني'
      }
      if (this.selectedExam?.institution_type === 'university') {
        return 'الجمهورية اليمنية - وزارة التعليم العالي والبحث العلمي'
      }
      return 'الجمهورية اليمنية - وزارة التربية والتعليم والبحث العلمي'
    },

    registeredStudents() {
      return this.studentsTableItems?.results || []
    },
  },

  watch: {
    studentsFilterVersion() {
      this.fetchRegisteredStudents({ params: { page: 1 } })
    },
    dashboardTab(val) {
      if (val === 1) {
        this.ensureDashboardVersionQuestions(this.activeVersionIndex)
      }
    },
    activeVersionIndex(idx) {
      if (this.dashboardTab === 1) {
        this.ensureDashboardVersionQuestions(idx)
      }
    },
    printVersionIndex(idx) {
      if (this.printPreviewDialog) {
        this.ensureDashboardVersionQuestions(idx)
      }
    },
  },

  data() {
    return {
      loading: false,
      loadingEditId: null,
      items: { results: [], pagination: {} },
      examDetails: null,
      detailsDialog: false,
      inspectingExam: null,
      // Filters
      filterInstitutionType: null,
      institutionTypeOptions: [
        { text: "تعليم مدرسي", value: "school", icon: "mdi-school" },
        { text: "تعليم جامعي", value: "university", icon: "mdi-domain" },
        { text: "معاهد وتدريب مهني", value: "institute", icon: "mdi-tools" },
      ],
      filterCollege: null,
      filterDepartment: null,
      filterSpecialization: null,
      filterSemesterSubject: null,
      filterInstituteField: null,
      filterInstituteEducationSystem: null,
      filterInstituteSpecialization: null,
      filterInstituteCurriculum: null,
      filterInstituteSubject: null,
      filterSubject: null,
      filterStage: null,
      filterClassTrack: null,
      filterPeriod: null,
      filterCreationMode: null,
      creationModeOptions: [
        { text: 'الكل', value: 'all' },
        { text: 'مولّد من بنك الأسئلة', value: 'bank_generated' },
        { text: 'نماذج جاهزة (Excel)', value: 'imported_models' },
      ],
      searchQuery: '',
      headers: [
        { title: 'عنوان الاختبار', key: 'title', sortable: true },
        { title: 'نوع المؤسسة', key: 'institutionType', sortable: false, align: 'center' },
        { title: 'النماذج', key: 'versionCode', sortable: false },
        { title: 'عدد الأسئلة', key: 'questionsCount', sortable: false, align: 'center' },
        { title: 'حالة الاعتماد', key: 'is_approved', sortable: true, align: 'center' },
        { title: 'الطلاب المسجلون', key: 'studentsCount', sortable: false, align: 'center' },
      ],
      approvalConfirmDialog: false,
      examToApprove: null,
      approvingExamId: null,
      unapproveConfirmDialog: false,
      examToUnapprove: null,
      unapprovingExamId: null,
      selectedExam: null,
      dashboardTab: 0,
      activeVersionIndex: 0,
      versionSubTab: 0,
      loadingDashboardVersion: false,
      showCorrectInQuestions: false,
      // Students
      studentsTableItems: { results: [], pagination: { count: 0, num_pages: 1, current_page: 1, page_size: 10 } },
      loadingStudents: false,
      studentsFilterVersion: 'all',
      totalStudentsCount: 0,
      backendUniqueCentersCount: 0,
      backendUniqueSchoolsCount: 0,
      backendUniqueDirectoratesCount: 0,
      backendUniqueGovernoratesCount: 0,
      geographicBreakdown: [],
      showGeoBreakdown: true,
      examDashboardData: null,
      studentsHeaders: [
        { title: 'اسم الطالب', key: 'studentName', sortable: true },
        { title: 'الرقم الأكاديمي', key: 'academicNumber', align: 'center', sortable: true },
        { title: 'رقم الجلوس', key: 'seatNumber', align: 'center', sortable: true },
        { title: 'الرقم السري', key: 'secretNumber', align: 'center', sortable: true },
        { title: 'النموذج', key: 'versionCode', align: 'center', sortable: true },
        { title: 'المركز / اللجنة', key: 'examCenterName', sortable: true },
        { title: 'المدرسة', key: 'schoolName', sortable: true },
        { title: 'المديرية', key: 'directorateName', sortable: true },
        { title: 'المحافظة', key: 'governorateName', sortable: true },
      ],
      // Print Dialog
      printPreviewDialog: false,
      printModalType: 'questions', // 'questions' | 'key' | 'sheets'
      printVersionIndex: 0,
      printSheetMode: 'blank', // 'blank' | 'key'
    }
  },

  async created() {
    await this.getData()
  },

  methods: {

    async getData(tableParams = null) {
      this.loading = true
      try {
        let queryParams = {}
        if (tableParams && tableParams.params) {
          queryParams = { ...tableParams.params, hasPagination: true }
        } else {
          queryParams = { page: 1, perPage: 12, hasPagination: true }
        }

        if (this.filterInstitutionType && this.filterInstitutionType !== 'all') queryParams.institution_type = this.filterInstitutionType
        if (this.filterCollege) queryParams.college = this.filterCollege
        if (this.filterDepartment) queryParams.department = this.filterDepartment
        if (this.filterSpecialization) queryParams.specialization = this.filterSpecialization
        if (this.filterSemesterSubject) queryParams.semester_subject = this.filterSemesterSubject
        if (this.filterInstituteSubject) queryParams.institute_subject = this.filterInstituteSubject
        if (this.filterInstituteField) queryParams.institute_field = this.filterInstituteField
        if (this.filterSubject) queryParams.subject = this.filterSubject
        if (this.filterStage) queryParams.stage = this.filterStage
        if (this.filterClassTrack) queryParams.class_track = this.filterClassTrack
        if (this.filterPeriod) queryParams.period = this.filterPeriod
        // Strictly enforce archive separation: /exams-archive -> bank_generated ONLY, /ready-exams-archive -> imported_models ONLY
        queryParams.creation_mode = this.mode || 'bank_generated'
        if (this.searchQuery) queryParams.search = this.searchQuery

        const response = await this.$axios.get('api/exams/exam-archive/', { params: queryParams })

        const raw = response.data || {}
        const results = raw.results || (raw.data && raw.data.results) || []

        const getInstitutionTypeMeta = (type) => {
          if (type === 'university') {
            return {
              shortLabel: 'جامعة',
              fullLabel: 'تعليم جامعي (جامعة)',
              icon: 'mdi-domain',
              color: 'purple-darken-1',
              ministry: 'وزارة التعليم العالي والبحث العلمي',
              bg: '#faf5ff',
              border: '#e9d5ff',
            }
          }
          if (type === 'institute') {
            return {
              shortLabel: 'معهد مهني',
              fullLabel: 'معاهد وتدريب مهني (معهد)',
              icon: 'mdi-tools',
              color: 'teal-darken-1',
              ministry: 'وزارة التعليم الفني والتدريب المهني',
              bg: '#f0fdfa',
              border: '#ccfbf1',
            }
          }
          return {
            shortLabel: 'مدرسة',
            fullLabel: 'تعليم مدرسي (مدرسة)',
            icon: 'mdi-school',
            color: 'primary',
            ministry: 'وزارة التربية والتعليم والبحث العلمي',
            bg: '#eff6ff',
            border: '#dbeafe',
          }
        }

        const enriched = results.map(exam => {
          const instMeta = getInstitutionTypeMeta(exam.institution_type)
          return {
            ...exam,
            subjectName: exam.subject_name || 'عام',
            yearName: exam.year_name || (exam.year && exam.year.name_ar) || '-',
            versionsList: exam.versions_list || [],
            questionsCount: exam.questions_count || 0,
            studentsCount: exam.students_count ?? exam.studentsCount ?? 0,
            is_approved: !!exam.is_approved,
            approved_at: exam.approved_at,
            approved_by_name: exam.approved_by_name,
            institutionType: exam.institution_type || 'school',
            institutionTypeShortLabel: instMeta.shortLabel,
            institutionTypeFullLabel: instMeta.fullLabel,
            institutionTypeIcon: instMeta.icon,
            institutionTypeColor: instMeta.color,
            institutionTypeMinistry: instMeta.ministry,
            institutionTypeBg: instMeta.bg,
            institutionTypeBorder: instMeta.border,
            governorateName: exam.governorate_name || '—',
            directorateName: exam.directorate_name || '—',
            regionName: exam.region_name || '—',
            countryName: exam.country_name || 'الجمهورية اليمنية',
            stageName: exam.stage_name || '—',
            classTrackName: exam.class_track_name || '—',
            scheduleDate: exam.schedule_date || '—',
            scheduleDuration: exam.schedule_duration ? `${exam.schedule_duration} دقيقة` : '—',
            targetScopeDisplay: exam.target_scope_level_display || '—',
            targetedScopesSummary: exam.targeted_scopes_summary || null,
          }
        })

        this.items = Object.assign({}, raw, { results: enriched })
      } catch (err) {
        console.error('فشل تحميل الاختبارات:', err)
      } finally {
        this.loading = false
      }
    },

    onInstitutionTypeChange() {
      this.filterStage = null
      this.filterClassTrack = null
      this.filterCollege = null
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterInstituteField = null
      this.filterInstituteEducationSystem = null
      this.filterInstituteSpecialization = null
      this.filterInstituteCurriculum = null
      this.filterInstituteSubject = null
      this.filterSubject = null
      this.getData()
    },

    onCollegeChange() {
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
    },

    onStageChange() {
      this.filterClassTrack = null
    },

    applyFilters() { this.getData() },

    resetFilters() {
      this.filterInstitutionType = null
      this.filterCollege = null
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterInstituteField = null
      this.filterInstituteEducationSystem = null
      this.filterInstituteSpecialization = null
      this.filterInstituteCurriculum = null
      this.filterInstituteSubject = null
      this.filterSubject = null
      this.filterStage = null
      this.filterClassTrack = null
      this.filterPeriod = null
      this.filterCreationMode = null
      this.searchQuery = ''
      this.getData()
    },

    editExam(item) {
      if (!item || item.is_approved) return
      this.loadingEditId = item.id
      this.$router.push({
        path: '/exams-create',
        query: { edit_exam_id: item.id }
      }).catch(() => {
        this.$router.push({
          name: 'exams-create',
          query: { edit_exam_id: item.id }
        })
      }).finally(() => {
        setTimeout(() => {
          this.loadingEditId = null
        }, 1200)
      })
    },

    confirmApproveExam(item) {
      this.examToApprove = item
      this.approvalConfirmDialog = true
    },

    async executeApproveExam() {
      if (!this.examToApprove) return
      const exam = this.examToApprove
      this.approvingExamId = exam.id
      try {
        const res = await examsService.approveExam(exam.id)
        if (res && res.success) {
          exam.is_approved = true
          exam.studentsCount = res.studentsCount ?? exam.studentsCount
          exam.approved_at = res.approved_at
          exam.approved_by_name = res.approved_by_name

          if (this.selectedExam && this.selectedExam.id === exam.id) {
            this.selectedExam.is_approved = true
            this.selectedExam.studentsCount = exam.studentsCount
            this.totalStudentsCount = exam.studentsCount
            await this.fetchRegisteredStudents({ params: { page: 1 } })
          }

          if (this.$alert) {
            this.$alert("successData", {
              title: "تم اعتماد الاختبار بنجاح",
              message: res.message || `تم اعتماد الاختبار وتسكين ${res.studentsCount || 0} طالب وتجميد المفاتيح — جارٍ فتح شاشة المظاريف والطباعة.`
            })
          }
          this.approvalConfirmDialog = false
          this.examToApprove = null

          // Refresh archive list/stats and route directly to the next stage:
          // - imported_models -> straight to /omr-print-registry (Print & Envelopes)
          // - bank_generated -> straight to /exam-dispatch (Dispatch first, then Print)
          this.getData()
          this.fetchStats()
          if (exam.creation_mode === 'imported_models' || this.isReadyModelsArchive) {
            this.$router.push({ path: '/omr-print-registry', query: { examId: exam.id } })
          } else {
            this.$router.push({ path: '/exam-dispatch', query: { examId: exam.id } })
          }
        } else {
          throw new Error(res?.message || 'فشل اعتماد الاختبار')
        }
      } catch (err) {
        console.error('فشل اعتماد الاختبار:', err)
        const errMsg = err.response?.data?.message || err.message || 'حدث خطأ أثناء اعتماد الاختبار'
        if (this.$alert) {
          this.$alert("errorData", {
            title: "خطأ في الاعتماد",
            message: errMsg
          })
        }
      } finally {
        this.approvingExamId = null
      }
    },

    confirmUnapproveExam(item) {
      this.examToUnapprove = item
      this.unapproveConfirmDialog = true
    },

    async executeUnapproveExam() {
      if (!this.examToUnapprove) return
      const exam = this.examToUnapprove
      this.unapprovingExamId = exam.id
      try {
        const res = await examsService.unapproveExam(exam.id)
        if (res && res.success) {
          exam.is_approved = false
          exam.studentsCount = 0
          exam.approved_at = null
          exam.approved_by_name = null

          if (this.selectedExam && this.selectedExam.id === exam.id) {
            this.selectedExam.is_approved = false
            this.selectedExam.studentsCount = 0
            this.totalStudentsCount = 0
            await this.fetchRegisteredStudents({ params: { page: 1 } })
          }

          if (this.$alert) {
            this.$alert("successData", {
              title: "تم إلغاء الاعتماد",
              message: res.message || "تمت إعادة الاختبار لحالة المسودة وإلغاء تسكين الطلاب."
            })
          }
          this.unapproveConfirmDialog = false
          this.examToUnapprove = null
        } else {
          throw new Error(res?.message || 'فشل إلغاء اعتماد الاختبار')
        }
      } catch (err) {
        console.error('فشل إلغاء اعتماد الاختبار:', err)
        const errMsg = err.response?.data?.message || err.message || 'حدث خطأ أثناء إلغاء الاعتماد'
        if (this.$alert) {
          this.$alert("errorData", {
            title: "خطأ",
            message: errMsg
          })
        }
      } finally {
        this.unapprovingExamId = null
      }
    },

    openExamDetailsModal(exam) {
      this.inspectingExam = exam
      this.detailsDialog = true
    },

    hasMeaningfulValue(val) {
      if (val === null || val === undefined) return false
      const s = String(val).trim()
      return s !== '' && s !== '-' && s !== '—' && s !== 'غير محدد'
    },

    formatExamGeographicSummary(exam) {
      if (!exam) return '—'
      const country = this.hasMeaningfulValue(exam.countryName) ? exam.countryName : 'الجمهورية اليمنية'
      const parts = []
      if (this.hasMeaningfulValue(exam.governorateName)) parts.push(exam.governorateName)
      if (this.hasMeaningfulValue(exam.directorateName)) parts.push(exam.directorateName)
      if (this.hasMeaningfulValue(exam.regionName)) parts.push(exam.regionName)
      const scope = this.hasMeaningfulValue(exam.targetScopeDisplay) ? exam.targetScopeDisplay : ''
      if (!parts.length) return scope ? `${country} — ${scope}` : country
      return `${country} — ${parts.join(' / ')}`
    },

    formatVersionsRange(exam) {
      const list = exam?.versionsList || []
      if (!list.length) return ''
      const first = list[0]?.versionCode || ''
      if (list.length === 1) return first
      const last = list[list.length - 1]?.versionCode || ''
      return `${first} ← ${last}`
    },

    formatModelsModeLabel(exam) {
      if (!exam) return '—'
      if (exam.creation_mode === 'imported_models') {
        return 'نماذج وزارية مستقلة — توزيع دوري بالتسلسل على الطلاب'
      }
      return exam.models_mode_display || 'توزيع دوري على النماذج'
    },

    formatApprovedDate(isoStr) {
      if (!isoStr) return ''
      try {
        const d = new Date(isoStr)
        if (isNaN(d.getTime())) return String(isoStr).slice(0, 10)
        return d.toISOString().slice(0, 10)
      } catch {
        return ''
      }
    },

    viewExamFromModal(exam, initialTab = 0) {
      this.detailsDialog = false
      if (exam) {
        this.openDashboard(exam, initialTab)
      }
    },

    async ensureDashboardVersionQuestions(versionIdx = 0) {
      const versions = this.examDetails?.versions
      if (!this.selectedExam?.id || !Array.isArray(versions) || !versions.length) return
      const target = versions[versionIdx] || versions[0]
      if (!target || target.questions_loaded) return
      this.loadingDashboardVersion = true
      try {
        const res = await examsService.getExamVersionQuestions(this.selectedExam.id, target.id)
        if (res?.success) {
          target.questions = res.questions || []
          target.questions_count = res.questions_count ?? target.questions.length
          target.total_marks = res.total_marks ?? target.total_marks
          target.questions_loaded = true
        }
      } catch (err) {
        console.error('Failed to lazy-load dashboard version questions:', err)
      } finally {
        this.loadingDashboardVersion = false
      }
    },

    async openDashboard(exam, initialTab = 0) {
      this.selectedExam = exam
      this.dashboardTab = initialTab
      this.activeVersionIndex = 0
      this.versionSubTab = 0
      this.examDashboardData = null
      this.studentsFilterVersion = 'all'
      this.totalStudentsCount = exam.students_count ?? exam.studentsCount ?? 0
      this.backendUniqueSchoolsCount = 0
      this.studentsTableItems = { results: [], pagination: { count: 0, num_pages: 1, current_page: 1, page_size: 10 } }

      // Fetch lightweight summary, registered students, and dashboard metadata in parallel
      const detailsPromise = examsService.getExamModelsDetails(exam.id, { include_questions: false })
        .then(details => {
          this.examDetails = details
          if (initialTab === 1) {
            return this.ensureDashboardVersionQuestions(0)
          }
        })
        .catch(err => {
          console.error("Failed to load exam details for dashboard", err)
        })

      const studentsPromise = this.fetchRegisteredStudents()

      const dashPromise = examsService.getArchivedExamDashboard(exam.id)
        .then(dashData => {
          this.examDashboardData = dashData
          if (dashData && dashData.isApproved !== undefined) {
            this.selectedExam.is_approved = dashData.isApproved
            if (dashData.studentsCount !== undefined) {
              this.selectedExam.studentsCount = dashData.studentsCount
              this.totalStudentsCount = dashData.studentsCount
            }
          }
        })
        .catch(err => {
          console.error("Failed to load dashboard data", err)
        })

      await Promise.all([detailsPromise, studentsPromise, dashPromise])
    },

    async fetchRegisteredStudents(tableParams = null) {
      if (!this.selectedExam?.id) return
      this.loadingStudents = true
      try {
        let queryParams = {}
        if (tableParams && tableParams.params) {
          queryParams = { ...tableParams.params, hasPagination: true }
        } else if (tableParams && typeof tableParams === 'object' && ('page' in tableParams || 'page_size' in tableParams)) {
          queryParams = { ...tableParams, hasPagination: true }
        } else {
          queryParams = { page: 1, page_size: 10, hasPagination: true }
        }

        if (this.studentsFilterVersion && this.studentsFilterVersion !== 'all') {
          queryParams.version = this.studentsFilterVersion
        }

        const res = await examsService.getExamRegisteredStudents(this.selectedExam.id, queryParams)
        const raw = res || {}
        const results = raw.results || raw.students || (raw.data && raw.data.results) || []
        const pagination = raw.pagination || {
          count: raw.totalStudents ?? raw.count ?? results.length,
          num_pages: raw.num_pages ?? 1,
          current_page: raw.current_page ?? (queryParams.page || 1),
          page_size: raw.page_size ?? (queryParams.page_size || 10),
        }

        this.studentsTableItems = {
          ...raw,
          results,
          pagination,
        }

        const isAllVersions = !this.studentsFilterVersion || this.studentsFilterVersion === 'all'
        if (isAllVersions) {
          if (raw.totalStudents !== undefined) {
            this.totalStudentsCount = raw.totalStudents
          } else if (pagination.count !== undefined) {
            this.totalStudentsCount = pagination.count
          }
        }

        if (raw.uniqueCentersCount !== undefined) {
          this.backendUniqueCentersCount = raw.uniqueCentersCount
        }
        if (raw.uniqueSchoolsCount !== undefined) {
          this.backendUniqueSchoolsCount = raw.uniqueSchoolsCount
        }
        if (raw.uniqueDirectoratesCount !== undefined) {
          this.backendUniqueDirectoratesCount = raw.uniqueDirectoratesCount
        }
        if (raw.uniqueGovernoratesCount !== undefined) {
          this.backendUniqueGovernoratesCount = raw.uniqueGovernoratesCount
        }
        if (Array.isArray(raw.geographicBreakdown)) {
          this.geographicBreakdown = raw.geographicBreakdown
        }
      } catch (err) {
        console.error("Failed to load registered students", err)
        this.studentsTableItems = { results: [], pagination: { count: 0, num_pages: 1, current_page: 1 } }
      } finally {
        this.loadingStudents = false
      }
    },

    closeDashboard() { 
      this.selectedExam = null 
      this.examDetails = null
      this.examDashboardData = null
      this.studentsFilterVersion = 'all'
      this.totalStudentsCount = 0
      this.backendUniqueCentersCount = 0
      this.backendUniqueSchoolsCount = 0
      this.backendUniqueDirectoratesCount = 0
      this.backendUniqueGovernoratesCount = 0
      this.geographicBreakdown = []
      this.studentsTableItems = { results: [], pagination: { count: 0, num_pages: 1, current_page: 1, page_size: 10 } }
      this.printPreviewDialog = false
    },

    async openPrintDialog(type = 'questions') {
      this.printModalType = type
      this.printVersionIndex = this.activeVersionIndex || 0
      this.printSheetMode = type === 'key' ? 'key' : 'blank'
      this.printPreviewDialog = true
      if (!this.examDetails && this.selectedExam?.id) {
        try {
          this.examDetails = await examsService.getExamModelsDetails(this.selectedExam.id, { include_questions: false })
        } catch (err) {
          console.error("Error loading exam details:", err)
        }
      }
      await this.ensureDashboardVersionQuestions(this.printVersionIndex)
    },

    triggerPrint() {
      window.print()
    },

    goToExamPrint(exam, type) {
      this.openPrintDialog(type)
    },

    getCorrectOptionLabel(question) {
      const labels = ['أ', 'ب', 'ج', 'د']
      if (question.options && question.options.length) {
        const idx = question.options.findIndex(o => o.isTrue)
        if (idx >= 0) return labels[idx]
      }
      if (question.questionType === 'صح وخطأ') return question.isTrue ? 'أ (صواب)' : 'ب (خطأ)'
      return '?'
    },

    getCorrectOptionText(question) {
      if (question.options && question.options.length) {
        const correct = question.options.find(o => o.isTrue)
        if (correct) return correct.text
      }
      if (question.questionType === 'صح وخطأ') return question.isTrue ? 'صواب' : 'خطأ'
      return 'غير محدد'
    },
  },
}
</script>

<style scoped>
.exam-archive-page {
  color: rgb(var(--v-theme-on-surface));
}


.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}

.border-subtle {
  border: 1px solid rgba(var(--v-border-color), 0.12);
  background: rgb(var(--v-theme-background));
}

.question-preview-box {
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.option-badge {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 1.5px solid currentColor;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: bold;
}

.premium-list-item {
  border-radius: 8px !important;
  margin-bottom: 2px;
}

.premium-list-item:hover {
  background: rgba(var(--v-theme-primary), 0.06) !important;
}

.gap-1 {
  gap: 4px;
}

.gap-2 {
  gap: 8px;
}

.gap-3 {
  gap: 12px;
}

.gap-4 {
  gap: 16px;
}

/* Printable Sheet & Preview Dialog Styles */
.print-modal-body {
  background-color: #f1f5f9;
}

.printable-exam-sheet {
  background: #ffffff;
  color: #0f172a;
  max-width: 900px;
  width: 100%;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08);
  border: 1px solid #e2e8f0;
}

.paper-badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 12px;
  border-radius: 8px;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  font-size: 0.85rem;
  color: #334155;
}

.student-info-box {
  background: #f8fafc;
  border-color: #e2e8f0;
}

.q-number-badge {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #0284c7;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.85rem;
}

.option-pill {
  border: 1px solid #e2e8f0;
  background: #f8fafc;
}

.option-circle {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 1.5px solid #0284c7;
  color: #0284c7;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.75rem;
  font-weight: bold;
}

.dotted-underline {
  border-bottom: 1.5px dotted #94a3b8;
  height: 16px;
}

/* Bubble Sheets */
.bubble-grid-container {
  display: flex;
  gap: 16px;
  justify-content: space-around;
  flex-wrap: wrap;
}

.bubble-column {
  min-width: 180px;
  background: #f8fafc;
  border-color: #e2e8f0;
}

.bubble-circle {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 1.5px solid #64748b;
  background: #ffffff;
  color: #1e293b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.75rem;
  font-weight: bold;
}

.bubble-filled {
  background-color: #0f172a !important;
  color: #ffffff !important;
  border-color: #0f172a !important;
}

.id-box {
  width: 22px;
  height: 26px;
  border: 1.5px solid #64748b;
  border-radius: 4px;
}

.exam-dialog-title-wrap {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.exam-dialog-title-text {
  font-size: 1.05rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.3;
}

.exam-status-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 6px;
  font-size: 0.72rem;
  font-weight: 700;
  border: 1px solid transparent;
}

.exam-status-badge.is-approved {
  background: rgba(22, 163, 74, 0.1);
  color: #15803d;
  border-color: rgba(22, 163, 74, 0.25);
}

.exam-status-badge.is-draft {
  background: rgba(217, 119, 6, 0.1);
  color: #b45309;
  border-color: rgba(217, 119, 6, 0.25);
}

.exam-meta-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 0.76rem;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.exam-meta-sep {
  opacity: 0.38;
}

.exam-details-sheet {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 8px 14px 4px;
}

.exam-kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border: 1px solid rgba(148, 163, 184, 0.26);
  border-radius: 10px;
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
}

.exam-kpi-cell {
  padding: 12px 14px;
  border-inline-end: 1px solid rgba(148, 163, 184, 0.22);
}

.exam-kpi-cell:last-child {
  border-inline-end: none;
}

.exam-kpi-label {
  font-size: 0.72rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.58);
  margin-bottom: 4px;
}

.exam-kpi-value {
  font-size: 0.95rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  font-variant-numeric: tabular-nums;
}

.exam-kpi-sub {
  font-size: 0.72rem;
  color: rgba(var(--v-theme-on-surface), 0.56);
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.exam-doc-card {
  border: 1px solid rgba(148, 163, 184, 0.26);
  border-radius: 10px;
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
}

.exam-doc-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 14px;
  background: rgba(148, 163, 184, 0.06);
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
}

.exam-doc-card-title {
  display: inline-flex;
  align-items: center;
  font-size: 0.8rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}

.exam-doc-card-subtitle {
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.exam-targets-section {
  padding: 10px 14px 12px;
  border-top: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(148, 163, 184, 0.03);
}

.exam-targets-header {
  font-size: 0.75rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.72);
  margin-bottom: 8px;
}

.exam-targets-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 6px;
}

.exam-target-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 7px;
  border: 1px solid rgba(148, 163, 184, 0.24);
  background: rgb(var(--v-theme-surface));
  font-size: 0.78rem;
  color: rgb(var(--v-theme-on-surface));
}

.exam-target-index {
  width: 20px;
  height: 20px;
  border-radius: 5px;
  background: rgba(148, 163, 184, 0.14);
  color: rgba(var(--v-theme-on-surface), 0.72);
  font-size: 0.7rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.exam-target-name {
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 640px) {
  .exam-kpi-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .exam-kpi-cell:nth-child(2) {
    border-inline-end: none;
  }
  .exam-kpi-cell:nth-child(1),
  .exam-kpi-cell:nth-child(2) {
    border-bottom: 1px solid rgba(148, 163, 184, 0.22);
  }
}

.official-spec-table td {
  border-bottom: 1px solid rgba(148, 163, 184, 0.2) !important;
  padding: 9px 14px !important;
  font-size: 0.8125rem;
}

.official-spec-table tr:last-child td {
  border-bottom: none !important;
}

.official-spec-table .spec-label {
  width: 17%;
  white-space: nowrap;
  color: rgba(var(--v-theme-on-surface), 0.62);
  font-weight: 600;
  background: rgba(148, 163, 184, 0.06);
}

.official-spec-table .spec-value {
  width: 33%;
  color: rgb(var(--v-theme-on-surface));
}

.model-pills-rail {
  display: flex;
  align-items: center;
  gap: 6px;
  overflow-x: auto;
  max-width: 100%;
  padding-bottom: 4px;
  scrollbar-width: thin;
}

.model-pill-btn {
  flex: 0 0 auto;
  padding: 4px 11px;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.35);
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-on-surface));
  font-size: 0.78rem;
  font-weight: 700;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  cursor: pointer;
  transition: all 0.15s ease;
}

.model-pill-btn:hover {
  border-color: rgb(var(--v-theme-primary));
  color: rgb(var(--v-theme-primary));
}

.model-pill-btn.is-active {
  background: rgb(var(--v-theme-primary));
  border-color: rgb(var(--v-theme-primary));
  color: #ffffff;
}

.official-q-row {
  padding: 12px 16px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
}

.official-q-row:last-child {
  border-bottom: none;
}

.official-q-row:nth-child(even) {
  background: rgba(148, 163, 184, 0.035);
}

.official-q-num {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
  border: 1px solid rgba(var(--v-theme-primary), 0.24);
  font-weight: 800;
  font-size: 0.8rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.official-q-stem {
  font-size: 0.92rem;
  font-weight: 700;
  line-height: 1.65;
  color: rgb(var(--v-theme-on-surface));
}

.official-q-mark {
  font-size: 0.72rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(148, 163, 184, 0.14);
  color: rgba(var(--v-theme-on-surface), 0.78);
  white-space: nowrap;
}

.official-q-img {
  max-height: 180px;
  max-width: 100%;
  object-fit: contain;
}

.official-options-grid {
  display: grid;
  gap: 8px;
}

.official-options-grid.is-tf {
  grid-template-columns: repeat(2, minmax(140px, 240px));
}

.official-options-grid.is-mcq {
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
}

.official-option-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: rgb(var(--v-theme-surface));
  font-size: 0.84rem;
}

.official-option-item.is-correct {
  border-color: rgba(22, 163, 74, 0.55);
  background: rgba(22, 163, 74, 0.08);
  font-weight: 700;
}

.official-opt-letter {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 1.5px solid rgba(100, 116, 139, 0.55);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.75rem;
  font-weight: 800;
  flex-shrink: 0;
}

.official-option-item.is-correct .official-opt-letter {
  background: #16a34a;
  border-color: #16a34a;
  color: #ffffff;
}

.answer-key-matrix {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(66px, 1fr));
  gap: 6px;
}

.ak-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 8px;
  border-radius: 7px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: rgb(var(--v-theme-surface));
  font-size: 0.78rem;
}

.ak-num {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.ak-ans {
  font-weight: 900;
  color: #15803d;
}

.official-key-table th {
  background: rgba(148, 163, 184, 0.08) !important;
  font-size: 0.8rem !important;
}

/* ── Official Exam Workspace & Seating Roster (Calm Institutional Design) ── */
.dash-header-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(148, 163, 184, 0.28);
  border-radius: 12px;
  overflow: hidden;
}

.dash-breadcrumb-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding: 10px 18px;
  background: rgba(148, 163, 184, 0.06);
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
}

.dash-back-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px 3px 10px;
  margin-inline-start: -8px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: rgb(var(--v-theme-primary));
  font-size: 0.8rem;
  font-weight: 700;
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.dash-back-link:hover {
  background: rgba(var(--v-theme-primary), 0.08);
}

.dash-crumb-sep {
  color: rgba(var(--v-theme-on-surface), 0.35);
  font-size: 0.8rem;
}

.dash-crumb-code {
  font-size: 0.78rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.dash-mode-text {
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.58);
}

.dash-header-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
  padding: 16px 18px;
}

.dash-title {
  font-size: 1.25rem;
  font-weight: 800;
  line-height: 1.35;
  color: rgb(var(--v-theme-on-surface));
  margin: 0 0 4px 0;
}

.dash-meta-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 0.8125rem;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.64);
}

.dash-meta-dot {
  color: rgba(var(--v-theme-on-surface), 0.3);
}

.dash-neutral-btn {
  border-color: rgba(148, 163, 184, 0.42) !important;
  color: rgb(var(--v-theme-on-surface)) !important;
}

.dash-workspace-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(148, 163, 184, 0.28);
  border-radius: 12px;
  overflow: hidden;
}

.dash-tabs-bar {
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(148, 163, 184, 0.03);
}

.dash-tab-item {
  font-weight: 700 !important;
  font-size: 0.85rem !important;
  letter-spacing: 0 !important;
  min-height: 46px !important;
}

.dash-tab-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 20px;
  padding: 0 6px;
  margin-inline-start: 7px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  background: rgba(148, 163, 184, 0.16);
  color: rgba(var(--v-theme-on-surface), 0.78);
}

.dash-kpi-strip {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  border: 1px solid rgba(148, 163, 184, 0.26);
  border-radius: 10px;
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
}

.dash-kpi-cell {
  padding: 13px 16px;
  border-inline-end: 1px solid rgba(148, 163, 184, 0.22);
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.dash-kpi-cell:last-child {
  border-inline-end: none;
}

.dash-kpi-cell.is-primary {
  background: rgba(var(--v-theme-primary), 0.04);
}

.dash-kpi-label {
  font-size: 0.74rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.dash-kpi-val {
  font-size: 1.25rem;
  font-weight: 800;
  line-height: 1.2;
  color: rgb(var(--v-theme-on-surface));
  font-variant-numeric: tabular-nums;
}

.dash-kpi-cell.is-primary .dash-kpi-val {
  color: rgb(var(--v-theme-primary));
}

.dash-count-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 0.72rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  background: rgba(148, 163, 184, 0.14);
  color: rgba(var(--v-theme-on-surface), 0.72);
}

.dash-model-tag {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 6px;
  border: 1px solid rgba(148, 163, 184, 0.34);
  background: rgba(148, 163, 184, 0.08);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.78rem;
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
}

.dash-check-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.24);
  background: rgba(148, 163, 184, 0.04);
}

.dash-check-label {
  font-size: 0.8125rem;
  font-weight: 600;
  color: rgb(var(--v-theme-on-surface));
}

.dash-check-val {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.78rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.78);
}

.exam-status-dot.is-ok {
  background: #16a34a;
}

.exam-status-dot.is-wait {
  background: #d97706;
}

.dash-mini-geo-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border: 1px solid rgba(148, 163, 184, 0.24);
  border-radius: 8px;
  overflow: hidden;
  background: rgb(var(--v-theme-surface));
}

.dash-mini-geo-cell {
  padding: 9px 6px;
  text-align: center;
  border-inline-end: 1px solid rgba(148, 163, 184, 0.2);
}

.dash-mini-geo-cell:last-child {
  border-inline-end: none;
}

.dash-mini-geo-val {
  font-size: 1rem;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-on-surface));
}

.dash-mini-geo-lbl {
  font-size: 0.7rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.58);
}

.dash-subbar {
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.26);
  background: rgba(148, 163, 184, 0.05);
}

.dash-border-t {
  border-top: 1px solid rgba(148, 163, 184, 0.22);
}

.dash-border-b {
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
}

.dash-tinted-head {
  background: rgba(148, 163, 184, 0.06);
}

.dash-model-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 11px 14px;
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.26);
  background: rgb(var(--v-theme-surface));
}

.dash-inline-meta {
  font-size: 0.78rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.dash-geo-table tbody tr:hover {
  background: rgba(148, 163, 184, 0.05);
}

@media (max-width: 960px) {
  .dash-kpi-strip {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .dash-kpi-cell:nth-child(3) {
    border-inline-end: none;
  }
  .dash-kpi-cell:nth-child(1),
  .dash-kpi-cell:nth-child(2),
  .dash-kpi-cell:nth-child(3) {
    border-bottom: 1px solid rgba(148, 163, 184, 0.22);
  }
}

@media (max-width: 600px) {
  .dash-kpi-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .dash-kpi-cell:nth-child(even) {
    border-inline-end: none;
  }
  .dash-kpi-cell:nth-child(3) {
    border-inline-end: 1px solid rgba(148, 163, 184, 0.22);
  }
  .dash-kpi-cell:nth-child(1),
  .dash-kpi-cell:nth-child(2),
  .dash-kpi-cell:nth-child(3),
  .dash-kpi-cell:nth-child(4) {
    border-bottom: 1px solid rgba(148, 163, 184, 0.22);
  }
}

@media print {
  body * {
    visibility: hidden;
  }
  .printable-exam-sheet, .printable-exam-sheet * {
    visibility: visible;
  }
  .printable-exam-sheet {
    position: absolute !important;
    left: 0 !important;
    top: 0 !important;
    width: 100% !important;
    max-width: 100% !important;
    margin: 0 !important;
    padding: 15mm !important;
    background: white !important;
    color: black !important;
    box-shadow: none !important;
    border: none !important;
  }
  .d-print-none {
    display: none !important;
  }
  .q-number-badge {
    background: #000 !important;
    color: #fff !important;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }
  .bubble-filled {
    background-color: #000 !important;
    color: #fff !important;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }
}
</style>
