<template>
  <drawer
    :data="data"
    :getData="getData"
    :click="saveUnit"
    :items="items"
    title="وحدة دراسية"
    :re_open="false"
  >
    <template v-slot>
      <v-row dense :key="cascadeFormKey">
        <!-- حقل تصفية هرمي مساعد (غير موجود كعمود مباشر في SchoolUnit) -->
        <auto-list
          v-model="data.class_track"
          name="ClassTrack"
          label="مسار الصف"
          placeholder="اختر مسار الصف"
          cols="12"
          :add="false"
          :rules="[$required]"
          :selected-label="data.class_track_name || ''"
          @update:model-value="onClassTrackChange"
        />

        <!-- بقية حقول الشاشة المعيارية مباشرة من Screen (units) -->
        <fields
          :data="data"
          url="units"
          :attr="fieldsAttr"
        />
      </v-row>

      <div class="text-caption text-medium-emphasis px-3 pt-1">
        يُملأ ترتيب الوحدة تلقائياً بآخر رقم متاح، ويمكنك تغييره لأي رقم (مثل 1 أو 2) ليُزاح السابق تلقائياً بدون تعارض.
      </div>
    </template>
  </drawer>
</template>

<script>
import { createCascadeMixin } from '@/utils/cascadingForm';
import { strictIntRangeRule } from '@/utils/screenFieldLimits';

export default {
  name: 'AddUnits',
  mixins: [
    createCascadeMixin({
      prefix: 'unit-form',
      fields: ['class_track', 'school_subject'],
    }),
  ],
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  computed: {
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
          placeholder: this.data?.class_track ? 'اختر المادة الدراسية' : 'اختر مسار الصف أولاً',
          add: false,
          null: false,
          selectedLabel: this.data?.subject_name || '',
          update: (val) => this.onSubjectChange(val),
        },
        semester: {
          name_list: 'Semester',
          add: false,
          placeholder: 'اختر الفصل الدراسي (اختياري)',
          selectedLabel: this.data?.semester_name || '',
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
        this.beginCascadeHydration(val);
      },
    },
  },
  methods: {
    onClassTrackChange(val) {
      this.handleCascadeChange('class_track', val, ['school_subject', 'class_subject']);
    },
    onSubjectChange(val) {
      this.handleCascadeChange('school_subject', val, ['class_subject']);
    },
    async saveUnit() {
      const url = 'api/academic/school-units/';
      const payload = { ...this.data };
      const isEdit = Boolean(payload.id);
      if (payload.class_track && payload.school_subject) {
        delete payload.class_subject;
      }
      if (!isEdit && (payload.order === '' || payload.order === undefined)) {
        payload.order = null;
      }
      try {
        const resp = isEdit
          ? await this.$axios.put(`${url}${payload.id}/`, payload)
          : await this.$axios.post(url, payload);
        if (resp?.data?.success === false) {
          this.$alert?.('error', {
            title: 'تعذر حفظ الوحدة الدراسية',
            message: resp.data.message || 'فشلت عملية الحفظ في الخادم.',
          });
          throw new Error(resp.data.message || 'Save failed');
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
            title: errData.message || 'تعذر حفظ الوحدة الدراسية',
            message: detailText || errData.detail || err.message || 'يرجى التحقق من البيانات المدخلة.',
          });
        }
        throw err;
      }
    },
  },
};
</script>
