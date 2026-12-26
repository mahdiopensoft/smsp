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
      <v-row>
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
          @update:model-value="onClassTrackChange"
        />

        <auto-list
          v-model="data.subject"
          name="SubjectByClassTrack"
          :param="data.class_track"
          :placeholder="data.class_track ? 'اختر المادة الدراسية' : 'اختر الصف والمسار أولاً'"
          label="المادة الدراسية"
          cols="12"
          :add="false"
          :disabled="!data.class_track"
          :rules="[$required]"
          @update:model-value="onSubjectChange"
        />

        <auto-list
          v-model="data.semester"
          name="Semester"
          placeholder="اختر الفصل الدراسي (اختياري)"
          label="الفصل الدراسي"
          cols="12"
          :add="false"
          @update:model-value="onSemesterChange"
        />

        <auto-list
          v-model="data.unit"
          name="SchoolUnit"
          :param="unitParam"
          :placeholder="data.subject ? 'اختر الوحدة الدراسية' : 'اختر المادة الدراسية أولاً'"
          label="الوحدة الدراسية"
          cols="12"
          :add="false"
          :disabled="!data.subject"
          :rules="[$required]"
          @update:model-value="onUnitChange"
        />

        <fields
          :data="data"
          url="lessons"
          :attr="fieldsAttr"
        >
          <template #default="{ field }">
            <custom-text-field
              v-if="field.name === 'order'"
              v-model="data.order"
              label="الترتيب"
              type="number"
              icon="sort-numeric-ascending"
              cols="12"
              placeholder="تلقائي (آخر رقم متاح)"
              :rules="orderRules"
            />
            <field
              v-else
              v-model="data[field.name]"
              :field="field"
              :attr="fieldsAttr[field.name] || {}"
            />
          </template>
        </fields>
      </v-row>
      <div class="text-caption text-medium-emphasis px-3 pt-1">
        يُملأ ترتيب الدرس تلقائياً بآخر رقم متاح داخل الوحدة المختارة، ويمكنك تغييره لأي رقم ليُزاح السابق وما بعده داخل نفس الوحدة تلقائياً مع إظهار تنبيه باسمه.
      </div>
    </template>
  </drawer>
</template>

<script>
import shared from "external-components";

export default {
  name: 'AddLessons',
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  computed: {
    unitParam() {
      const p = {};
      if (this.data?.subject) p.school_subject = this.data.subject;
      if (this.data?.class_track) p.class_track = this.data.class_track;
      if (this.data?.semester) p.semester = this.data.semester;
      return Object.keys(p).length ? p : null;
    },
    fieldsAttr() {
      return {
        subject: { depend: false },
        unit: { depend: false },
        order: { depend: false },
        is_active: { default: true },
      };
    },
    orderRules() {
      return [
        (v) =>
          v === null ||
          v === undefined ||
          v === '' ||
          (Number(v) >= 1 && Number(v) <= 1000) ||
          'ترتيب الدرس يجب أن يكون بين 1 و 1000.',
      ];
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
        if (val.subject && !val.school_subject) {
          val.school_subject = val.subject;
        }

        // عند التعديل: إذا كانت الوحدة محددة ولكن الفلاتر الأبوية فارغة
        if (val.unit && (!val.stage || !val.class_track || !val.subject)) {
          this.resolveUnitHierarchy(val.unit);
        }
      },
    },
  },
  methods: {
    onStageChange() {
      if (this.data) {
        this.data.class_track = null;
        this.data.subject = null;
        this.data.school_subject = null;
        this.data.unit = null;
        if (!this.data.id) this.data.order = null;
      }
    },
    onClassTrackChange() {
      if (this.data) {
        this.data.subject = null;
        this.data.school_subject = null;
        this.data.unit = null;
        if (!this.data.id) this.data.order = null;
      }
    },
    onSubjectChange(val) {
      if (this.data) {
        this.data.subject = val;
        this.data.school_subject = val;
        this.data.unit = null;
        if (!this.data.id) this.data.order = null;
      }
    },
    onSemesterChange() {
      if (this.data) {
        this.data.unit = null;
        if (!this.data.id) this.data.order = null;
      }
    },
    async onUnitChange(unitId) {
      if (!this.data || this.data.id) return;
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
    async resolveUnitHierarchy(unitId) {
      if (!unitId || !this.data) return;
      try {
        const res = await shared.getData({
          path: `api/academic/school-units/${unitId}/`,
        });
        const unit = res?.data || res;
        if (unit && this.data) {
          if (!this.data.semester && unit.semester) {
            this.data.semester = unit.semester;
          }
          if (!this.data.subject) {
            this.data.subject = unit.school_subject || unit.class_subject?.school_subject || null;
            this.data.school_subject = this.data.subject;
          }
          if (!this.data.class_track && unit.class_subject?.class_track) {
            this.data.class_track = unit.class_subject.class_track;
          }
          if (!this.data.stage && unit.class_subject?.class_track_details?.stage) {
            this.data.stage = unit.class_subject.class_track_details.stage;
          }
        }
      } catch (e) {
        console.error('Failed to resolve unit hierarchy:', e);
      }
    },
  },
};
</script>
