<template>
  <div class="qb-review-page-v4">
    <!-- Official Queue Navigation & Reviewer Role Strip -->
    <div class="main-card rounded-2xl mb-5 overflow-hidden">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 px-4 pt-2 border-b">
        <v-tabs v-model="queueMode" color="primary" align-tabs="start" density="comfortable" @update:model-value="onQueueModeChanged">
          <v-tab value="my_pending" class="font-weight-bold">
            بانتظار مراجعتي
            <span class="rq-count-pill ms-2">{{ reviewStats.my_pending_count || 0 }}</span>
            <span v-if="reviewStats.returned_to_me_count > 0" class="rq-count-pill is-warn ms-1" title="أسئلة مُعادة إليك من محكّم لاحق">
              {{ reviewStats.returned_to_me_count }} مُعاد
            </span>
          </v-tab>
          <v-tab value="my_history" class="font-weight-bold">
            ما قمت بمراجعته
            <span class="rq-count-pill ms-2">{{ reviewStats.my_history_count || 0 }}</span>
          </v-tab>
          <v-tab v-if="reviewStats.is_admin" value="all_monitoring" class="font-weight-bold">
            مراقبة جميع المسارات
            <span class="rq-count-pill ms-2">{{ reviewStats.all_pending_count || 0 }}</span>
          </v-tab>
        </v-tabs>

        <div v-if="reviewStats.is_admin" class="py-1">
          <custom-btn
            type="show"
            label="إعدادات المسارات والمحكّمين"
            icon="mdi-sitemap-outline"
            color="primary"
            variant="outlined"
            class="font-weight-bold"
            :click="goToWorkflowSettings"
          />
        </div>
      </div>

      <div v-if="reviewStats.my_stages && reviewStats.my_stages.length" class="px-4 py-2 d-flex align-center flex-wrap gap-2 text-caption rq-stages-strip">
        <v-icon size="15" color="primary">mdi-badge-account-horizontal-outline</v-icon>
        <span class="font-weight-bold text-medium-emphasis">مراحل التحكيم المُسندة لحسابك:</span>
        <span v-for="st in reviewStats.my_stages" :key="st.id" class="rq-assigned-tag">
          {{ st.name }} — <span class="text-medium-emphasis">{{ st.workflow_name }}</span>
        </span>
      </div>
    </div>

    <!-- Filters Control Bar (Theme Compatible) -->
    <filter-fields label="تصفية نتائج المراجعة" class="main-card border-0 pa-5 rounded-2xl mb-6">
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

        <!-- Status Filter (shown in History / Monitoring modes) -->
        <auto-list
          v-if="queueMode !== 'my_pending'"
          v-model="filterStatus"
          name="LocalTextOption"
          :objects="statusOptions"
          cols="3"
          label="حالة السؤال"
          icon="flag-outline"
          :add="false"
        />

        <!-- الظهور مشروط باختيار نوع المؤسسة: مدارس أو جامعات أو معاهد -->
        <template v-if="filterInstitutionType">
          <!-- 🏫 School Filters -->
          <template v-if="filterInstitutionType === 'school'">
            <auto-list
              v-model="filterStage"
              name="Stage"
              label="المرحلة الدراسية"
              cols="3"
              :add="false"
              @update:model-value="() => { filterClassTrack = null; filterSubject = null; }"
            />
            <auto-list
              v-model="filterClassTrack"
              name="ClassTrackByStage"
              :param="filterStage"
              label="الصف والمسار"
              cols="3"
              :add="false"
              :disabled="!filterStage"
              @update:model-value="filterSubject = null"
            />
            <auto-list
              v-model="filterSubject"
              name="SubjectByClassTrack"
              :param="filterClassTrack"
              label="المادة الدراسية"
              cols="3"
              :add="false"
              :disabled="!filterClassTrack"
              @update:model-value="filterUnit = null"
            />
          </template>

          <!-- 🎓 University Filters -->
          <template v-if="filterInstitutionType === 'university'">
            <auto-list
              v-model="filterCollege"
              name="College"
              label="الكلية الجامعية"
              cols="3"
              :add="false"
              @update:model-value="onCollegeChange"
            />
            <auto-list
              v-model="filterDepartment"
              name="DepartmentByCollege"
              :param="filterCollege"
              label="القسم الأكاديمي"
              cols="3"
              :add="false"
              :disabled="!filterCollege"
              @update:model-value="filterSpecialization = null"
            />
            <auto-list
              v-model="filterSpecialization"
              name="Specialization"
              :param="filterDepartment"
              label="التخصص والبرنامج"
              cols="3"
              :add="false"
              :disabled="!filterDepartment"
            />
            <auto-list
              v-model="filterSemesterSubject"
              name="SemesterSubject"
              :param="filterSpecialization"
              label="مقرر الفصل الجامعي"
              cols="3"
              :add="false"
              @update:model-value="filterUnit = null"
            />
          </template>

          <!-- 🏢 Institute Filters -->
          <template v-if="filterInstitutionType === 'institute'">
            <auto-list
              v-model="filterInstituteField"
              name="InstituteField"
              label="المجال المهني"
              cols="3"
              :add="false"
              @update:model-value="filterInstituteSpecialization = null"
            />
            <auto-list
              v-model="filterInstituteEducationSystem"
              name="InstituteEducationSystem"
              label="نظام التعليم"
              cols="3"
              :add="false"
              @update:model-value="filterInstituteSpecialization = null"
            />
            <auto-list
              v-model="filterInstituteSpecialization"
              name="InstituteSpecialization"
              :param="filterInstituteSpecParam"
              label="التخصص المهني"
              cols="3"
              :add="false"
              :disabled="!filterInstituteField && !filterInstituteEducationSystem"
              @update:model-value="filterInstituteCurriculum = null"
            />
            <auto-list
              v-model="filterInstituteCurriculum"
              name="InstituteCurriculum"
              :param="filterInstituteSpecialization"
              label="الخطة الدراسية"
              cols="3"
              :add="false"
              :disabled="!filterInstituteSpecialization"
              @update:model-value="filterInstituteSubject = null"
            />
            <auto-list
              v-model="filterInstituteSubject"
              name="InstituteSubject"
              :param="filterInstituteCurriculum"
              label="المادة التدريبية"
              cols="3"
              :add="false"
              :disabled="!filterInstituteCurriculum"
              @update:model-value="filterUnit = null"
            />
          </template>

          <!-- Unit / Topic Filter (الوحدة للمدارس ومفردة المقرر للجامعات والوحدة التدريبية للمعاهد) -->
          <auto-list
            v-model="filterUnit"
            name="UnitBySubject"
            :param="filterUnitParam"
            :label="filterInstitutionType === 'university' ? 'مفردة / موضوع المقرر' : (filterInstitutionType === 'institute' ? 'الوحدة التدريبية' : 'الوحدة الدراسية')"
            cols="3"
            :add="false"
            :disabled="filterInstitutionType === 'university' ? !filterSemesterSubject : (filterInstitutionType === 'institute' ? !filterInstituteSubject : !filterSubject)"
          />
        </template>

        <!-- Filter Actions -->
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn type="show" label="عرض" color="primary" class="font-weight-bold px-6 mb-6"
            :click="getData" />
          <custom-btn type="cancel_filter" :click="resetFilters" variant="tonal" color="error" label="إلغاء الفلترة"
            class="font-weight-bold mb-6" />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- Questions Data Table -->
    <div class="main-card rounded-2xl overflow-hidden mb-8">
      <custom-data-table :items="tableItems" :getData="getData" :headers="headers" :customLoading="loading"
        :hasFilter="false" :log="false" :restore="false"
        :actionList="getRowActionList">
        <template v-slot:item-slot="{ item, key }">

          <!-- Author, Modifier & Excel Import (Same as Question Bank) -->
          <template v-if="key === 'audit' || key === 'author'">
            <div
              class="audit-table-cell py-1 px-2 rounded-lg cursor-pointer"
              @click="openAuditDialog(item)"
              title="انقر لعرض تفاصيل المنشئ وسجل التعديلات"
            >
              <div class="font-weight-bold text-caption text-truncate" style="max-width: 175px;">
                {{ item.author_name || item.created_by_username || getAuthorName(item) }}
                <span v-if="item.edit_count > 0" class="text-warning-darken-1 ms-1">({{ item.edit_count }} تعديل)</span>
              </div>
              <div class="text-caption text-disabled" style="font-size: 0.72rem !important;">
                {{ formatAuditDate(item.last_modified_at || item.created_at) }}
                <span
                  v-if="item.last_modified_by && item.last_modified_by !== (item.author_name || item.created_by_username)"
                  class="text-warning-darken-1"
                  :title="'آخر من عدّل: ' + item.last_modified_by"
                >
                  • {{ item.last_modified_by }}
                </span>
              </div>
            </div>
          </template>

          <!-- Content Snippet -->
          <div v-else-if="key === 'content'" class="text-body-2 text-truncate"
            style="max-width: 300px; white-space: normal; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;">
            <span
              v-html="$sanitizeHtml((item.questionType === 'صح وخطأ' || item.questionType === 'True/False') && !item.content ? '[صواب/خطأ بدون نص]' : item.content)"></span>
          </div>

          <!-- Subject -->
          <div v-else-if="key === 'subject'" class="d-flex flex-column align-start">
            <span>{{ getSubjectName(item) }}</span>
            <span v-if="filterInstitutionType === 'all' && item.institution_type" class="text-caption text-medium-emphasis">
              {{ item.institution_type === 'university' ? 'جامعي' : 'مدرسي' }}
            </span>
          </div>

          <!-- Question Type -->
          <div v-else-if="key === 'questionType'">
            <span>{{ item.questionType === 'True/False' ? 'صح وخطأ' : item.questionType }}</span>
          </div>

          <!-- Difficulty -->
          <div v-else-if="key === 'difficulty'">
            <span class="text-body-2 font-weight-medium">{{ getDifficultyText(item.difficulty) }}</span>
          </div>

          <!-- Approval Stage & Return Badge -->
          <div v-else-if="key === 'approval_stage'" class="py-1">
            <div class="d-flex align-center gap-1 flex-wrap">
              <span class="text-caption font-weight-bold">
                {{ item.approval_summary?.stage_badge_text || getStatusText(item.status) }}
              </span>
              <span v-if="item.approval_summary?.is_returned" class="rq-returned-tag" :title="item.approval_summary.returned_reason">
                مُعاد
              </span>
            </div>
            <div
              v-if="queueMode !== 'my_pending' && item.approval_summary?.current_reviewer_name"
              class="text-caption text-medium-emphasis"
              style="font-size: 0.72rem !important;"
            >
              عند: {{ item.approval_summary.current_reviewer_name }}
            </div>
            <div
              v-else-if="item.approval_summary?.is_returned && item.approval_summary?.returned_reason"
              class="text-caption text-warning-darken-2 text-truncate"
              style="max-width: 195px; font-size: 0.72rem !important;"
              :title="item.approval_summary.returned_reason"
            >
              {{ item.approval_summary.returned_reason }}
            </div>
          </div>

          <!-- Status -->
          <div v-else-if="key === 'status'">
            <v-chip size="small" :color="getStatusColor(item.status)" class="font-weight-bold" variant="tonal">
              {{ getStatusText(item.status) }}
            </v-chip>
          </div>
        </template>
      </custom-data-table>
    </div>

    <!-- View Question Dialog (Refined Modern Institutional Dossier) -->
    <CustomDialog v-model="viewDialog" width="980" height="88vh" :showClose="true">
      <template #title>
        <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-3 pe-2">
          <div class="d-flex align-center gap-3">
            <div class="q-header-emblem">
              <v-icon size="22" color="primary">mdi-file-document-check-outline</v-icon>
            </div>
            <div class="d-flex flex-column gap-1">
              <div class="d-flex align-center gap-2 flex-wrap">
                <span class="text-h6 font-weight-bold q-dossier-heading">
                  معاينة وفحص السؤال
                </span>
                <span v-if="selectedQuestion" class="q-ref-code font-mono">
                  #{{ selectedQuestion.id }}
                </span>
                <span
                  v-if="selectedQuestion"
                  class="q-status-tag"
                  :class="`is-${getStatusColor(selectedQuestion.status)}`"
                >
                  <span class="q-status-dot"></span>
                  <span>{{ getStatusText(selectedQuestion.status) }}</span>
                </span>
              </div>
              <div v-if="selectedQuestion" class="q-title-meta">
                <span>الإصدار v{{ selectedQuestion.version_number || 1 }}</span>
                <span class="q-meta-sep">•</span>
                <span>{{ getInstitutionLabel(selectedQuestion.institution_type) }}</span>
                <span class="q-meta-sep">•</span>
                <span class="font-weight-bold text-primary">{{ selectedQuestion.subject_name || getSubjectName(selectedQuestion) }}</span>
              </div>
            </div>
          </div>

          <div v-if="selectedQuestion?.parent_version" class="d-flex align-center">
            <custom-btn
              text="مقارنة الإصدارات"
              icon="mdi-source-branch"
              variant="tonal"
              color="primary"
              class="font-weight-bold"
              @click="openDiffDialog(selectedQuestion)"
            />
          </div>
        </div>
      </template>

      <template v-if="selectedQuestion">
        <div class="q-dossier-body">
          <!-- 1. Specification Tiles & Academic Pathway -->
          <div class="q-dossier-section mb-4">
            <div class="q-meta-grid">
              <div class="q-meta-cell">
                <div class="q-meta-icon">
                  <v-icon size="16" color="primary">mdi-shape-outline</v-icon>
                </div>
                <div class="q-meta-info">
                  <div class="q-meta-label">نوع السؤال</div>
                  <div class="q-meta-val">{{ getTypeText(selectedQuestion.questionType) }}</div>
                </div>
              </div>

              <div class="q-meta-cell">
                <div class="q-meta-icon">
                  <v-icon size="16" color="primary">mdi-gauge</v-icon>
                </div>
                <div class="q-meta-info">
                  <div class="q-meta-label">مستوى الصعوبة</div>
                  <div class="q-meta-val d-flex align-center gap-1">
                    <span class="q-diff-dot" :class="`is-${getDifficultyColor(selectedQuestion.difficulty)}`"></span>
                    <span>{{ getDifficultyText(selectedQuestion.difficulty) }}</span>
                  </div>
                </div>
              </div>

              <div class="q-meta-cell">
                <div class="q-meta-icon">
                  <v-icon size="16" color="primary">mdi-stairs</v-icon>
                </div>
                <div class="q-meta-info">
                  <div class="q-meta-label">المستوى (بلوم)</div>
                  <div class="q-meta-val">
                    {{ selectedQuestion.bloomLevel ? getBloomText(selectedQuestion.bloomLevel) : 'غير محدد' }}
                  </div>
                </div>
              </div>

              <div class="q-meta-cell">
                <div class="q-meta-icon">
                  <v-icon size="16" color="primary">mdi-seal-variant</v-icon>
                </div>
                <div class="q-meta-info">
                  <div class="q-meta-label">الدرجة المقررة</div>
                  <div class="q-meta-val">{{ selectedQuestion.defaultMark || 1 }} درجة</div>
                </div>
              </div>

              <div class="q-meta-cell">
                <div class="q-meta-icon">
                  <v-icon size="16" color="primary">mdi-clock-outline</v-icon>
                </div>
                <div class="q-meta-info">
                  <div class="q-meta-label">الزمن المتوقع</div>
                  <div class="q-meta-val">
                    {{ selectedQuestion.expected_time_minutes ? `${selectedQuestion.expected_time_minutes} دقيقة` : 'غير محدد' }}
                  </div>
                </div>
              </div>

              <div class="q-meta-cell">
                <div class="q-meta-icon">
                  <v-icon size="16" color="primary">
                    {{ isImportedFromExcel(selectedQuestion) ? 'mdi-file-excel-outline' : 'mdi-keyboard-outline' }}
                  </v-icon>
                </div>
                <div class="q-meta-info">
                  <div class="q-meta-label">مصدر الإدخال</div>
                  <div class="q-meta-val">
                    {{ isImportedFromExcel(selectedQuestion) ? 'ملف إكسل' : 'إدخال يدوي' }}
                  </div>
                </div>
              </div>
            </div>

            <!-- Academic Pathway Bar -->
            <div
              v-if="getAcademicHierarchy(selectedQuestion).length"
              class="q-pathway-bar"
            >
              <div class="q-pathway-title d-flex align-center gap-1">
                <v-icon size="15" color="primary">mdi-sitemap-outline</v-icon>
                <span>التصنيف الأكاديمي:</span>
              </div>
              <div class="q-pathway-items">
                <template v-for="(item, idx) in getAcademicHierarchy(selectedQuestion)" :key="idx">
                  <v-icon v-if="idx > 0" size="14" class="q-pathway-sep">mdi-chevron-left</v-icon>
                  <span class="q-pathway-item">
                    <span class="q-pathway-key">{{ item.label }}:</span>
                    <span class="q-pathway-val">{{ item.value }}</span>
                  </span>
                </template>
              </div>
            </div>
          </div>

          <!-- Rejection Reason Notice (if returned/rejected) -->
          <div
            v-if="selectedQuestion.status === 'مرفوض' && (selectedQuestion.rejectionReason || selectedQuestion.rejection_reason)"
            class="q-notice-box is-danger mb-4"
          >
            <div class="d-flex align-center gap-2 mb-1">
              <v-icon size="17" color="error">mdi-alert-circle-outline</v-icon>
              <div class="q-notice-title mb-0">سبب الإرجاع / الملاحظات المدوّنة</div>
            </div>
            <div class="q-notice-text">
              {{ selectedQuestion.rejectionReason || selectedQuestion.rejection_reason }}
            </div>
          </div>

          <!-- 4. Editorial Question & Answers Paper -->
          <div class="q-exam-sheet mb-4">
            <div class="q-exam-sheet-body">
              <!-- Description / Educational Note -->
              <div v-if="selectedQuestion.description" class="q-idea-strip mb-4">
                <v-icon size="17" color="primary" class="flex-shrink-0 mt-0.5">mdi-lightbulb-on-outline</v-icon>
                <div>
                  <span class="q-idea-label">المفهوم / الملاحظة التربوية:</span>
                  <span>{{ selectedQuestion.description }}</span>
                </div>
              </div>

              <!-- Question Image Frame -->
              <div v-if="selectedQuestion.image" class="q-image-box mb-4">
                <v-img :src="selectedQuestion.image" max-height="300" class="mx-auto" contain />
                <div class="q-image-caption">شكل توضيحي مرفق بالسؤال</div>
              </div>

              <!-- Question Stem -->
              <div
                class="question-body-rendered"
                v-html="$sanitizeHtml(selectedQuestion.content)"
              />
            </div>

            <!-- Answers Block -->
            <div class="q-answers-block">
              <!-- A) Multiple Choice / Single Choice Options -->
              <div v-if="getQuestionAnswers(selectedQuestion.id).length > 0" class="q-options-list">
                <div
                  v-for="(answer, i) in getQuestionAnswers(selectedQuestion.id)"
                  :key="answer.id || i"
                  class="q-option-row"
                  :class="{ 'is-correct': answer.isTrue }"
                >
                  <div class="q-option-main">
                    <span class="q-option-letter" :class="{ 'is-correct': answer.isTrue }">
                      {{ getOptionLetter(i) }}
                    </span>
                    <div class="q-option-content">
                      <div class="q-option-text" v-html="$sanitizeHtml(answer.text)" />
                      <v-img
                        v-if="answer.image"
                        :src="answer.image"
                        max-height="120"
                        contain
                        class="mt-2 q-option-img"
                      />
                      <div v-if="answer.latex" class="q-option-latex dir-ltr text-left">
                        <code>{{ answer.latex }}</code>
                      </div>
                    </div>
                  </div>

                  <span v-if="answer.isTrue" class="q-correct-mark">
                    <v-icon size="14">mdi-check-circle</v-icon>
                    <span>الإجابة الصحيحة</span>
                  </span>
                </div>
              </div>

              <!-- B) True / False Grid -->
              <div
                v-else-if="selectedQuestion.isTrue !== null && selectedQuestion.isTrue !== undefined"
                class="q-tf-grid"
              >
                <div class="q-tf-cell" :class="{ 'is-correct': selectedQuestion.isTrue }">
                  <div class="d-flex align-center gap-2">
                    <span class="q-option-letter" :class="{ 'is-correct': selectedQuestion.isTrue }">
                      <v-icon size="14">mdi-check</v-icon>
                    </span>
                    <span class="font-weight-bold text-body-2">صواب (True)</span>
                  </div>
                  <span v-if="selectedQuestion.isTrue" class="q-correct-mark">
                    <v-icon size="14">mdi-check-circle</v-icon>
                    <span>الإجابة الصحيحة</span>
                  </span>
                </div>

                <div class="q-tf-cell" :class="{ 'is-correct': !selectedQuestion.isTrue }">
                  <div class="d-flex align-center gap-2">
                    <span class="q-option-letter" :class="{ 'is-correct': !selectedQuestion.isTrue }">
                      <v-icon size="14">mdi-close</v-icon>
                    </span>
                    <span class="font-weight-bold text-body-2">خطأ (False)</span>
                  </div>
                  <span v-if="!selectedQuestion.isTrue" class="q-correct-mark">
                    <v-icon size="14">mdi-check-circle</v-icon>
                    <span>الإجابة الصحيحة</span>
                  </span>
                </div>
              </div>

              <!-- C) Essay / Fill in the Blanks Model Answer -->
              <div v-else-if="selectedQuestion.answerText" class="q-model-answer">
                <div class="q-model-answer-title">نموذج الإجابة ومعايير التصحيح</div>
                <div
                  class="text-body-2"
                  style="line-height: 1.9;"
                  v-html="$sanitizeHtml(selectedQuestion.answerText)"
                />
              </div>
            </div>
          </div>
        </div>
      </template>

      <template #actions>
        <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-3">
          <custom-btn
            label="إغلاق"
            variant="text"
            color="secondary"
            class="font-weight-bold px-4"
            :click="() => viewDialog = false"
          />

          <div class="d-flex align-center gap-2 flex-wrap">
            <template v-if="selectedQuestion && canReviewItem(selectedQuestion)">
              <custom-btn
                type="del"
                :label="getCompactReturnLabel(selectedQuestion)"
                :title="getReturnActionLabel(selectedQuestion)"
                icon="mdi-undo-variant"
                color="secondary"
                variant="tonal"
                class="font-weight-bold px-4"
                :click="() => { openRejectDialog(selectedQuestion); viewDialog = false; }"
              />

              <custom-btn
                v-if="!selectedQuestion.approval_summary?.require_checklist"
                label="تدقيق المعايير"
                icon="checkbox-marked-circle-outline"
                color="primary"
                variant="tonal"
                class="font-weight-bold px-4"
                :click="() => { openChecklistDialog(selectedQuestion); viewDialog = false; }"
              />

              <custom-btn
                type="add"
                :label="getCompactApproveLabel(selectedQuestion)"
                :title="getApproveActionLabel(selectedQuestion)"
                icon="mdi-check-decagram-outline"
                color="primary"
                variant="flat"
                class="font-weight-bold px-6"
                :loading="approvingDirectId === selectedQuestion.id"
                :click="() => { approveQuestion(selectedQuestion); viewDialog = false; }"
              />
            </template>

            <template v-else-if="selectedQuestion && selectedQuestion.status === 'معتمد'">
              <custom-btn
                v-if="selectedQuestion.approval_summary?.can_user_revoke_final"
                type="del"
                label="إلغاء الاعتماد النهائي"
                icon="mdi-undo-variant"
                color="secondary"
                variant="tonal"
                class="font-weight-bold px-4"
                :click="() => { openRevokeDialog(selectedQuestion); viewDialog = false; }"
              />
              <span class="q-status-tag is-success px-3 py-1">
                السؤال معتمد نهائياً
              </span>
            </template>

            <template v-else-if="selectedQuestion && selectedQuestion.approval_summary?.self_review_blocked">
              <span class="q-status-tag px-3 py-1">
                أنت مُعدّ هذا السؤال — يُعتمد من محكّم آخر
              </span>
            </template>
          </div>
        </div>
      </template>
    </CustomDialog>

    <!-- Audit & Approval Log Dialog -->
    <QuestionAuditDialog
      v-model="auditDialog"
      :question="auditQuestion"
      :loading="auditLoading"
    />

    <!-- Return / Revoke Approval Dialog -->
    <CustomDialog
      v-model="rejectDialog"
      width="540"
      :title="returnDialogTitle"
    >
      <div class="d-flex align-center gap-3 mb-4">
        <v-avatar color="warning" variant="tonal" size="44" rounded="xl">
          <v-icon size="24">mdi-undo-variant</v-icon>
        </v-avatar>
        <div class="text-body-2">
          <div class="font-weight-bold">{{ returnDialogSubtitle }}</div>
          <span class="text-caption text-medium-emphasis">يرجى تدوين سبب الإلغاء / الملاحظة ليظهر بوضوح في سجل التتبع وللمستلم</span>
        </div>
      </div>

      <custom-text-note v-model="rejectReason" placeholder="اكتب سبب الإلغاء أو الملاحظات المطلوبة بالتفصيل هنا..." rows="4"
        :rules="[rules.requiredWithMessage('يرجى كتابة السبب')]" variant="outlined" density="comfortable"
        rounded="xl" auto-grow hide-details="auto" class="mb-4" />

      <div class="text-caption font-weight-bold text-medium-emphasis mb-2">ملاحظات سريعة:</div>
      <v-chip-group v-model="selectedRejectReason" class="flex-wrap mb-4">
        <v-chip v-for="reason in quickRejectReasons" :key="reason" filter variant="tonal" color="primary"
          @click="rejectReason = reason">
          {{ reason }}
        </v-chip>
      </v-chip-group>

      <template #actions>
        <custom-btn label="إلغاء" variant="text" class="font-weight-bold" :click="() => rejectDialog = false" />
        <custom-btn type="del" :label="returnDialogConfirmLabel" color="error" class="font-weight-bold px-6"
          :loading="returningLoading" :disabled="!rejectReason" :click="rejectQuestion" />
      </template>
    </CustomDialog>

    <!-- Approve & Quality Checklist Dialog -->
    <QuestionApproveDialog
      v-model="checklistDialog"
      :question="questionToApprove"
      :subject-name="questionToApprove ? getSubjectName(questionToApprove) : ''"
      :loading="approvingWithChecklist"
      @confirm="confirmApprovalWithChecklist"
    />

    <!-- Question Diff Dialog -->
    <QuestionDiffDialog
      v-model="diffDialog"
      :v1-id="diffV1Id"
      :v2-id="diffV2Id"
    />

    <!-- Success Snackbar -->
    <CustomSnackBar v-model="snackbar" :color="snackbarColor" :text="snackbarText" />
  </div>
</template>

<script setup>
import { ref, computed, nextTick, watch, onMounted, getCurrentInstance } from 'vue'
import { rules } from '@/utils/validations'
import { bankService } from '@/services/bankService'
import { academicService } from '@/services/academicService'
import { usersService } from '@/services/usersService'
import QuestionDiffDialog from './QuestionDiffDialog.vue'
import QuestionAuditDialog from './components/QuestionAuditDialog.vue'
import QuestionApproveDialog from './components/QuestionApproveDialog.vue'

const { proxy } = getCurrentInstance()

// Queue Mode & Stats
const loading = ref(false)
const queueMode = ref('my_pending')
const reviewStats = ref({
  is_admin: false,
  my_pending_count: 0,
  returned_to_me_count: 0,
  my_history_count: 0,
  all_pending_count: 0,
  my_stages: [],
})
const approvingDirectId = ref(null)
const returningLoading = ref(false)
const returnDialogMode = ref('return_previous') // return_previous | revoke_final

// State
const filterInstitutionType = ref(null)
const institutionTypeOptions = [
  { text: 'تعليم مدرسي', value: 'school', icon: 'mdi-school' },
  { text: 'تعليم جامعي', value: 'university', icon: 'mdi-domain' },
  { text: 'معاهد وتدريب مهني', value: 'institute', icon: 'mdi-tools' },
]
const filterCollege = ref(null)
const filterDepartment = ref(null)
const filterSpecialization = ref(null)
const filterSemesterSubject = ref(null)

const filterInstituteField = ref(null)
const filterInstituteEducationSystem = ref(null)
const filterInstituteSpecialization = ref(null)
const filterInstituteCurriculum = ref(null)
const filterInstituteSubject = ref(null)

const filterInstituteSpecParam = computed(() => {
  const p = {}
  if (filterInstituteField.value) p.field = filterInstituteField.value
  if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
  return Object.keys(p).length ? p : null
})

const filterUnitParam = computed(() => {
  if (filterInstitutionType.value === 'university') {
    return filterSemesterSubject.value ? { institution_type: 'university', semester_subject: filterSemesterSubject.value } : null
  }
  if (filterInstitutionType.value === 'institute') {
    return filterInstituteSubject.value ? { institution_type: 'institute', institute_subject: filterInstituteSubject.value } : null
  }
  if (filterSubject.value) {
    return {
      institution_type: 'school',
      school_subject: filterSubject.value?.id || filterSubject.value,
      ...(filterClassTrack.value ? { class_track: filterClassTrack.value?.id || filterClassTrack.value } : {}),
    }
  }
  return null
})

const filterSubject = ref(null)
const filterUnit = ref(null)
const filterStage = ref(null)
const filterClassTrack = ref(null)
const filterStatus = ref(null)

const onInstitutionTypeChange = () => {
  filterStage.value = null
  filterClassTrack.value = null
  filterCollege.value = null
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
  filterInstituteField.value = null
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteCurriculum.value = null
  filterInstituteSubject.value = null
  filterSubject.value = null
  filterUnit.value = null
  getData()
}

const onCollegeChange = () => {
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
  filterUnit.value = null
}

const getQuestionAnswers = (questionId) => {
  if (!selectedQuestion.value) return []
  return selectedQuestion.value.options || selectedQuestion.value.answers || []
}

const auditDialog = ref(false)
const auditLoading = ref(false)
const auditQuestion = ref(null)

const openAuditDialog = async (question) => {
  if (!question) return
  auditQuestion.value = { ...question }
  auditDialog.value = true
  auditLoading.value = true
  try {
    const res = await proxy.$axios.get(`api/bank/question-review/${question.id}/`)
    const fullData = res.data?.data || res.data
    if (fullData) {
      auditQuestion.value = { ...auditQuestion.value, ...fullData }
    }
  } catch (err) {
    console.error("فشل في جلب سجل التدقيق:", err)
  } finally {
    auditLoading.value = false
  }
}

const viewDialog = ref(false)
const rejectDialog = ref(false)
const checklistDialog = ref(false)
const approvingWithChecklist = ref(false)
const questionToApprove = ref(null)

const diffDialog = ref(false)
const diffV1Id = ref(null)
const diffV2Id = ref(null)

const selectedQuestion = ref(null)
const questionToReject = ref(null)
const rejectReason = ref('')
const selectedRejectReason = ref()

// Local Data
const subjects = ref([])
const users = ref([])
const tableItems = ref({ results: [], pagination: {}, count: 0 })

const statusOptions = [
  { text: 'الكل', value: null },
  { text: 'بانتظار المراجعة', value: 'قيد المراجعة' },
  { text: 'معتمد', value: 'معتمد' },
  { text: 'مرفوض', value: 'مرفوض' },
  { text: 'مسودة', value: 'مسودة' },
]

const quickRejectReasons = [
  'صياغة غير واضحة',
  'الإجابة الصحيحة غير دقيقة',
  'لا يتناسب مع المستوى المحدد',
  'يحتاج إضافة صورة توضيحية',
]

const headers = computed(() => [
  { title: 'السؤال', key: 'content', sortable: false },
  { title: 'المادة / المقرر', key: 'subject', sortable: false },
  { title: 'نوع السؤال', key: 'questionType', sortable: false },
  { title: 'الصعوبة', key: 'difficulty', sortable: false },
  { title: 'مرحلة التحكيم', key: 'approval_stage', sortable: false },
  { title: 'الحالة', key: 'status', sortable: true },
  { title: 'المؤلف وآخر إجراء', key: 'audit', sortable: false },
])

const loadReviewStats = async () => {
  try {
    const res = await bankService.getReviewStats()
    if (res) {
      reviewStats.value = { ...reviewStats.value, ...res }
    }
  } catch (e) {
    console.warn('Could not load review stats:', e)
  }
}

const onQueueModeChanged = () => {
  filterStatus.value = null
  getData()
}

const goToWorkflowSettings = () => {
  try {
    proxy.$navigateTo({ name: 'approval-workflow-settings', blank: false })
  } catch {
    proxy.$router?.push('/approval-workflow-settings')
  }
}

onMounted(async () => {
  loadReviewStats()
  try {
    const [subjectsRes, usersRes] = await Promise.all([
      academicService.getSubjects(),
      usersService.getAll()
    ])
    subjects.value = (Array.isArray(subjectsRes) ? subjectsRes : subjectsRes?.data) || []
    users.value = (Array.isArray(usersRes) ? usersRes : usersRes?.data) || []
  } catch (error) {
    console.error("Failed to load base data", error)
  }
})

const extractVal = (v) => (v && typeof v === 'object' ? (v.id ?? v.value ?? null) : v)

const getData = async (params = null) => {
  loading.value = true
  try {
    let queryParams = {}
    if (params && params.params) {
      queryParams = { ...params.params, hasPagination: true }
    } else {
      queryParams = { page: 1, perPage: 10, hasPagination: true }
    }

    queryParams.queue_mode = queueMode.value || 'my_pending'

    if (filterInstitutionType.value && filterInstitutionType.value !== 'all') {
      queryParams.institution_type = filterInstitutionType.value
    }
    if (queueMode.value !== 'my_pending' && filterStatus.value) {
      queryParams.status = extractVal(filterStatus.value)
    }

    // School filters
    const stageId = extractVal(filterStage.value)
    if (stageId) queryParams.stage = stageId
    const classTrackId = extractVal(filterClassTrack.value)
    if (classTrackId) queryParams.class_track = classTrackId

    // University filters
    const collegeId = extractVal(filterCollege.value)
    if (collegeId) queryParams.college = collegeId
    const deptId = extractVal(filterDepartment.value)
    if (deptId) queryParams.department = deptId
    const specId = extractVal(filterSpecialization.value)
    if (specId) queryParams.specialization = specId
    const semSubjectId = extractVal(filterSemesterSubject.value)
    if (semSubjectId) queryParams.semester_subject = semSubjectId

    // Institute filters
    const instField = extractVal(filterInstituteField.value)
    if (instField) queryParams.institute_field = instField
    const instEdu = extractVal(filterInstituteEducationSystem.value)
    if (instEdu) queryParams.institute_education_system = instEdu
    const instSpec = extractVal(filterInstituteSpecialization.value)
    if (instSpec) queryParams.institute_specialization = instSpec
    const instSubId = extractVal(filterInstituteSubject.value)
    if (instSubId) queryParams.institute_subject = instSubId

    // Subject & Unit filters
    const subjectId = extractVal(filterSubject.value)
    if (subjectId) queryParams.subject = subjectId
    const unitId = extractVal(filterUnit.value)
    if (unitId) queryParams.unit = unitId

    const response = await proxy.$axios.get("api/bank/question-review/", { params: queryParams })
    tableItems.value = response?.data || response?.data?.data || { results: [], pagination: {} }
  } catch (err) {
    console.error("Failed to fetch review questions:", err)
  } finally {
    loading.value = false
  }
}

// Methods
const resetFilters = () => {
  filterInstitutionType.value = null
  filterCollege.value = null
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
  filterInstituteField.value = null
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteCurriculum.value = null
  filterInstituteSubject.value = null
  filterStage.value = null
  filterClassTrack.value = null
  filterSubject.value = null
  filterUnit.value = null
  filterStatus.value = null
  getData()
}

const isImportedFromExcel = (q) => {
  if (!q) return false
  return Boolean(
    q.is_imported ||
    q.import_session ||
    q.import_source === 'إكسل' ||
    q.status === 'مستورد' ||
    (q.audit_trail && q.audit_trail.some(a => a.action === 'استيراد جماعي'))
  )
}

const getAuthorName = (question) => {
  if (!question) return 'مؤلف غير معروف'
  if (typeof question === 'object') {
    if (question.author_name) return question.author_name
    if (question.created_by_username) return question.created_by_username
    const userId = question.createdBy
    if (!userId) return 'مؤلف غير معروف'
    const user = users.value.find(u => u.id === userId)
    return user ? (user.name || user.username || 'مؤلف غير معروف') : 'مؤلف غير معروف'
  }
  const user = users.value.find(u => u.id === question)
  return user ? (user.name || user.username || `مستخدم #${question}`) : `مستخدم #${question}`
}

const getSubjectName = (question) => {
  if (question?.subject_name) return question.subject_name
  if (!question?.fk_subject) return 'عام'
  const subject = subjects.value.find(s => s.id === question.fk_subject)
  return subject ? (subject.name_ar || subject.name) : 'عام'
}

const getUnitName = (question) => {
  if (question?.unit_name) return question.unit_name
  return question?.fk_unit ? `وحدة #${question.fk_unit}` : 'عام'
}

const getLessonName = (question) => {
  if (question?.lesson_name) return question.lesson_name
  return question?.lesson ? `درس #${question.lesson}` : 'عام'
}

const canReviewItem = (item) => {
  if (!item) return false
  if (item.approval_summary && typeof item.approval_summary.can_user_review === 'boolean') {
    return item.approval_summary.can_user_review
  }
  return false
}

const getApproveActionLabel = (item) => {
  const s = item?.approval_summary
  if (!s || s.is_final_stage) {
    return 'اعتماد نهائي وإدراج في البنك'
  }
  if (s.next_stage_name) {
    return `اعتماد وتحويل إلى (${s.next_stage_name})`
  }
  return 'اعتماد المرحلة وتحويل للتالي'
}

const getCompactApproveLabel = (item) => {
  const s = item?.approval_summary
  if (!s || s.is_final_stage) return 'اعتماد نهائي'
  return 'اعتماد وتحويل للتالي'
}

const getReturnActionLabel = (item) => {
  const s = item?.approval_summary
  if (!s || s.returns_to_author) {
    return 'إرجاع إلى المُعدّ للتعديل'
  }
  if (s.prev_stage_name) {
    return `إلغاء الاعتماد وإرجاع إلى (${s.prev_stage_name})`
  }
  return 'إلغاء الاعتماد وإرجاع للسابق'
}

const getCompactReturnLabel = (item) => {
  const s = item?.approval_summary
  if (!s || s.returns_to_author) return 'إرجاع للمُعدّ'
  return 'إرجاع للسابق'
}

const getRowActionList = (item) => {
  const actions = [
    { title_ar: 'معاينة وفحص السؤال', title_en: 'Preview', click: () => viewQuestion(item) },
    { title_ar: 'سجل الاعتماد والتدقيق', title_en: 'Audit Log', click: () => openAuditDialog(item) },
  ]
  if (item.parent_version || item.version_number > 1) {
    actions.push({
      title_ar: `مقارنة النسخ (Diff v${item.version_number})`,
      title_en: 'Compare Versions',
      click: () => openDiffDialog(item),
    })
  }
  if (canReviewItem(item)) {
    actions.push({
      title_ar: getApproveActionLabel(item),
      title_en: 'Approve Stage',
      click: () => approveQuestion(item),
    })
    if (!item.approval_summary?.require_checklist) {
      actions.push({
        title_ar: 'اعتماد مع قائمة تدقيق المعايير',
        title_en: 'Approve with Checklist',
        click: () => openChecklistDialog(item),
      })
    }
    actions.push({
      title_ar: getReturnActionLabel(item),
      title_en: 'Return to Previous',
      click: () => openRejectDialog(item),
    })
  } else if (item.status === 'معتمد' && item.approval_summary?.can_user_revoke_final) {
    actions.push({
      title_ar: 'إلغاء الاعتماد النهائي وإرجاع للمراجعة',
      title_en: 'Revoke Final Approval',
      click: () => openRevokeDialog(item),
    })
  }
  return actions
}

const returnDialogTitle = computed(() => {
  if (returnDialogMode.value === 'revoke_final') {
    return 'إلغاء الاعتماد النهائي للسؤال'
  }
  const s = questionToReject.value?.approval_summary
  if (s && !s.returns_to_author && s.prev_stage_name) {
    return `إلغاء الاعتماد وإرجاع إلى: ${s.prev_stage_name}`
  }
  return 'إرجاع السؤال إلى المُعدّ للتعديل'
})

const returnDialogSubtitle = computed(() => {
  if (returnDialogMode.value === 'revoke_final') {
    return 'سيتم إلغاء الاعتماد النهائي وإعادة السؤال إلى مسار المراجعة'
  }
  const s = questionToReject.value?.approval_summary
  if (s && !s.returns_to_author && s.prev_stage_name) {
    const rev = s.prev_reviewer_name ? ` (${s.prev_reviewer_name})` : ''
    return `سينتقل السؤال تلقائياً إلى المرحلة السابقة: ${s.prev_stage_name}${rev} ويختفي من قائمتك`
  }
  const author = questionToReject.value?.author_name || questionToReject.value?.created_by_username || 'المُعدّ'
  return `سيعود السؤال تلقائياً إلى المُعدّ (${author}) لتعديله وإعادة إرساله`
})

const returnDialogConfirmLabel = computed(() => {
  if (returnDialogMode.value === 'revoke_final') return 'تأكيد إلغاء الاعتماد النهائي'
  const s = questionToReject.value?.approval_summary
  if (s && !s.returns_to_author) return 'تأكيد الإلغاء والإرجاع للمحكّم السابق'
  return 'تأكيد الإرجاع للمُعدّ'
})

const viewQuestion = async (question) => {
  if (!question) return
  selectedQuestion.value = { ...question }
  viewDialog.value = true
  try {
    const res = await proxy.$axios.get(`api/bank/question-review/${question.id}/`)
    const full = res?.data?.data || res?.data
    if (full) {
      selectedQuestion.value = { ...selectedQuestion.value, ...full }
    }
  } catch (e) {
    console.warn("Could not fetch detailed question data, using cached item", e)
  }
}

const openChecklistDialog = (question) => {
  questionToApprove.value = question
  checklistDialog.value = true
}

const confirmApprovalWithChecklist = async (checklistPayload) => {
  if (!questionToApprove.value) return
  approvingWithChecklist.value = true
  try {
    const res = await bankService.approveReviewQuestion(questionToApprove.value.id, {
      checklist: checklistPayload || {}
    })
    proxy.$alert("success", { message: res?.message || "تم اعتماد المرحلة بنجاح", title: "عملية ناجحة" })
    checklistDialog.value = false
    await Promise.all([getData(), loadReviewStats()])
  } catch (error) {
    const msg = error?.response?.data?.message || error?.response?.data?.error || "حدث خطأ أثناء اعتماد السؤال"
    proxy.$alert("errorData", { message: msg, title: "فشل الاعتماد" })
  } finally {
    approvingWithChecklist.value = false
  }
}

const openDiffDialog = (question) => {
  if (!question) return
  diffV1Id.value = question.parent_version || question.id
  diffV2Id.value = question.id
  diffDialog.value = true
}

const executeDirectApprove = async (question) => {
  if (!question) return
  approvingDirectId.value = question.id
  try {
    const res = await bankService.approveReviewQuestion(question.id, {})
    proxy.$alert("success", { message: res?.message || "تم اعتماد المرحلة بنجاح", title: "عملية ناجحة" })
    await Promise.all([getData(), loadReviewStats()])
  } catch (error) {
    const msg = error?.response?.data?.message || error?.response?.data?.error || "حدث خطأ أثناء اعتماد السؤال"
    proxy.$alert("errorData", { message: msg, title: "فشل الاعتماد" })
  } finally {
    approvingDirectId.value = null
  }
}

const approveQuestion = async (question) => {
  if (question?.approval_summary?.require_checklist) {
    openChecklistDialog(question)
    return
  }
  await executeDirectApprove(question)
}

const openRejectDialog = (question) => {
  returnDialogMode.value = 'return_previous'
  questionToReject.value = question
  rejectReason.value = ''
  selectedRejectReason.value = undefined
  rejectDialog.value = true
}

const openRevokeDialog = (question) => {
  returnDialogMode.value = 'revoke_final'
  questionToReject.value = question
  rejectReason.value = ''
  selectedRejectReason.value = undefined
  rejectDialog.value = true
}

const rejectQuestion = async () => {
  if (!questionToReject.value) return
  const reason = (rejectReason.value || selectedRejectReason.value || '').trim()
  if (!reason) return
  returningLoading.value = true
  try {
    let res
    if (returnDialogMode.value === 'revoke_final') {
      res = await bankService.revokeFinalApproval(questionToReject.value.id, { reason })
    } else {
      res = await bankService.returnReviewQuestion(questionToReject.value.id, { reason })
    }
    proxy.$alert("success", { message: res?.message || "تم تنفيذ الإرجاع بنجاح", title: "تم الإرجاع" })
    rejectDialog.value = false
    await Promise.all([getData(), loadReviewStats()])
  } catch (error) {
    const msg = error?.response?.data?.message || error?.response?.data?.error || "حدث خطأ أثناء تنفيذ الإرجاع"
    proxy.$alert("errorData", { message: msg, title: "فشل الإجراء" })
  } finally {
    returningLoading.value = false
  }
}

// Helpers
const getDifficultyColor = (difficulty) => {
  const d = String(difficulty ?? '').toLowerCase().trim()
  if (d === '1' || d === 'easy' || d === 'سهل') return 'success'
  if (d === '2' || d === 'medium' || d === 'متوسط') return 'warning'
  if (d === '3' || d === 'hard' || d === 'صعب') return 'error'
  return 'primary'
}

const getDifficultyText = (difficulty) => {
  const d = String(difficulty ?? '').toLowerCase().trim()
  if (d === '1' || d === 'easy' || d === 'سهل') return 'سهل'
  if (d === '2' || d === 'medium' || d === 'متوسط') return 'متوسط'
  if (d === '3' || d === 'hard' || d === 'صعب') return 'صعب'
  return difficulty || '-'
}

const getDifficultyIcon = (difficulty) => {
  const d = String(difficulty ?? '').toLowerCase().trim()
  if (d === '1' || d === 'easy' || d === 'سهل') return 'mdi-signal-cellular-1'
  if (d === '2' || d === 'medium' || d === 'متوسط') return 'mdi-signal-cellular-2'
  if (d === '3' || d === 'hard' || d === 'صعب') return 'mdi-signal-cellular-3'
  return 'mdi-help-circle-outline'
}

const getStatusColor = (status) => {
  switch (status) {
    case 'معتمد': return 'success'
    case 'مرفوض': return 'error'
    case 'قيد المراجعة': return 'warning'
    case 'مسودة': return 'info'
    default: return 'primary'
  }
}

const getStatusIcon = (status) => {
  switch (status) {
    case 'معتمد': return 'mdi-check-decagram'
    case 'مرفوض': return 'mdi-close-octagon'
    case 'قيد المراجعة': return 'mdi-clock-alert-outline'
    case 'مسودة': return 'mdi-file-document-edit-outline'
    default: return 'mdi-help-circle-outline'
  }
}

const getStatusText = (status) => {
  switch (status) {
    case 'معتمد': return 'معتمد'
    case 'مرفوض': return 'مُعاد للتعديل'
    case 'قيد المراجعة': return 'قيد المراجعة'
    case 'مسودة': return 'مسودة'
    default: return status || '-'
  }
}

const getBloomText = (level) => {
  const texts = {
    'تذكر': 'تذكر',
    'فهم': 'فهم',
    'تطبيق': 'تطبيق',
    'تحليل': 'تحليل',
    'تقييم': 'تقويم',
    'إبداع': 'إبداع',
    'ابتكار': 'إبداع',
  }
  return texts[level] || level || '-'
}

const getBloomColor = (level) => {
  const colors = {
    'تذكر': '#6366f1',
    'فهم': '#0284c7',
    'تطبيق': '#059669',
    'تحليل': '#d97706',
    'تقييم': '#7c3aed',
    'إبداع': '#db2777',
    'ابتكار': '#db2777',
  }
  return colors[level] || '#6366f1'
}

const getTypeText = (type) => {
  const types = {
    'Single Choice': 'اختيار واحد',
    'Multiple Choice': 'عدة إجابات',
    'True/False': 'صواب / خطأ',
    'Essay': 'مقالي',
    'Fill in the Blanks': 'فراغات',
    'Matching': 'مطابقة',
    'Ordering': 'ترتيب',
  }
  return types[type] || type || '-'
}

const getOptionLetter = (idx) => {
  const letters = ['أ', 'ب', 'ج', 'د', 'هـ', 'و', 'ز', 'ح']
  return letters[idx] || String(idx + 1)
}

const getInstitutionLabel = (type) => {
  const labels = {
    school: 'تعليم مدرسي',
    university: 'تعليم جامعي',
    institute: 'معاهد وتدريب مهني',
  }
  return labels[type] || 'تعليم مدرسي'
}

const getAcademicHierarchy = (q) => {
  if (!q) return []
  const parts = []
  if (q.institution_type === 'university') {
    if (q.college_name) parts.push({ label: 'الكلية', value: q.college_name, icon: 'mdi-town-hall' })
    if (q.department_name) parts.push({ label: 'القسم', value: q.department_name, icon: 'mdi-door' })
    if (q.specialization_name) parts.push({ label: 'التخصص', value: q.specialization_name, icon: 'mdi-certificate' })
    if (q.semester_subject_name) parts.push({ label: 'المقرر', value: q.semester_subject_name, icon: 'mdi-book-education' })
    else if (q.subject_name) parts.push({ label: 'المادة', value: q.subject_name, icon: 'mdi-book-education' })
  } else if (q.institution_type === 'institute') {
    if (q.institute_field_name) parts.push({ label: 'المجال', value: q.institute_field_name, icon: 'mdi-tools' })
    if (q.institute_specialization_name) parts.push({ label: 'التخصص', value: q.institute_specialization_name, icon: 'mdi-certificate' })
    if (q.subject_name) parts.push({ label: 'المادة', value: q.subject_name, icon: 'mdi-book-education' })
  } else {
    if (q.stage_name) parts.push({ label: 'المرحلة', value: q.stage_name, icon: 'mdi-stairs' })
    if (q.class_track_name) parts.push({ label: 'الصف والمسار', value: q.class_track_name, icon: 'mdi-google-classroom' })
    const sub = q.subject_name || getSubjectName(q)
    if (sub && sub !== 'عام') parts.push({ label: 'المادة', value: sub, icon: 'mdi-book-education' })
  }
  if (q.unit_name) parts.push({ label: 'الوحدة', value: q.unit_name, icon: 'mdi-folder-outline' })
  if (q.lesson_name) parts.push({ label: 'الدرس', value: q.lesson_name, icon: 'mdi-bookmark-outline' })
  return parts
}

const formatAuditDate = (dateStr) => {
  if (!dateStr) return '—'
  try {
    const d = new Date(dateStr)
    if (isNaN(d.getTime())) return dateStr
    const year = d.getFullYear()
    const month = String(d.getMonth() + 1).padStart(2, '0')
    const day = String(d.getDate()).padStart(2, '0')
    const hours = String(d.getHours()).padStart(2, '0')
    const mins = String(d.getMinutes()).padStart(2, '0')
    return `${year}-${month}-${day} ${hours}:${mins}`
  } catch (e) {
    return dateStr
  }
}

</script>

<style scoped>
.qb-review-page-v4 {
  color: rgb(var(--v-theme-on-surface));
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.rq-count-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 20px;
  padding: 0 7px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  background: rgba(148, 163, 184, 0.16);
  color: rgba(var(--v-theme-on-surface), 0.8);
}

.rq-count-pill.is-warn {
  background: rgba(217, 119, 6, 0.15);
  color: #b45309;
}

.rq-stages-strip {
  background: rgba(148, 163, 184, 0.05);
}

.rq-assigned-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 9px;
  border-radius: 6px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: rgb(var(--v-theme-surface));
  font-weight: 700;
}

.rq-returned-tag {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 5px;
  font-size: 0.68rem;
  font-weight: 800;
  background: rgba(217, 119, 6, 0.14);
  color: #b45309;
}

/* ===== Refined Modern Institutional Question Dossier Styling ===== */
.q-header-emblem {
  width: 44px;
  height: 44px;
  border-radius: 13px;
  background: rgba(var(--v-theme-primary), 0.1);
  border: 1px solid rgba(var(--v-theme-primary), 0.22);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.q-dossier-heading {
  color: rgb(var(--v-theme-on-surface));
  letter-spacing: -0.01em;
}

.q-title-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 0.78rem;
  color: rgba(var(--v-theme-on-surface), 0.66);
}

.q-ref-code {
  padding: 2px 9px;
  border-radius: 999px;
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
  font-size: 0.75rem;
  font-weight: 800;
}

.q-meta-sep {
  color: rgba(var(--v-theme-on-surface), 0.3);
}

.q-status-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 800;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: rgba(148, 163, 184, 0.09);
  color: rgb(var(--v-theme-on-surface));
}

.q-status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.q-status-tag.is-success {
  border-color: rgba(16, 185, 129, 0.32);
  background: rgba(16, 185, 129, 0.1);
  color: #059669;
}

.q-status-tag.is-warning {
  border-color: rgba(245, 158, 11, 0.34);
  background: rgba(245, 158, 11, 0.1);
  color: #b45309;
}

.q-status-tag.is-error {
  border-color: rgba(239, 68, 68, 0.3);
  background: rgba(239, 68, 68, 0.09);
  color: #dc2626;
}

.q-status-tag.is-info,
.q-status-tag.is-primary {
  border-color: rgba(var(--v-theme-primary), 0.3);
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
}

.q-dossier-body {
  padding: 8px 10px;
  color: rgb(var(--v-theme-on-surface));
}

.q-dossier-section {
  border: 1px solid rgba(var(--v-border-color), 0.11);
  border-radius: 16px;
  background: rgb(var(--v-theme-surface));
  box-shadow: 0 2px 12px -4px rgba(15, 23, 42, 0.04);
  overflow: hidden;
}

.q-meta-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
  padding: 14px;
}

@media (max-width: 900px) {
  .q-meta-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 560px) {
  .q-meta-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.q-meta-cell {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), 0.09);
  background: rgba(var(--v-theme-on-surface), 0.018);
  min-width: 0;
}

.q-meta-icon {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: rgba(var(--v-theme-primary), 0.09);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.q-meta-info {
  min-width: 0;
  flex: 1;
}

.q-meta-label {
  font-size: 0.7rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.56);
  margin-bottom: 2px;
}

.q-meta-val {
  font-size: 0.82rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.q-diff-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
  background: #64748b;
}

.q-diff-dot.is-success {
  background: #10b981;
}

.q-diff-dot.is-warning {
  background: #d97706;
}

.q-diff-dot.is-error {
  background: #dc2626;
}

.q-pathway-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 11px 16px;
  background: rgba(var(--v-theme-on-surface), 0.025);
  border-top: 1px solid rgba(var(--v-border-color), 0.08);
  font-size: 0.79rem;
}

.q-pathway-title {
  font-weight: 800;
  color: rgb(var(--v-theme-primary));
}

.q-pathway-items {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.q-pathway-item {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.q-pathway-sep {
  color: rgba(var(--v-theme-on-surface), 0.4);
}

.q-pathway-key {
  color: rgba(var(--v-theme-on-surface), 0.58);
  margin-inline-end: 4px;
}

.q-pathway-val {
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
}

.q-notice-box {
  padding: 13px 16px;
  border-radius: 14px;
  border: 1px solid rgba(239, 68, 68, 0.22);
  background: rgba(239, 68, 68, 0.055);
}

.q-notice-title {
  font-size: 0.8rem;
  font-weight: 800;
  color: rgb(var(--v-theme-error));
}

.q-notice-text {
  font-size: 0.86rem;
  line-height: 1.65;
  color: rgb(var(--v-theme-on-surface));
}

.q-exam-sheet {
  border: 1px solid rgba(var(--v-border-color), 0.12);
  border-radius: 18px;
  background: rgb(var(--v-theme-surface));
  box-shadow: 0 4px 20px -6px rgba(15, 23, 42, 0.05);
  overflow: hidden;
}

.q-answers-block {
  border-top: 1px solid rgba(var(--v-border-color), 0.08);
}

.q-exam-sheet-body {
  padding: 24px 26px;
}

.q-idea-strip {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 15px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-theme-primary), 0.16);
  background: rgba(var(--v-theme-primary), 0.04);
  font-size: 0.85rem;
  line-height: 1.65;
  color: rgb(var(--v-theme-on-surface));
}

.q-idea-label {
  font-weight: 800;
  color: rgb(var(--v-theme-primary));
  margin-inline-end: 6px;
}

.q-image-box {
  padding: 16px;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  border-radius: 14px;
  text-align: center;
  background: rgba(var(--v-theme-on-surface), 0.02);
}

.q-image-caption {
  margin-top: 8px;
  font-size: 0.74rem;
  color: rgba(var(--v-theme-on-surface), 0.56);
}

.question-body-rendered {
  color: rgb(var(--v-theme-on-surface));
  font-size: 1.12rem;
  font-weight: 600;
  line-height: 2.05;
}

.question-body-rendered :deep(p) {
  margin-bottom: 0.55rem;
}

.question-body-rendered :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 0.85rem 0;
}

.question-body-rendered :deep(th),
.question-body-rendered :deep(td) {
  border: 1px solid rgba(var(--v-border-color), 0.18);
  padding: 8px 12px;
}

.q-options-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  padding: 18px 22px;
}

@media (max-width: 640px) {
  .q-options-list {
    grid-template-columns: 1fr;
  }
}

.q-option-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 15px;
  height: 100%;
  min-width: 0;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  background: rgba(var(--v-theme-on-surface), 0.015);
  transition: border-color 0.18s ease, background-color 0.18s ease, transform 0.18s ease;
}

.q-option-row:hover {
  border-color: rgba(var(--v-theme-primary), 0.28);
  background: rgba(var(--v-theme-primary), 0.025);
}

.q-option-row.is-correct {
  border-color: rgba(16, 185, 129, 0.42);
  background: rgba(16, 185, 129, 0.075);
}

.q-option-main {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-grow: 1;
  min-width: 0;
}

.q-option-letter {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  border: 1px solid rgba(var(--v-theme-primary), 0.26);
  background: rgba(var(--v-theme-primary), 0.08);
  color: rgb(var(--v-theme-primary));
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.82rem;
  font-weight: 800;
  flex-shrink: 0;
}

.q-option-letter.is-correct {
  background: #10b981;
  border-color: #10b981;
  color: #ffffff;
}

.q-option-content {
  display: flex;
  flex-direction: column;
  flex-grow: 1;
  min-width: 0;
}

.q-option-text {
  font-size: 0.95rem;
  font-weight: 600;
  line-height: 1.65;
  word-break: break-word;
  color: rgb(var(--v-theme-on-surface));
}

.q-option-img {
  border: 1px solid rgba(var(--v-border-color), 0.15);
  border-radius: 8px;
}

.q-option-latex {
  font-size: 0.78rem;
  margin-top: 4px;
}

.q-correct-mark {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 11px;
  border-radius: 999px;
  background: rgba(16, 185, 129, 0.13);
  border: 1px solid rgba(16, 185, 129, 0.26);
  color: #059669;
  font-size: 0.74rem;
  font-weight: 800;
  flex-shrink: 0;
  white-space: nowrap;
}

.q-tf-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  padding: 18px 22px;
}

@media (max-width: 600px) {
  .q-tf-grid {
    grid-template-columns: 1fr;
  }
}

.q-tf-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 13px 16px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  background: rgba(var(--v-theme-on-surface), 0.015);
}

.q-tf-cell.is-correct {
  border-color: rgba(16, 185, 129, 0.42);
  background: rgba(16, 185, 129, 0.075);
}

.q-model-answer {
  margin: 18px 22px;
  padding: 15px 18px;
  border-radius: 14px;
  border: 1px solid rgba(16, 185, 129, 0.28);
  background: rgba(16, 185, 129, 0.055);
}

.q-model-answer-title {
  font-size: 0.82rem;
  font-weight: 800;
  color: #059669;
  margin-bottom: 6px;
}

.audit-table-cell {
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid transparent;
}

.audit-table-cell:hover {
  background-color: rgba(var(--v-theme-primary), 0.06);
  border-color: rgba(var(--v-theme-primary), 0.25);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.04);
}

.audit-hover-icon {
  opacity: 0;
  transform: translateX(-4px);
  transition: all 0.2s ease;
}

.audit-table-cell:hover .audit-hover-icon {
  opacity: 0.9;
  transform: translateX(0);
}

</style>
