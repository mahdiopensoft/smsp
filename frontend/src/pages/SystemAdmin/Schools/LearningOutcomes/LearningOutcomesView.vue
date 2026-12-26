<template>
  <div>
    <!-- Add / Edit Objective Core Unified Dialog -->
    <custom-dialog
      v-model="dialogOpen"
      :title="editingId ? 'تعديل هدف وحدة / درس' : 'إضافة هدف جديد (للوحدة أو للدرس)'"
      width="720"
      height="auto"
    >
      <v-row dense class="align-center">
        <auto-list
          v-model="form.scope_type"
          name="LocalTextOption"
          :objects="scopeFormOptions"
          label="نطاق الهدف"
          cols="6"
          :add="false"
        />
        <auto-list
          v-model="form.target_group"
          name="LocalTextOption"
          :objects="targetGroupOptions"
          label="الفئة المستهدفة"
          cols="6"
          :add="false"
        />

        <auto-list
          v-model="form.stage"
          name="Stage"
          label="المرحلة الدراسية"
          cols="6"
          :add="false"
          @update:model-value="onFormStageChange"
        />
        <auto-list
          v-model="form.class_track"
          name="ClassTrackByStage"
          :param="form.stage"
          label="الصف والمسار"
          cols="6"
          :add="false"
          :disabled="!form.stage"
          @update:model-value="onFormClassTrackChange"
        />
        <auto-list
          v-model="form.school_subject"
          name="SubjectByClassTrack"
          :param="form.class_track"
          label="المادة الدراسية"
          cols="6"
          :add="false"
          :disabled="!form.class_track"
          @update:model-value="onFormSubjectChange"
        />
        <auto-list
          v-model="form.unit"
          name="SchoolUnit"
          :param="formUnitParam"
          label="الوحدة الدراسية *"
          cols="6"
          :add="false"
          :rules="[$required]"
          :disabled="!form.school_subject"
          @update:model-value="form.lesson = null"
        />
        <auto-list
          v-if="form.scope_type === 'lesson'"
          v-model="form.lesson"
          name="LessonByUnit"
          :param="form.unit ? { unit_id: form.unit, institution_type: 'school' } : null"
          label="الدرس المدرسي *"
          cols="12"
          :add="false"
          :rules="[$required]"
          :disabled="!form.unit"
        />

        <v-col cols="12" sm="6">
          <custom-text-field
            v-model="form.code"
            label="رمز الهدف (اختياري — يُولّد تلقائياً)" :max-length="50" :counter="50" :rules="[$max_length(50)]"
          />
        </v-col>
        <v-col cols="12" sm="6">
          <custom-text-field
            v-model.number="form.order"
            type="number"
            min="0"
            max="9999"
            :rules="[v => v === null || v === '' || (Number(v) >= 0 && Number(v) <= 9999) || 'الترتيب يجب أن يكون بين 0 و 9999']"
            label="الترتيب"
          />
        </v-col>
        <v-col cols="12">
          <custom-text-note
            v-model="form.description"
            label="نص الهدف التربوي (مثال: أن يميّز الطالب بين أركان الجملة الاسمية...)"
            :rows="3"
            :max-length="1000"
            :rules="[$required, $max_length(1000)]"
          />
        </v-col>
        <v-col cols="12">
          <v-switch
            v-model="form.is_suitable_for_deaf_mute"
            color="teal-darken-1"
            inset
            hide-details
            label="هذا الهدف معتمد ومناسب لفئة الصم والبكم (يُشمل في اختبارات الصم والبكم)"
          />
        </v-col>
      </v-row>

      <template #actions>
        <v-btn variant="text" color="secondary" class="font-weight-bold" @click="dialogOpen = false">
          إلغاء
        </v-btn>
        <custom-btn
          type="save"
          :label="editingId ? 'حفظ التعديلات' : 'حفظ الهدف'"
          color="primary"
          variant="flat"
          :loading="saving"
          :disabled="!form.unit || !form.description.trim() || (form.scope_type === 'lesson' && !form.lesson)"
          :click="saveObjective"
        />
      </template>
    </custom-dialog>

    <!-- Core Unified Filters Bar (Matches LessonsView / UnitsView 100%) -->
    <filter-fields label="خيارات التصفية والبحث — أهداف الوحدات والدروس (التعليم العام والصم والبكم)" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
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
          @update:model-value="onClassTrackChange"
        />
        <auto-list
          v-model="filterSubject"
          name="SubjectByClassTrack"
          :param="filterClassTrack"
          placeholder="المادة الدراسية"
          cols="3"
          :add="false"
          :disabled="!filterClassTrack"
          @update:model-value="onSubjectChange"
        />
        <auto-list
          v-model="filterUnit"
          name="SchoolUnit"
          :param="unitFilterParam"
          placeholder="الوحدة الدراسية"
          cols="3"
          :add="false"
          :disabled="!filterSubject"
        />
        <auto-list
          v-model="filterScope"
          name="LocalTextOption"
          :objects="scopeFilterOptions"
          label="نطاق الهدف"
          cols="3"
          :add="false"
        />
        <auto-list
          v-model="filterTargetGroup"
          name="LocalTextOption"
          :objects="targetGroupFilterOptions"
          label="الفئة (الصم والبكم)"
          cols="3"
          :add="false"
        />

        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold mb-6"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            label="الغاء فلترة"
            variant="tonal"
            color="error"
            class="font-weight-bold mb-6"
            :click="resetFilters"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- Core Unified Data Table -->
    <custom-data-table
      actionList
      ref="table"
      v-bind="{
        items,
        getData,
        headers,
        delItem: url,
        editItem,
        create: openCreateDialog,
      }"
      :hasFilter="false"
      :log="false"
      :restore="false"
      :customLoading="loading"
    >
      <template v-slot:item-slot="{ item, key }">
        <template v-if="key === 'scope_type'">
          <v-chip
            size="small"
            :color="item.scope_type === 'lesson' ? 'success' : 'primary'"
            variant="tonal"
            label
            class="font-weight-regular"
          >
            {{ item.scope_type === 'lesson' ? 'هدف درس' : 'هدف وحدة' }}
          </v-chip>
        </template>

        <template v-else-if="key === 'target_group'">
          <v-chip
            size="small"
            :color="item.is_suitable_for_deaf_mute ? 'info' : 'grey'"
            variant="tonal"
            label
            class="font-weight-regular"
          >
            <v-icon start size="14">
              {{ item.is_suitable_for_deaf_mute ? 'mdi-ear-hearing-off' : 'mdi-account-school' }}
            </v-icon>
            {{ item.target_group_display || (item.is_suitable_for_deaf_mute ? 'مناسب للصم والبكم' : 'التعليم العام') }}
          </v-chip>
        </template>

        <template v-else-if="key === 'lesson_name'">
          <span v-if="item.lesson_name">{{ item.lesson_name }}</span>
          <span v-else class="text-medium-emphasis">على مستوى الوحدة</span>
        </template>
      </template>
    </custom-data-table>
  </div>
</template>

<script>
import api from '@/services/api';

export default {
  name: 'LearningOutcomesView',
  data() {
    return {
      url: 'api/academic/school-learning-outcomes/',
      items: {},
      loading: false,
      saving: false,
      dialogOpen: false,
      editingId: null,

      // Filters
      filterStage: null,
      filterClassTrack: null,
      filterSubject: null,
      filterUnit: null,
      filterScope: null,
      filterTargetGroup: null,

      scopeFilterOptions: [
        { text: 'الكل (وحدات + دروس)', value: null },
        { text: 'أهداف الوحدات فقط', value: 'unit' },
        { text: 'أهداف الدروس فقط', value: 'lesson' },
      ],
      scopeFormOptions: [
        { text: 'هدف وحدة', value: 'unit' },
        { text: 'هدف درس', value: 'lesson' },
      ],
      targetGroupOptions: [
        { text: 'مشترك (عام + الصم والبكم)', value: 'both' },
        { text: 'مخصص لفئة الصم والبكم', value: 'deaf_mute' },
        { text: 'التعليم العام فقط', value: 'general' },
        { text: 'ذوي الاحتياجات الخاصة', value: 'special_needs' },
      ],
      targetGroupFilterOptions: [
        { text: 'كل الفئات', value: null },
        { text: 'مشترك (عام + الصم والبكم)', value: 'both' },
        { text: 'مخصص لفئة الصم والبكم', value: 'deaf_mute' },
        { text: 'التعليم العام فقط', value: 'general' },
        { text: 'ذوي الاحتياجات الخاصة', value: 'special_needs' },
      ],

      form: { stage: null, class_track: null, school_subject: null, unit: null, lesson: null, scope_type: 'lesson', target_group: 'both', code: '', order: null, description: '', is_suitable_for_deaf_mute: true },

      headers: [
        { title: 'الرمز', key: 'code', align: 'start' },
        { title: 'النطاق', key: 'scope_type', align: 'center' },
        { title: 'المادة', key: 'subject_name', align: 'start' },
        { title: 'الوحدة', key: 'unit_name', align: 'start' },
        { title: 'الدرس', key: 'lesson_name', align: 'start' },
        { title: 'نص الهدف التربوي', key: 'description', align: 'start' },
        { title: 'الفئة المستهدفة (الصم والبكم)', key: 'target_group', align: 'center' },
        { title: 'العمليات', key: 'actions', align: 'center', sortable: false },
      ],
    };
  },
  computed: {
    unitFilterParam() {
      const p = {};
      if (this.filterSubject) p.school_subject = this.filterSubject;
      if (this.filterClassTrack) p.class_track = this.filterClassTrack;
      return Object.keys(p).length ? p : null;
    },
    formUnitParam() {
      const p = {};
      if (this.form.school_subject) p.school_subject = this.form.school_subject;
      if (this.form.class_track) p.class_track = this.form.class_track;
      return Object.keys(p).length ? p : null;
    },
  },
  watch: {
    'form.target_group'(val) {
      if (val === 'deaf_mute' || val === 'both') this.form.is_suitable_for_deaf_mute = true;
      else if (val === 'general') this.form.is_suitable_for_deaf_mute = false;
    },
    'form.unit'() { if (!this.editingId) this.refreshOutcomeOrder(); },
    'form.lesson'() { if (!this.editingId) this.refreshOutcomeOrder(); },
    'form.scope_type'() { if (!this.editingId) this.refreshOutcomeOrder(); },
  },
  methods: {
    async getData(params = {}) {
      this.loading = true;
      try {
        const queryParams = { ...params };
        if (this.filterSubject) queryParams.school_subject = this.filterSubject;
        if (this.filterUnit) queryParams.unit = this.filterUnit;
        if (this.filterScope) queryParams.scope_type = this.filterScope;
        if (this.filterTargetGroup) queryParams.target_group = this.filterTargetGroup;

        const resp = await api.get('/api/academic/school-learning-outcomes/', { params: queryParams });
        const raw = resp?.data;
        if (Array.isArray(raw)) {
          this.items = { results: raw, count: raw.length };
        } else {
          this.items = raw || { results: [], count: 0 };
        }
      } catch {
        this.items = { results: [], count: 0 };
      } finally {
        this.loading = false;
      }
    },

    applyFilters() {
      this.getData();
    },

    resetFilters() {
      this.filterStage = null;
      this.filterClassTrack = null;
      this.filterSubject = null;
      this.filterUnit = null;
      this.filterScope = null;
      this.filterTargetGroup = null;
      this.getData();
    },

    onStageChange() {
      this.filterClassTrack = null;
      this.filterSubject = null;
      this.filterUnit = null;
    },
    onClassTrackChange() {
      this.filterSubject = null;
      this.filterUnit = null;
    },
    onSubjectChange() {
      this.filterUnit = null;
    },

    onFormStageChange() {
      this.form.class_track = null;
      this.form.school_subject = null;
      this.form.unit = null;
      this.form.lesson = null;
    },
    onFormClassTrackChange() {
      this.form.school_subject = null;
      this.form.unit = null;
      this.form.lesson = null;
    },
    onFormSubjectChange() {
      this.form.unit = null;
      this.form.lesson = null;
    },

    async refreshOutcomeOrder() {
      if (this.editingId || !this.form.unit) { if (!this.editingId) this.form.order = null; return; }
      const params = { unit: this.form.unit };
      if (this.form.scope_type === 'lesson' && this.form.lesson) params.lesson = this.form.lesson;
      try {
        const resp = await api.get('/api/academic/school-learning-outcomes/next-order/', { params });
        if (!this.editingId) this.form.order = resp?.data?.data?.next_order ?? resp?.data?.next_order ?? null;
      } catch (err) { console.error('Error fetching next outcome order:', err); }
    },
    openCreateDialog() {
      this.editingId = null;
      this.form = { stage: this.filterStage || null, class_track: this.filterClassTrack || null, school_subject: this.filterSubject || null, unit: this.filterUnit || null, lesson: null, scope_type: 'lesson', target_group: 'both', code: '', order: null, description: '', is_suitable_for_deaf_mute: true };
      this.dialogOpen = true;
      this.refreshOutcomeOrder();
    },

    editItem(item) {
      this.editingId = item.id;
      this.form = {
        stage: this.filterStage || null,
        class_track: this.filterClassTrack || null,
        school_subject: item.school_subject || this.filterSubject || null,
        unit: item.unit || null,
        lesson: item.lesson || null,
        scope_type: item.lesson ? 'lesson' : 'unit',
        target_group: item.target_group || 'both',
        code: item.code || '',
        order: item.order || 1,
        description: item.description || '',
        is_suitable_for_deaf_mute: Boolean(item.is_suitable_for_deaf_mute),
      };
      this.dialogOpen = true;
    },

    async saveObjective() {
      if (!this.form.unit || !this.form.description.trim()) return;
      this.saving = true;
      try {
        const payload = {
          school_subject: this.form.school_subject || null,
          unit: this.form.unit,
          lesson: this.form.scope_type === 'lesson' ? this.form.lesson : null,
          scope_type: this.form.scope_type,
          target_group: this.form.target_group,
          is_suitable_for_deaf_mute: this.form.is_suitable_for_deaf_mute,
          code: this.form.code || '',
          order: this.form.order || null,
          description: this.form.description.trim(),
        };
        if (this.editingId) {
          await api.patch(`/api/academic/school-learning-outcomes/${this.editingId}/`, payload);
          this.$alert('success', { message: 'تم تحديث الهدف التربوي بنجاح' });
        } else {
          await api.post('/api/academic/school-learning-outcomes/', payload);
          this.$alert('success', { message: 'تم إضافة الهدف التربوي بنجاح' });
        }
        this.dialogOpen = false;
        this.getData();
      } catch {
        this.$alert('errorData', { message: 'تعذر حفظ الهدف التربوي' });
      } finally {
        this.saving = false;
      }
    },
  },
  mounted() {
    this.getData();
  },
};
</script>
