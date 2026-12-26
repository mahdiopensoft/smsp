<template>
  <div class="exam-types-page">
    <add-exam-types v-model="drawer" :data="data" :getData="getData" :items="items" />
    <import-exam-types-dialog v-if="importDialog" v-model="importDialog" @imported="() => getData()" />

    <custom-data-table
      v-bind="{
        items,
        getData,
        headers,
        editItem,
        delItem: url,
        create: openCreate,
      }"
      :hasFilter="false"
      :log="false"
      :restore="false"
    >
      <template #header-actions>
        <custom-btn
          label="استيراد من Excel"
          icon="microsoft-excel"
          color="primary"
          variant="tonal"
          :click="() => (importDialog = true)"
        />
      </template>

      <template #item-slot="{ item, key }">
        <template v-if="key === 'category_display'">
          <v-chip size="small" :color="getCategoryColor(item.category)" variant="tonal" class="font-weight-medium">
            {{ item.category_display || item.category__display || '—' }}
          </v-chip>
        </template>

        <template v-else-if="key === 'code'">
          <span class="font-mono text-body-2">{{ item.code || '—' }}</span>
        </template>

        <template v-else-if="key === 'is_active'">
          <v-chip size="x-small" :color="item.is_active ? 'success' : 'error'" variant="tonal" class="font-weight-medium">
            {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
          </v-chip>
        </template>
      </template>
    </custom-data-table>
  </div>
</template>

<script>
import AddExamTypes from './AddExamTypes.vue'
import ImportExamTypesDialog from './ImportExamTypesDialog.vue'

export default {
  name: 'ExamTypesView',
  components: {
    AddExamTypes,
    ImportExamTypesDialog,
  },
  data() {
    return {
      url: 'api/academic/school-type-of-grades/',
      data: {},
      items: {},
      drawer: false,
      importDialog: false,
    }
  },
  computed: {
    headers() {
      return [
        { title: 'اسم البند (عربي)', key: 'name_ar', sortable: true },
        { title: 'اسم البند (إنجليزي)', key: 'name_en', sortable: true },
        { title: 'تصنيف البند', key: 'category_display', sortable: false, align: 'center', width: '165px' },
        { title: 'رمز البند', key: 'code', sortable: true, align: 'center', width: '115px' },
        { title: 'الترتيب', key: 'order', sortable: true, align: 'center', width: '95px' },
        { title: 'الوصف', key: 'description', sortable: false },
        { title: 'الحالة', key: 'is_active', sortable: true, align: 'center', width: '100px' },
      ]
    },
  },
  methods: {
    openCreate() {
      this.data = { category: 2, is_active: true }
      this.drawer = true
    },
    editItem(item) {
      this.data = { ...item }
      this.drawer = true
    },
    getCategoryColor(category) {
      const val = Number(category)
      if (val === 1) return 'info'
      if (val === 2) return 'primary'
      return 'secondary'
    },
    async getData(params = this.$params) {
      const res = await this.$axios(this.url, params)
      this.items = res.data
      return res
    },
  },
}
</script>
