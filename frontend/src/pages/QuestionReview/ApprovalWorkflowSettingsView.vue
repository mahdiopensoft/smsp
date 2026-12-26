<template>
  <div class="approval-wf-page">
    <!-- Workflows Table -->
    <div class="main-card rounded-2xl overflow-hidden mb-8">
      <custom-data-table
        :headers="headers"
        :items="tableItems"
        :getData="loadWorkflows"
        :customLoading="loading"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :showSelect="false"
        class="bg-transparent"
        :actionList="(item) => [
          { title_ar: 'تعديل المسار والمحكّمين', title_en: 'Edit Workflow', click: () => openEditDialog(item) },
          { title_ar: 'حذف المسار', title_en: 'Delete Workflow', click: () => confirmDelete(item) },
        ]"
      >
        <template v-slot:header-actions>
          <custom-btn
            type="add"
            label="إنشاء مسار اعتماد جديد"
            icon="mdi-plus-circle-outline"
            color="primary"
            class="font-weight-bold"
            :click="openCreateDialog"
          />
        </template>

        <template v-slot:item-slot="{ item, key }">
          <template v-if="key === 'name'">
            <div class="py-1">
              <div class="d-flex align-center gap-2 flex-wrap">
                <span class="font-weight-bold text-subtitle-2">{{ item.name }}</span>
                <span v-if="item.is_default" class="wf-pill is-default">افتراضي</span>
              </div>
              <div v-if="item.description" class="text-caption text-medium-emphasis text-truncate" style="max-width: 320px;">
                {{ item.description }}
              </div>
            </div>
          </template>

          <template v-else-if="key === 'scope'">
            <div>
              <div class="text-body-2 font-weight-medium">{{ item.institution_type_display || getScopeLabel(item.institution_type) }}</div>
              <div class="text-caption text-medium-emphasis">
                {{ item.subject_name ? `مادة: ${item.subject_name}` : 'شامل لجميع المواد' }}
              </div>
            </div>
          </template>

          <template v-else-if="key === 'stages'">
            <div class="d-flex align-center flex-wrap gap-1 py-1">
              <template v-for="(st, idx) in (item.stages || [])" :key="st.id || idx">
                <v-icon v-if="idx > 0" size="14" class="text-disabled">mdi-arrow-left</v-icon>
                <span class="wf-stage-tag">
                  <span class="wf-stage-num">{{ idx + 1 }}</span>
                  <span>{{ st.name }}</span>
                  <span class="wf-stage-user">({{ st.assigned_user_name || '—' }})</span>
                </span>
              </template>
              <span v-if="!item.stages || !item.stages.length" class="text-caption text-medium-emphasis">لا توجد مراحل</span>
            </div>
          </template>

          <template v-else-if="key === 'pending_questions_count'">
            <span class="font-mono font-weight-bold text-body-2">
              {{ item.pending_questions_count || 0 }}
            </span>
          </template>

          <template v-else-if="key === 'is_active'">
            <span class="wf-pill" :class="item.is_active ? 'is-active' : 'is-muted'">
              {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
            </span>
          </template>
        </template>
      </custom-data-table>
    </div>

    <!-- Create / Edit Workflow & Reviewer Chain Dialog -->
    <CustomDialog
      v-model="formDialog"
      width="960"
      height="90vh"
      :title="editingId ? 'تعديل مسار الاعتماد وسلسلة المحكّمين' : 'إنشاء مسار اعتماد ومحكّمين جديد'"
      subTitle="حدّد نطاق المسار وأضف مراحل المحكّمين بالترتيب التسلسلي مع إسناد مستخدم لكل مرحلة"
      :showClose="true"
    >
      <div class="pa-2">
        <!-- Section 1: Basic Info & Scope -->
        <div class="wf-doc-card mb-4">
          <div class="wf-doc-head">
            <span class="wf-doc-title">
              <v-icon size="16" class="me-1">mdi-tune-variant</v-icon>
              بيانات ونطاق مسار الاعتماد
            </span>
          </div>
          <div class="pa-4">
            <v-row dense>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model="form.name"
                  label="اسم مسار الاعتماد *" :maxlength="200" :counter="200" :rules="[$required, $max_length(200)]"
                  placeholder="مثال: مسار اعتماد أسئلة الكيمياء (3 محكّمين)"
                  variant="outlined"
                  density="compact"
                  hide-details="auto"
                  class="mb-3"
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-select
                  v-model="form.institution_type"
                  :items="scopeOptions"
                  item-title="title"
                  item-value="value"
                  label="نطاق القطاع التعليمي"
                  variant="outlined"
                  density="compact"
                  hide-details="auto"
                  class="mb-3"
                  @update:model-value="onScopeChanged"
                />
              </v-col>

              <!-- Optional Subject Binding when a specific sector is chosen -->
              <v-col v-if="form.institution_type === 'school'" cols="12" md="6">
                <auto-list
                  :key="`wf-school-subj-${editingId || 'new'}`"
                  v-model="form.school_subject"
                  name="SchoolSubject"
                  label="تخصيص لمادة مدرسية محددة (اختياري)"
                  cols="12"
                  class="pa-0 mb-1"
                  :add="false"
                />
              </v-col>
              <v-col v-else-if="form.institution_type === 'university'" cols="12" md="6">
                <auto-list
                  :key="`wf-univ-subj-${editingId || 'new'}`"
                  v-model="form.university_subject"
                  name="UniversitySubject"
                  label="تخصيص لمقرر جامعي محدد (اختياري)"
                  cols="12"
                  class="pa-0 mb-1"
                  :add="false"
                />
              </v-col>
              <v-col v-else-if="form.institution_type === 'institute'" cols="12" md="6">
                <auto-list
                  :key="`wf-inst-subj-${editingId || 'new'}`"
                  v-model="form.institute_subject"
                  name="InstituteSubject"
                  label="تخصيص لمادة تدريبية محددة (اختياري)"
                  cols="12"
                  class="pa-0 mb-1"
                  :add="false"
                />
              </v-col>

              <v-col cols="12" :md="form.institution_type === 'all' ? 12 : 6">
                <v-text-field
                  v-model="form.description"
                  label="وصف مختصر (اختياري)"
                  variant="outlined"
                  density="compact"
                  hide-details="auto"
                  class="mb-2"
                />
              </v-col>
            </v-row>

            <div class="d-flex align-center flex-wrap gap-4 pt-1">
              <v-switch
                v-model="form.is_default"
                label="مسار افتراضي لهذا النطاق"
                color="primary"
                density="compact"
                inset
                hide-details
              />
              <v-switch
                v-model="form.is_active"
                label="مسار نشط"
                color="primary"
                density="compact"
                inset
                hide-details
              />
              <v-switch
                v-model="form.allow_self_review"
                label="السماح للمُعدّ بتحكيم سؤاله"
                color="primary"
                density="compact"
                inset
                hide-details
              />
            </div>
          </div>
        </div>

        <!-- Section 2: Dynamic Sequential Reviewer Stages Builder -->
        <div class="wf-doc-card mb-4">
          <div class="wf-doc-head flex-wrap gap-2">
            <span class="wf-doc-title">
              <v-icon size="16" class="me-1">mdi-account-check-outline</v-icon>
              سلسلة المحكّمين والمراحل التسلسلية ({{ form.stages.length }} محكّمين)
            </span>
            <div class="d-flex align-center gap-2 flex-wrap">
              <custom-btn
                type="show"
                label="إنشاء حساب محكّم جديد"
                icon="mdi-account-plus-outline"
                color="secondary"
                variant="outlined"
                class="font-weight-bold"
                :click="() => { openCreateUserDialog(null) }"
              />
              <custom-btn
                type="show"
                label="إضافة مرحلة محكّم"
                icon="mdi-plus"
                color="primary"
                variant="flat"
                class="font-weight-bold"
                :click="addStage"
              />
            </div>
          </div>

          <div class="pa-4">
            <div v-if="!form.stages.length" class="text-center pa-6 text-medium-emphasis">
              لا توجد مراحل مضافة بعد. اضغط على «إضافة مرحلة محكّم» لإضافة المحكّم الأول.
            </div>

            <div v-else class="d-flex flex-column gap-3">
              <div
                v-for="(st, idx) in form.stages"
                :key="st._uid || st.id || idx"
                class="wf-stage-card"
              >
                <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
                  <div class="d-flex align-center gap-2">
                    <span class="wf-order-badge">{{ idx + 1 }}</span>
                    <span class="text-body-2 font-weight-bold">
                      المرحلة رقم ({{ idx + 1 }})
                      <span v-if="idx === form.stages.length - 1" class="wf-final-tag ms-1">الاعتماد النهائي</span>
                    </span>
                    <span v-if="st.pending_questions_count > 0" class="wf-pending-tag">
                      {{ st.pending_questions_count }} سؤال قيد المراجعة حالياً
                    </span>
                  </div>

                  <div class="d-flex align-center gap-1">
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      label="تحريك لأعلى"
                      icon="mdi-arrow-up"
                      variant="text"
                      :disabled="idx === 0"
                      title="تحريك لأعلى"
                      :click="() => { moveStage(idx, -1) }"
                    />
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      label="تحريك لأسفل"
                      icon="mdi-arrow-down"
                      variant="text"
                      :disabled="idx === form.stages.length - 1"
                      title="تحريك لأسفل"
                      :click="() => { moveStage(idx, 1) }"
                    />
                    <custom-btn
                      type="show"
                      :isIcon="true"
                      :label="(st.pending_questions_count || 0) > 0 ? 'لا يمكن حذف مرحلة عليها أسئلة معلّقة' : 'حذف المرحلة'"
                      icon="mdi-delete-outline"
                      color="error"
                      variant="text"
                      :disabled="form.stages.length <= 1 || (st.pending_questions_count || 0) > 0"
                      :title="(st.pending_questions_count || 0) > 0 ? 'لا يمكن حذف مرحلة عليها أسئلة معلّقة' : 'حذف المرحلة'"
                      :click="() => { removeStage(idx) }"
                    />
                  </div>
                </div>

                <v-row dense align="center">
                  <v-col cols="12" md="4">
                    <v-text-field
                      v-model="st.name"
                      label="مسمى المرحلة / المحكّم *" :maxlength="150" :counter="150" :rules="[$required, $max_length(150)]"
                      placeholder="مثال: المحكّم العلمي"
                      variant="outlined"
                      density="compact"
                      hide-details="auto"
                    />
                  </v-col>
                  <v-col cols="12" md="5">
                    <div class="d-flex align-center gap-1">
                      <v-autocomplete
                        v-model="st.assigned_user"
                        :items="eligibleReviewers"
                        item-title="display_label"
                        item-value="id"
                        label="المستخدم المحكّم المُسند *"
                        placeholder="ابحث بالاسم أو اسم المستخدم..."
                        variant="outlined"
                        density="compact"
                        hide-details="auto"
                        class="flex-grow-1"
                        :rules="[$required]"
                        :loading="loadingReviewers"
                      />
                      <custom-btn
                        type="show"
                        :isIcon="true"
                        label="إنشاء مستخدم محكّم جديد وإسناده لهذه المرحلة"
                        icon="mdi-account-plus-outline"
                        color="primary"
                        variant="tonal"
                        title="إنشاء مستخدم محكّم جديد وإسناده لهذه المرحلة"
                        :click="() => { openCreateUserDialog(idx) }"
                      />
                    </div>
                  </v-col>
                  <v-col cols="12" md="3">
                    <v-autocomplete
                      v-model="st.backup_user"
                      :items="eligibleReviewers.filter(u => u.id !== st.assigned_user)"
                      item-title="display_label"
                      item-value="id"
                      label="محكّم بديل (اختياري)"
                      variant="outlined"
                      density="compact"
                      clearable
                      hide-details="auto"
                    />
                  </v-col>
                </v-row>

                <div class="d-flex align-center flex-wrap gap-4 mt-2 pt-2 border-t">
                  <v-checkbox
                    v-model="st.require_checklist"
                    label="إلزام قائمة تدقيق المعايير قبل الاعتماد"
                    density="compact"
                    color="primary"
                    hide-details
                  />
                  <v-checkbox
                    v-model="st.can_edit_question"
                    label="السماح للمحكّم بتعديل نص السؤال"
                    density="compact"
                    color="primary"
                    hide-details
                  />
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Live Chain Preview -->
        <ApprovalTrackStepper
          v-if="previewStagesChain.length"
          :summary="{ workflow_name: form.name || 'معاينة المسار', stage_badge_text: `${form.stages.length} مراحل تحكيم` }"
          :stages-override="previewStagesChain"
          :show-history="false"
        />
      </div>

      <template #actions>
        <custom-btn
          label="إلغاء"
          variant="outlined"
          color="secondary"
          class="font-weight-bold px-5"
          :click="() => formDialog = false"
        />
        <custom-btn
          type="save"
          :label="editingId ? 'حفظ تعديلات المسار' : 'إنشاء المسار'"
          icon="mdi-check"
          color="primary"
          class="font-weight-bold px-6"
          :loading="saving"
          :click="saveWorkflow"
        />
      </template>
    </CustomDialog>

    <!-- Compact Quick Create Reviewer / Author User Account Dialog -->
    <v-dialog v-model="createUserDialog" max-width="540">
      <v-card rounded="xl" class="pa-5">
        <div class="d-flex align-center justify-space-between pb-3 mb-4 border-b">
          <div class="d-flex align-center gap-3">
            <v-avatar size="40" color="primary" variant="tonal" rounded="lg">
              <v-icon size="22" color="primary">mdi-account-plus-outline</v-icon>
            </v-avatar>
            <div>
              <div class="text-subtitle-1 font-weight-bold">إنشاء حساب محكّم / مُعدّ جديد</div>
              <div class="text-caption text-medium-emphasis">
                يتم إنشاء المستخدم ومنحه صلاحيات الشاشات المناسبة تلقائياً
              </div>
            </div>
          </div>
          <v-btn icon="mdi-close" variant="text" size="small" @click="createUserDialog = false" />
        </div>

        <v-row dense>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="newUserForm.first_name"
              label="الاسم الأول *" :maxlength="150" :counter="150" :rules="[$required, $max_length(150)]"
              variant="outlined"
              density="compact"
              hide-details="auto"
              class="mb-3"
            />
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="newUserForm.last_name"
              label="اللقب / الاسم الأخير" :maxlength="150" :counter="150" :rules="[$max_length(150)]"
              variant="outlined"
              density="compact"
              hide-details="auto"
              class="mb-3"
            />
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="newUserForm.username"
              label="اسم المستخدم للدخول *" :maxlength="150" :counter="150" :rules="[$required, $max_length(150)]"
              placeholder="reviewer_chem1"
              variant="outlined"
              density="compact"
              hide-details="auto"
              class="mb-3"
            />
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="newUserForm.password"
              label="كلمة المرور * (4 أحرف على الأقل)"
              type="password"
              :rules="[$required, $min_length(4)]"
              variant="outlined"
              density="compact"
              hide-details="auto"
              class="mb-3"
            />
          </v-col>
          <v-col cols="12">
            <v-select
              v-model="newUserForm.role_scope"
              :items="userRoleScopeOptions"
              item-title="title"
              item-value="value"
              label="نطاق صلاحية الحساب"
              variant="outlined"
              density="compact"
              hide-details="auto"
            />
          </v-col>
        </v-row>

        <div class="d-flex align-center justify-end gap-2 mt-5 pt-3 border-t">
          <custom-btn
            type="cancel"
            label="إلغاء"
            variant="text"
            :click="() => createUserDialog = false"
          />
          <custom-btn
            type="add"
            label="إنشاء الحساب وإسناده"
            icon="mdi-account-check-outline"
            color="primary"
            class="font-weight-bold px-5"
            :loading="creatingUser"
            :click="submitCreateUser"
          />
        </div>
      </v-card>
    </v-dialog>

    <!-- Compact Delete Confirmation Dialog -->
    <v-dialog v-model="deleteDialog" max-width="460">
      <v-card rounded="xl" class="pa-5">
        <div class="d-flex align-center gap-3 mb-3">
          <v-avatar size="40" color="error" variant="tonal" rounded="lg">
            <v-icon size="22" color="error">mdi-delete-alert-outline</v-icon>
          </v-avatar>
          <div>
            <div class="text-subtitle-1 font-weight-bold">تأكيد حذف مسار الاعتماد</div>
            <div class="text-caption text-medium-emphasis">لن يُسمح بالحذف إذا كانت هناك أسئلة قيد المراجعة على المسار</div>
          </div>
        </div>
        <p class="text-body-2 text-medium-emphasis mb-4">
          هل أنت متأكد من حذف مسار الاعتماد <strong>«{{ deletingItem?.name }}»</strong>؟
        </p>
        <div class="d-flex align-center justify-end gap-2 pt-3 border-t">
          <custom-btn type="cancel" label="إلغاء" variant="text" :click="() => deleteDialog = false" />
          <custom-btn
            type="del"
            label="تأكيد الحذف"
            color="error"
            class="font-weight-bold px-5"
            :loading="deleting"
            :click="executeDelete"
          />
        </div>
      </v-card>
    </v-dialog>
  </div>
</template>

<script>
import { bankService } from '@/services/bankService'
import ApprovalTrackStepper from './components/ApprovalTrackStepper.vue'

let stageUidSeq = 1

export default {
  name: 'ApprovalWorkflowSettingsView',
  components: {
    ApprovalTrackStepper,
  },
  data() {
    return {
      loading: false,
      saving: false,
      deleting: false,
      loadingReviewers: false,
      creatingUser: false,
      tableItems: { results: [], pagination: {} },
      eligibleReviewers: [],
      headers: [
        { title: 'اسم مسار الاعتماد', key: 'name', sortable: true },
        { title: 'النطاق والمادة', key: 'scope', sortable: false },
        { title: 'سلسلة المحكّمين بالترتيب', key: 'stages', sortable: false },
        { title: 'أسئلة قيد التحكيم', key: 'pending_questions_count', align: 'center', sortable: false },
        { title: 'الحالة', key: 'is_active', align: 'center', sortable: false },
      ],
      scopeOptions: [
        { title: 'عام لجميع القطاعات التعليمية', value: 'all' },
        { title: 'تعليم مدرسي', value: 'school' },
        { title: 'تعليم جامعي', value: 'university' },
        { title: 'معاهد وتدريب مهني', value: 'institute' },
      ],
      userRoleScopeOptions: [
        { title: 'محكّم فقط (وصول لشاشة طابور المراجعة)', value: 'reviewer' },
        { title: 'مُعدّ ومحكّم معاً (بنك الأسئلة + طابور المراجعة)', value: 'both' },
        { title: 'مُعدّ أسئلة فقط (إضافة سؤال + بنك الأسئلة)', value: 'author' },
      ],
      formDialog: false,
      editingId: null,
      form: {
        name: '',
        description: '',
        institution_type: 'all',
        school_subject: null,
        university_subject: null,
        institute_subject: null,
        is_default: false,
        is_active: true,
        allow_self_review: false,
        stages: [],
      },
      createUserDialog: false,
      targetStageIndexForNewUser: null,
      newUserForm: {
        first_name: '',
        last_name: '',
        username: '',
        password: '',
        role_scope: 'reviewer',
      },
      deleteDialog: false,
      deletingItem: null,
    }
  },
  computed: {
    previewStagesChain() {
      return (this.form.stages || []).map((st, idx) => {
        const matched = this.eligibleReviewers.find(u => Number(u.id) === Number(st.assigned_user))
        return {
          id: st.id || idx + 1,
          position: idx + 1,
          name: st.name || `المحكّم ${idx + 1}`,
          assigned_user_name: matched ? matched.full_name : 'لم يُحدد بعد',
          state: idx === 0 ? 'current' : 'upcoming',
        }
      })
    },
  },
  async mounted() {
    // custom-data-table automatically triggers initial loadWorkflows() on mount
    await this.fetchEligibleReviewers()
  },
  methods: {
    getScopeLabel(val) {
      const found = this.scopeOptions.find(o => o.value === val)
      return found ? found.title : val
    },

    defaultStageTitle(order) {
      const ordinals = ['الأول', 'الثاني', 'الثالث', 'الرابع', 'الخامس', 'السادس']
      const word = ordinals[order - 1] || `رقم ${order}`
      return `المحكّم ${word}`
    },

    async loadWorkflows(tableParams = null) {
      this.loading = true
      try {
        const params = tableParams?.params ? { ...tableParams.params } : {}
        const res = await bankService.getApprovalWorkflows(params)
        if (Array.isArray(res)) {
          this.tableItems = {
            results: res,
            pagination: { count: res.length, num_pages: 1, current_page: 1, page_size: res.length || 10 },
          }
        } else {
          const list = res?.results || res?.data || []
          this.tableItems = {
            results: list,
            pagination: res?.pagination || {
              count: res?.count ?? list.length,
              num_pages: res?.num_pages ?? 1,
              current_page: res?.current_page ?? 1,
              page_size: res?.page_size ?? 10,
            },
          }
        }
      } catch (err) {
        console.error('Failed to load workflows:', err)
      } finally {
        this.loading = false
      }
    },

    async fetchEligibleReviewers() {
      this.loadingReviewers = true
      try {
        this.eligibleReviewers = await bankService.getEligibleReviewers()
      } catch (err) {
        console.error('Failed to load eligible reviewers:', err)
      } finally {
        this.loadingReviewers = false
      }
    },

    onScopeChanged() {
      this.form.school_subject = null
      this.form.university_subject = null
      this.form.institute_subject = null
    },

    openCreateDialog() {
      this.editingId = null
      const u1 = this.eligibleReviewers[0]?.id || null
      const u2 = this.eligibleReviewers[1]?.id || u1
      this.form = {
        name: '',
        description: '',
        institution_type: 'all',
        school_subject: null,
        university_subject: null,
        institute_subject: null,
        is_default: !this.tableItems.results.length,
        is_active: true,
        allow_self_review: false,
        stages: [
          {
            _uid: stageUidSeq++,
            name: 'المحكّم الأول (المراجعة العلمية)',
            assigned_user: u1,
            backup_user: null,
            require_checklist: false,
            can_edit_question: false,
            is_active: true,
            pending_questions_count: 0,
          },
          {
            _uid: stageUidSeq++,
            name: 'المحكّم الثاني (الاعتماد النهائي)',
            assigned_user: u2,
            backup_user: null,
            require_checklist: false,
            can_edit_question: false,
            is_active: true,
            pending_questions_count: 0,
          },
        ],
      }
      this.formDialog = true
    },

    openEditDialog(item) {
      this.editingId = item.id
      this.form = {
        name: item.name || '',
        description: item.description || '',
        institution_type: item.institution_type || 'all',
        school_subject: item.school_subject || null,
        university_subject: item.university_subject || null,
        institute_subject: item.institute_subject || null,
        is_default: Boolean(item.is_default),
        is_active: item.is_active !== false,
        allow_self_review: Boolean(item.allow_self_review),
        stages: (item.stages || []).map((st) => ({
          _uid: stageUidSeq++,
          id: st.id,
          name: st.name,
          assigned_user: st.assigned_user,
          backup_user: st.backup_user || null,
          require_checklist: Boolean(st.require_checklist),
          can_edit_question: Boolean(st.can_edit_question),
          is_active: st.is_active !== false,
          pending_questions_count: st.pending_questions_count || 0,
        })),
      }
      this.formDialog = true
    },

    addStage() {
      const nextNum = this.form.stages.length + 1
      this.form.stages.push({
        _uid: stageUidSeq++,
        name: this.defaultStageTitle(nextNum),
        assigned_user: null,
        backup_user: null,
        require_checklist: false,
        can_edit_question: false,
        is_active: true,
        pending_questions_count: 0,
      })
    },

    removeStage(idx) {
      if (this.form.stages.length <= 1) return
      const st = this.form.stages[idx]
      if ((st.pending_questions_count || 0) > 0) return
      this.form.stages.splice(idx, 1)
    },

    moveStage(idx, delta) {
      const target = idx + delta
      if (target < 0 || target >= this.form.stages.length) return
      const copy = [...this.form.stages]
      const [moved] = copy.splice(idx, 1)
      copy.splice(target, 0, moved)
      this.form.stages = copy
    },

    extractId(val) {
      if (!val) return null
      return typeof val === 'object' ? (val.id ?? val.value ?? null) : val
    },

    async saveWorkflow() {
      if (!String(this.form.name || '').trim()) {
        this.$alert?.('warning', { message: 'يرجى إدخال اسم مسار الاعتماد.' })
        return
      }
      if (!this.form.stages.length) {
        this.$alert?.('warning', { message: 'يجب إضافة مرحلة محكّم واحدة على الأقل.' })
        return
      }
      for (let i = 0; i < this.form.stages.length; i++) {
        const st = this.form.stages[i]
        if (!String(st.name || '').trim() || !st.assigned_user) {
          this.$alert?.('warning', { message: `يرجى استكمال اسم المرحلة وتحديد المستخدم المحكّم في المرحلة رقم (${i + 1}).` })
          return
        }
      }

      const payload = {
        name: this.form.name.trim(),
        description: (this.form.description || '').trim(),
        institution_type: this.form.institution_type,
        school_subject: this.extractId(this.form.school_subject),
        university_subject: this.extractId(this.form.university_subject),
        institute_subject: this.extractId(this.form.institute_subject),
        is_default: this.form.is_default,
        is_active: this.form.is_active,
        allow_self_review: this.form.allow_self_review,
        stages: this.form.stages.map((st, idx) => ({
          ...(st.id ? { id: st.id } : {}),
          stage_order: idx + 1,
          name: st.name.trim(),
          assigned_user: this.extractId(st.assigned_user),
          backup_user: this.extractId(st.backup_user),
          require_checklist: Boolean(st.require_checklist),
          can_edit_question: Boolean(st.can_edit_question),
          is_active: st.is_active !== false,
        })),
      }

      this.saving = true
      try {
        if (this.editingId) {
          await bankService.updateApprovalWorkflow(this.editingId, payload)
          this.$alert?.('success', { message: 'تم حفظ تعديلات مسار الاعتماد والمحكّمين بنجاح.' })
        } else {
          await bankService.createApprovalWorkflow(payload)
          this.$alert?.('success', { message: 'تم إنشاء مسار الاعتماد والمحكّمين بنجاح.' })
        }
        this.formDialog = false
        await this.loadWorkflows()
      } catch (err) {
        const data = err?.response?.data
        const msg =
          data?.details?.stages ||
          data?.details?.detail ||
          data?.stages ||
          data?.detail ||
          data?.message ||
          (typeof data === 'string' ? data : 'تعذّر حفظ مسار الاعتماد. تحقق من البيانات المدخلة.')
        this.$alert?.('errorData', { message: Array.isArray(msg) ? msg.join(' ') : String(msg) })
      } finally {
        this.saving = false
      }
    },

    openCreateUserDialog(stageIdx = null) {
      this.targetStageIndexForNewUser = stageIdx
      this.newUserForm = {
        first_name: '',
        last_name: '',
        username: '',
        password: '',
        role_scope: 'reviewer',
      }
      this.createUserDialog = true
    },

    async submitCreateUser() {
      if (!this.newUserForm.first_name.trim() || !this.newUserForm.username.trim() || !this.newUserForm.password.trim()) {
        this.$alert?.('warning', { message: 'يرجى تعبئة الاسم واسم المستخدم وكلمة المرور.' })
        return
      }
      if (this.newUserForm.password.trim().length < 4) {
        this.$alert?.('warning', { message: 'كلمة المرور يجب أن تتكون من 4 أحرف على الأقل.' })
        return
      }
      this.creatingUser = true
      try {
        const res = await bankService.createReviewerUser({
          first_name: this.newUserForm.first_name.trim(),
          last_name: this.newUserForm.last_name.trim(),
          username: this.newUserForm.username.trim(),
          password: this.newUserForm.password,
          role_scope: this.newUserForm.role_scope,
        })
        if (res?.user) {
          this.eligibleReviewers.unshift(res.user)
          if (
            this.targetStageIndexForNewUser !== null
            && this.form.stages[this.targetStageIndexForNewUser]
          ) {
            this.form.stages[this.targetStageIndexForNewUser].assigned_user = res.user.id
          }
        }
        this.createUserDialog = false
        this.$alert?.('success', { message: res?.message || 'تم إنشاء حساب المستخدم بنجاح.' })
      } catch (err) {
        const msg = err?.response?.data?.message || err?.response?.data?.detail || 'فشل إنشاء حساب المستخدم.'
        this.$alert?.('errorData', { message: msg })
      } finally {
        this.creatingUser = false
      }
    },

    confirmDelete(item) {
      this.deletingItem = item
      this.deleteDialog = true
    },

    async executeDelete() {
      if (!this.deletingItem) return
      this.deleting = true
      try {
        await bankService.deleteApprovalWorkflow(this.deletingItem.id)
        this.deleteDialog = false
        this.deletingItem = null
        this.$alert?.('success', { message: 'تم حذف مسار الاعتماد بنجاح.' })
        await this.loadWorkflows()
      } catch (err) {
        const data = err?.response?.data
        const rawMsg =
          data?.details?.detail ||
          data?.details?.message ||
          data?.detail ||
          data?.message ||
          'لا يمكن حذف المسار.'
        const msg = Array.isArray(rawMsg) ? rawMsg.join(' ') : String(rawMsg)
        this.$alert?.('errorData', { message: msg })
      } finally {
        this.deleting = false
      }
    },
  },
}
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.wf-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
}

.wf-pill.is-default {
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
}

.wf-pill.is-active {
  background: rgba(22, 163, 74, 0.12);
  color: #15803d;
}

.wf-pill.is-muted {
  background: rgba(148, 163, 184, 0.16);
  color: rgba(var(--v-theme-on-surface), 0.65);
}

.wf-stage-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 7px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: rgba(148, 163, 184, 0.05);
  font-size: 0.75rem;
  font-weight: 700;
}

.wf-stage-num {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: rgba(var(--v-theme-primary), 0.14);
  color: rgb(var(--v-theme-primary));
  font-size: 0.68rem;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.wf-stage-user {
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.wf-doc-card {
  border: 1px solid rgba(148, 163, 184, 0.28);
  border-radius: 12px;
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
}

.wf-doc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 15px;
  background: rgba(148, 163, 184, 0.06);
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
}

.wf-doc-title {
  font-size: 0.82rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  display: inline-flex;
  align-items: center;
}

.wf-stage-card {
  padding: 13px 14px;
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.26);
  background: rgba(148, 163, 184, 0.03);
}

.wf-order-badge {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
  font-size: 0.78rem;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.wf-final-tag {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 5px;
  background: rgba(22, 163, 74, 0.12);
  color: #15803d;
}

.wf-pending-tag {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 5px;
  background: rgba(217, 119, 6, 0.12);
  color: #b45309;
}
</style>
