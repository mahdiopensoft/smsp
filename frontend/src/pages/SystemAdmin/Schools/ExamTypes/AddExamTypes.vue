<template>
  <drawer :data="data" :getData="getData" :items="items" click="api/academic/school-type-of-grades/">
    <template v-slot>
      <v-row dense>
        <custom-text-field
          v-model="data.name_ar"
          label="اسم البند (عربي)"
          icon="abjad-arabic"
          cols="12" :max-length="100" :counter="100"
          :rules="[$required, $ar_text, $max_length(100)]"
        />
        <custom-text-field
          v-model="data.name_en"
          label="اسم البند (إنجليزي)"
          icon="alpha-e"
          cols="12" :max-length="100" :counter="100" :rules="[$max_length(100)]"
        />
        <auto-list
          v-model="data.category"
          name="GradeCategoryChoice"
          label="تصنيف البند"
          cols="12"
          :add="false"
          :rules="[$required]"
        />
        <custom-text-field
          v-model="data.code"
          label="رمز البند"
          icon="barcode"
          cols="6" :max-length="20" :counter="20" :rules="[$max_length(20)]"
        />
        <custom-text-field
          v-model="data.order"
          label="ترتيب البند"
          type="text"
          inputmode="numeric"
          icon="sort-numeric-ascending"
          cols="6"
          :max-length="4"
          :counter="4"
          :rules="[$numeric, v => v === null || v === '' || (Number.isInteger(Number(v)) && Number(v) >= 0 && Number(v) <= 9999) || 'الترتيب يجب أن يكون رقماً صحيحاً بين 0 و 9999']"
        />
        <custom-text-note
          v-model="data.description"
          label="الوصف"
          cols="12"
          :max-length="500"
          :rules="[$max_length(500)]"
        />
        <custom-check-box
          v-model="data.is_active"
          label="نشط ومفعّل"
          cols="12"
        />
      </v-row>
    </template>
  </drawer>
</template>

<script>
export default {
  name: 'AddExamTypes',
  props: {
    data: { type: Object, default: () => ({}) },
    items: { type: [Array, Object], default: () => ({}) },
    getData: { type: Function, default: () => {} },
  },
}
</script>
