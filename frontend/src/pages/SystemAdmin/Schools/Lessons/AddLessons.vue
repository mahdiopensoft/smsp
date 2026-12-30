<template>
  <drawer
    :data="data"
    :getData="getData"
    :click="saveLesson"
    :items="items"
    title="درس"
    :re_open="false"
  >
    <template v-slot>
      <v-row :key="cascadeFormKey">
        <!-- حقول تصفية هرمية مساعدة (غير موجودة كأعمدة مباشرة في SchoolLesson) -->
        <auto-list
          v-model="data.stage"
          name="Stage"
          placeholder="اختر المرحلة الدراسية"
          label="المرحلة الدراسية"
          cols="12"
          :add="false"
          :rules="[$required]"
          @update:model-value="onStageChange"
        />

        <auto-list
          v-model="data.class_track"
          name="ClassTrackByStage"
          :param="data.stage"
          :placeholder="data.stage ? 'اختر الصف والمسار' : 'اختر المرحلة أولاً'"
          label="الصف والمسار"
          cols="12"
          :add="false"
          :disabled="!data.stage"
          :rules="[$required]"
          :selected-label="data.class_track_name || ''"
          @update:model-value="onClassTrackChange"
        />

        <auto-list
          v-model="data.semester"
          name="Semester"
          placeholder="اختر الفصل الدراسي (اختياري)"
          label="الفصل الدراسي"
          cols="12"
          :add="false"
          :selected-label="data.semester_name || ''"
          @update:model-value="onSemesterChange"
        />

        <!-- بقية حقول الشاشة المعيارية مباشرة من Screen (lessons) -->
        <fields
          :data="data"
          url="lessons"
          :attr="fieldsAttr"
        />
      </v-row>
      <div class="text-caption text-medium-emphasis px-3 pt-1">
        يُملأ ترتيب الدرس تلقائياً بآخر رقم متاح داخل الوحدة المختارة، ويمكنك تغييره لأي رقم ليُزاح السابق وما بعده داخل نفس الوحدة تلقائياً مع إظهار تنبيه باسمه.
      </div>
    </template>
  </drawer>
</template>

<script>
import { createCascadeMixin } from '@/utils/cascadingForm';
import { strictIntRangeRule } from '@/utils/screenFieldLimits';

export default {
  name: 'AddLessons',
  mixins: [
    createCascadeMixin({
      prefix: 'lesson-form',
      fields: ['stage', 'class_track', 'school_subject', 'semester'],
    }),
  ],
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  computed: {
    unitParam() {
      const p = {};
      if (this.data?.school_subject) p.school_subject = this.data.school_subject;
      if (this.data?.class_track) p.class_track = this.data.class_track;
      if (this.data?.semester) p.semester = this.data.semester;
      return Object.keys(p).length ? p : null;
    },
    orderRules() {
      return [
        strictIntRangeRule({
          min: 1,
          max: 1000,
          required: Boolean(this.data?.id),
        }),
      ];
    },
    fieldsAttr() {
      return {
        school_subject: {
          name_list: 'SubjectByClassTrack',
          param: this.data?.class_track,
          disabled: !this.data?.class_track,
          placeholder: this.data?.class_track ? 'اختر المادة الدراسية' : 'اختر الصف والمسار أولاً',
          add: false,
          null: false,
          selectedLabel: this.data?.subject_name || '',
          update: (val) => this.onSubjectChange(val),
        },
        unit: {
          name_list: 'SchoolUnit',
          param: this.unitParam,
          disabled: !this.data?.school_subject,
          placeholder: this.data?.school_subject ? 'اختر الوحدة الدراسية' : 'اختر المادة الدراسية أولاً',
          add: false,
          null: false,
          selectedLabel: this.data?.unit_name || '',
          update: (val) => this.onUnitChange(val),
        },
        order: {
          null: true,
          type: 'number',
          min: 1,
          max: 1000,
          step: 1,
          maxLength: 4,
          placeholder: 'تلقائي (آخر رقم متاح)',
          rules: this.orderRules,
        },
        is_active: {
          default: true,
        },
      };
    },
  },
  watch: {
    data: {
      immediate: true,
      handler(val) {
        if (!val) return;
        if (val.is_active === undefined || val.is_active === null) {
          val.is_active = true;
        }
        if (!val.school_subject && val.subject) {
          val.school_subject = val.subject;
        }
        this.beginCascadeHydration(val);
      },
    },
  },
  methods: {
    onStageChange(val) {
      this.handleCascadeChange('stage', val, ['class_track', 'school_subject', 'unit'], () => {
        if (!this.data.id) this.data.order = null;
      });
    },
    onClassTrackChange(val) {
      this.handleCascadeChange('class_track', val, ['school_subject', 'unit'], () => {
        if (!this.data.id) this.data.order = null;
      });
    },
    onSubjectChange(val) {
      this.handleCascadeChange('school_subject', val, ['unit'], () => {
        if (!this.data.id) this.data.order = null;
      });
    },
    onSemesterChange(val) {
      this.handleCascadeChange('semester', val, ['unit'], () => {
        if (!this.data.id) this.data.order = null;
      });
    },
    async onUnitChange(unitId) {
      if (this.isHydrating || !this.data || this.data.id) return;
      if (!unitId) {
        this.data.order = null;
        return;
      }
      try {
        const resp = await this.$axios.get('api/academic/school-lessons/next-order/', {
          params: { unit: unitId },
        });
        const nextOrder = resp?.data?.data?.next_order ?? resp?.data?.next_order ?? null;
        if (this.data && !this.data.id && Number(this.data.unit) === Number(unitId)) {
          this.data.order = nextOrder;
        }
      } catch (err) {
        console.error('Error fetching next lesson order for unit:', err);
      }
    },
    async saveLesson() {
      const url = 'api/academic/school-lessons/';
      const payload = { ...this.data };
      const isEdit = Boolean(payload.id);
      if (!isEdit && (payload.order === '' || payload.order === undefined)) {
        payload.order = null;
      }
      try {
        const resp = isEdit
          ? await this.$axios.put(`${url}${payload.id}/`, payload)
          : await this.$axios.post(url, payload);
        if (resp?.data?.success === false) {
          this.$alert?.('error', {
            title: 'تعذر حفظ الدرس',
            message: resp.data.message || 'فشلت عملية الحفظ في الخادم.',
          });
          throw new Error(resp.data.message || 'Save failed');
        }
        const shiftNotice = resp?.data?.data?.order_shift_notice || resp?.data?.order_shift_notice;
        if (shiftNotice) {
          this.$alert?.('info', {
            title: 'تم تعديل الترتيب وإزاحة السابق تلقائياً',
            message: shiftNotice,
          });
        }
        return resp;
      } catch (err) {
        const errData = err?.response?.data;
        if (errData) {
          const details = errData.details || errData;
          const detailText =
            typeof details === 'object'
              ? Object.values(details).flat().filter(Boolean).join(' | ')
              : '';
          this.$alert?.('error', {
            title: errData.message || 'تعذر حفظ الدرس',
            message: detailText || errData.detail || err.message || 'يرجى التحقق من البيانات المدخلة.',
          });
        }
        throw err;
      }
    },
  },
};
</script>
