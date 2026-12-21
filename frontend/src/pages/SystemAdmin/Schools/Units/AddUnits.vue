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
      <v-row>
        <fields
          :data="data"
          url="units"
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
        يُملأ ترتيب الوحدة تلقائياً بآخر رقم متاح، ويمكنك تغييره لأي رقم (مثل 1 أو 2) ليُزاح السابق تلقائياً بدون تعارض.
      </div>
    </template>
  </drawer>
</template>

<script>
export default {
  name: 'AddUnits',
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
          'ترتيب الوحدة يجب أن يكون بين 1 و 1000.',
      ],
    };
  },
  computed: {
    fieldsAttr() {
      return {
        class_subject: {
          selectObject: this.onClassSubjectSelect,
        },
        order: { depend: false },
        is_active: { default: true },
      };
    },
  },
  methods: {
    onClassSubjectSelect(val, obj) {
      if (!this.data) return;
      const subjId = obj?.school_subject || obj?.subject || null;
      if (subjId && !this.data.school_subject) {
        this.data.school_subject = subjId;
      }
    },
    async saveUnit() {
      const url = 'api/academic/school-units/';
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
