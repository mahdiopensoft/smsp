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
      <v-row dense :key="'unit-form-' + (data?.id || 'new')">
        <!-- 1. مسار الصف (مادة مسار الصف - المستوى والمسار) -->
        <auto-list
          v-model="data.class_track"
          name="ClassTrack"
          label="مسار الصف"
          placeholder="اختر مسار الصف"
          cols="12"
          :add="false"
          :rules="[$required]"
          :initial-object="initialClassTrackObj"
          @update:model-value="onClassTrackChange"
        />

        <!-- 2. المادة الدراسية (تظهر تلقائياً حسب مسار الصف المختار) -->
        <auto-list
          v-model="data.school_subject"
          name="SubjectByClassTrack"
          :param="data.class_track"
          label="المادة الدراسية"
          :placeholder="data.class_track ? 'اختر المادة الدراسية' : 'اختر مسار الصف أولاً'"
          cols="12"
          :add="false"
          :disabled="!data.class_track"
          :rules="[$required]"
          :initial-object="initialSubjectObj"
          @update:model-value="onSubjectChange"
        />

        <!-- 3. الفصل الدراسي (اختياري) -->
        <auto-list
          v-model="data.semester"
          name="Semester"
          label="الفصل الدراسي"
          placeholder="اختر الفصل الدراسي (اختياري)"
          cols="12"
          :add="false"
          :initial-object="initialSemesterObj"
        />

        <!-- 4. اسم الوحدة (عربي) -->
        <custom-text-field
          v-model="data.name_ar"
          label="اسم الوحدة (عربي)"
          placeholder="أدخل اسم الوحدة الدراسية بالعربية"
          icon="abjad-arabic"
          cols="12"
          :rules="[$required]"
        />

        <!-- 5. اسم الوحدة (إنجليزي) -->
        <custom-text-field
          v-model="data.name_en"
          label="اسم الوحدة (إنجليزي)"
          placeholder="Unit Name (Optional)"
          icon="alpha-e"
          cols="12"
          dir="ltr"
        />

        <!-- 6. الترتيب -->
        <custom-text-field
          v-model="data.order"
          label="الترتيب"
          type="number"
          icon="sort-numeric-ascending"
          cols="12"
          placeholder="تلقائي (آخر رقم متاح)"
          :rules="orderRules"
        />

        <!-- 7. حالة التفعيل -->
        <custom-check-box
          v-model="data.is_active"
          label="مفعل"
          cols="12"
        />
      </v-row>

      <div class="text-caption text-medium-emphasis px-3 pt-1">
        يُملأ ترتيب الوحدة تلقائياً بآخر رقم متاح، ويمكنك تغييره لأي رقم (مثل 1 أو 2) ليُزاح السابق تلقائياً بدون تعارض.
      </div>
    </template>
  </drawer>
</template>

<script>
import shared from "external-components";

export default {
  name: 'AddUnits',
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  data() {
    return {
      isHydrating: false,
      prevClassTrack: null,
      orderRules: [
        (v) =>
          v === null ||
          v === undefined ||
          v === '' ||
          (Number(v) >= 1 && Number(v) <= 1000) ||
          'ترتيب الوحدة يجب أن يكون بين 1 و 1000.',
      ],
    };
  },
  computed: {
    initialClassTrackObj() {
      if (this.data?.class_track && this.data?.class_track_name) {
        return {
          id: this.data.class_track,
          full_name: this.data.class_track_name,
          name_ar: this.data.class_track_name,
        };
      }
      return null;
    },
    initialSubjectObj() {
      if (this.data?.school_subject && this.data?.subject_name) {
        return {
          id: this.data.school_subject,
          name_ar: this.data.subject_name,
        };
      }
      return null;
    },
    initialSemesterObj() {
      if (this.data?.semester && this.data?.semester_name) {
        return {
          id: this.data.semester,
          name_ar: this.data.semester_name,
        };
      }
      return null;
    },
  },
  watch: {
    data: {
      immediate: true,
      handler(val) {
        if (!val) return;
        this.isHydrating = true;
        if (val.is_active === undefined || val.is_active === null) {
          val.is_active = true;
        }
        this.prevClassTrack = val.class_track ?? null;

        // عند التعديل: استكمال مسار الصف والمادة من class_subject إذا كان أحدهما غير موجود في الصف
        if (val.class_subject && (!val.class_track || !val.school_subject)) {
          this.hydrateFromClassSubject(val.class_subject);
        }

        this.$nextTick(() => {
          this.isHydrating = false;
        });
      },
    },
  },
  methods: {
    onClassTrackChange(val) {
      if (this.isHydrating || !this.data) return;
      if (this.prevClassTrack === val) return;
      this.prevClassTrack = val ?? null;
      this.data.school_subject = null;
      this.data.class_subject = null;
    },
    onSubjectChange() {
      if (this.isHydrating || !this.data) return;
      this.data.class_subject = null;
    },
    async hydrateFromClassSubject(classSubjectId) {
      if (!classSubjectId || !this.data) return;
      try {
        const res = await shared.getData({
          path: `api/academic/class-subjects/${classSubjectId}/`,
        });
        const cs = res?.data || res;
        if (cs && this.data) {
          this.isHydrating = true;
          if (!this.data.class_track && (cs.class_track || cs.fk_class_track)) {
            this.data.class_track = cs.class_track || cs.fk_class_track;
            this.prevClassTrack = this.data.class_track;
          }
          if (!this.data.class_track_name && cs.class_track_name) {
            this.data.class_track_name = cs.class_track_name;
          }
          if (!this.data.school_subject && (cs.school_subject || cs.fk_subject)) {
            this.data.school_subject = cs.school_subject || cs.fk_subject;
          }
          if (!this.data.subject_name && (cs.subject_name || cs.school_subject_name)) {
            this.data.subject_name = cs.subject_name || cs.school_subject_name;
          }
          this.$nextTick(() => {
            this.isHydrating = false;
          });
        }
      } catch (err) {
        console.error("Failed to hydrate class_subject hierarchy:", err);
      }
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
