<template>
  <drawer
    :data="data"
    :getData="getData"
    :click="saveSubject"
    :items="items"
    title="مادة دراسية"
    :re_open="false"
  >
    <template v-slot>
      <v-row>
        <fields
          :data="data"
          url="subjects"
          :attr="fieldsAttr"
        >
          <template #default="{ field }">
            <custom-text-field
              v-if="field.name === 'subject_order'"
              v-model="data.subject_order"
              label="ترتيب المادة"
              type="number"
              min="1"
              max="1000"
              step="1"
              :maxLength="4"
              icon="sort-numeric-ascending"
              cols="12"
              placeholder="تلقائي (آخر رقم متاح)"
              :rules="orderRules"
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
      <div class="text-caption text-medium-emphasis px-3 pt-1">
        يُملأ ترتيب المادة تلقائياً بآخر رقم متاح، ويمكنك تغييره لأي رقم (مثل 1 أو 2) ليُزاح السابق تلقائياً بدون تعارض.
      </div>
    </template>
  </drawer>
</template>

<script>
import { strictIntRangeRule } from '@/utils/screenFieldLimits';

export default {
  name: 'AddSubjects',
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  data() {
    return {
      fieldsAttr: {
        is_ministerial: { default: true },
        is_detailed: { default: true },
        is_active: { default: true },
        subject_order: { depend: false },
      },
    };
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
  },
  methods: {
    async saveSubject() {
      const url = 'api/academic/school-subjects/';
      const payload = { ...this.data };
      const isEdit = Boolean(payload.id);
      if (!isEdit && (payload.subject_order === '' || payload.subject_order === undefined)) {
        payload.subject_order = null;
      }
      try {
        const resp = isEdit
          ? await this.$axios.put(`${url}${payload.id}/`, payload)
          : await this.$axios.post(url, payload);
        if (resp?.data?.success === false) {
          this.$alert?.('error', {
            title: 'تعذر حفظ المادة',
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
            title: errData.message || 'تعذر حفظ المادة الدراسية',
            message: detailText || errData.detail || err.message || 'يرجى التحقق من البيانات المدخلة.',
          });
        }
        throw err;
      }
    },
  },
};
</script>
