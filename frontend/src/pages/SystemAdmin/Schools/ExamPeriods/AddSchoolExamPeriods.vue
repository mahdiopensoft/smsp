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
      <v-row>
        <fields
          :data="data"
          url="school-exam-periods"
          :attr="fieldsAttr"
        >
          <template #default="{ field }">
            <custom-time-picker
              v-if="field.name === 'start_at'"
              v-model="data.start_at"
              label="وقت البداية"
              icon="mdi-clock-start"
              cols="12"
            />
            <custom-time-picker
              v-else-if="field.name === 'end_at'"
              v-model="data.end_at"
              label="وقت النهاية"
              icon="mdi-clock-end"
              cols="12"
            />
            <custom-text-field
              v-else-if="field.name === 'order'"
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
        يُملأ ترتيب الفترة تلقائياً بآخر رقم متاح، ويمكنك تغييره لأي رقم ليُزاح السابق تلقائياً بدون تعارض.
      </div>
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
  data() {
    return {
      orderRules: [
        (v) =>
          v === null ||
          v === undefined ||
          v === '' ||
          (Number(v) >= 1 && Number(v) <= 1000) ||
          'ترتيب الفترة يجب أن يكون بين 1 و 1000.',
      ],
    };
  },
  computed: {
    fieldsAttr() {
      return {
        academic_year: {
          name_list: 'AcademicYear',
          label: 'السنة الدراسية (اختياري)',
          add: false,
          update: () => this.refreshNextOrder(),
        },
        code: {
          null: false,
        },
        name_ar: {
          null: false,
        },
        order: {
          depend: false,
        },
        is_active: {
          default: true,
        },
      };
    },
  },
  methods: {
    async refreshNextOrder() {
      if (!this.data || this.data.id) return;
      try {
        const params = {};
        if (this.data.academic_year) params.academic_year = this.data.academic_year;
        const resp = await this.$axios.get('api/academic/school-exam-periods/next-order/', { params });
        const nextOrder = resp?.data?.data?.next_order ?? resp?.data?.next_order ?? null;
        if (this.data && !this.data.id) {
          this.data.order = nextOrder;
        }
      } catch (err) {
        console.error('Error fetching next exam period order:', err);
      }
    },
    async saveExamPeriod() {
      const url = 'api/academic/school-exam-periods/';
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
