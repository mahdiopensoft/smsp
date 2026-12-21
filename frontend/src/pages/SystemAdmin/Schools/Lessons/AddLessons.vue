<template>
  <drawer
    :data="data"
    :getData="getData"
    click="api/academic/school-lessons/"
    :items="items"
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
        />

        <fields
          :data="data"
          url="lessons"
          :attr="fieldsAttr"
        />
      </v-row>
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
        order: { default: 1 },
        is_active: { default: true },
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
        if (val.order === undefined || val.order === null) {
          val.order = 1;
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
      }
    },
    onClassTrackChange() {
      if (this.data) {
        this.data.subject = null;
        this.data.school_subject = null;
        this.data.unit = null;
      }
    },
    onSubjectChange(val) {
      if (this.data) {
        this.data.subject = val;
        this.data.school_subject = val;
        this.data.unit = null;
      }
    },
    onSemesterChange() {
      if (this.data) {
        this.data.unit = null;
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
        // Fallback silently
      }
    },
  },
};
</script>
