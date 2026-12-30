<template>
  <drawer
    :data="data"
    :getData="getData"
    :click="saveExamPeriod"
    :items="items"
    title="فترة امتحانية"
    :re_open="false"
  >
    <template v-slot>
      <v-row dense :key="'period-form-' + (data?.id || 'new')">
        <fields
          :data="data"
          url="school-exam-periods"
          :attr="fieldsAttr"
        >
          <template #default="{ field }">
            <auto-list
              v-if="field && field.name === 'period'"
              v-model="data.period"
              name="ExamPeriodChoice"
              label="الفترة"
              placeholder="اختر الفترة"
              cols="12"
              :add="false"
              :clearable="false"
              :selected-label="data?.period_display || ''"
              :rules="periodRules"
            />
            <custom-time-picker
              v-else-if="field && field.name === 'start_at'"
              v-model="data.start_at"
              label="وقت البداية"
              icon="mdi-clock-start"
              cols="12"
              :is-required="true"
              :rules="startAtRules"
            />
            <custom-time-picker
              v-else-if="field && field.name === 'end_at'"
              v-model="data.end_at"
              label="وقت النهاية"
              icon="mdi-clock-end"
              cols="12"
              :is-required="true"
              :rules="endAtRules"
            />
            <field
              v-else-if="field && field.name"
              v-model="data[field.name]"
              :field="field"
              :attr="fieldsAttr[field.name] || {}"
            />
          </template>
        </fields>
      </v-row>
    </template>
  </drawer>
</template>

<script>
import CustomTimePicker from '@/components/CustomTimePicker.vue';

export default {
  name: 'AddSchoolExamPeriods',
  components: { CustomTimePicker },
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  computed: {
    periodRules() {
      return [
        (v) => (v !== null && v !== undefined && v !== '') || 'الفترة الامتحانية مطلوبة.',
      ];
    },
    startAtRules() {
      return [
        () => Boolean(this.data?.start_at) || 'وقت البداية مطلوب.',
      ];
    },
    endAtRules() {
      return [
        () => Boolean(this.data?.end_at) || 'وقت النهاية مطلوب.',
        () => {
          const s = this.toMinutes(this.data?.start_at);
          const e = this.toMinutes(this.data?.end_at);
          if (s === null || e === null) return true;
          if (e <= s) return 'يجب أن يكون وقت النهاية بعد وقت البداية.';
          if (e - s < 15) return 'مدة الفترة الامتحانية يجب أن لا تقل عن 15 دقيقة.';
          return true;
        },
      ];
    },
    fieldsAttr() {
      return {
        period: {
          name_list: 'ExamPeriodChoice',
          add: false,
          placeholder: 'اختر الفترة',
          selectedLabel: this.data?.period_display || '',
        },
      };
    },
  },
  methods: {
    toMinutes(val) {
      if (!val) return null;
      const m = String(val).trim().match(/^(\d{1,2}):(\d{2})/);
      if (!m) return null;
      return Number(m[1]) * 60 + Number(m[2]);
    },
    async saveExamPeriod() {
      const url = 'api/academic/school-exam-periods/';
      const isEdit = Boolean(this.data?.id);
      const rawPeriod = this.data?.period;
      const payload = {
        period: rawPeriod !== null && rawPeriod !== undefined && rawPeriod !== '' ? Number(rawPeriod) : null,
        start_at: this.data?.start_at || null,
        end_at: this.data?.end_at || null,
      };
      if (isEdit && this.data?.academic_year) {
        payload.academic_year = this.data.academic_year;
      }
      try {
        const resp = isEdit
          ? await this.$axios.put(`${url}${this.data.id}/`, payload, { skipInterceptor: true })
          : await this.$axios.post(url, payload, { skipInterceptor: true });
        if (resp?.data?.success === false) {
          this.$alert?.('error', {
            title: 'تعذر حفظ الفترة الامتحانية',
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
            title: errData.message || 'تعذر حفظ الفترة الامتحانية',
            message: detailText || errData.detail || err.message || 'يرجى التحقق من البيانات المدخلة.',
          });
        }
        throw err;
      }
    },
  },
};
</script>
