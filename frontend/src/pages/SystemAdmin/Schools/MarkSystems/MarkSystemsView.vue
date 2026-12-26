<template>
  <div class="mark-systems-page">
    <add-mark-systems v-model="drawer" :data="data" :getData="getData" :items="items" />
    <marks-distribution-dialog
      v-model="distDialog"
      :marks-system="selectedSystem"
      @saved="() => getData()"
    />

    <custom-data-table
      v-bind="{
        items,
        getData,
        headers,
        editItem,
        delItem: url,
        create: openCreate,
        actionList,
      }"
      :hasFilter="false"
      :log="false"
      :restore="false"
    >
      <template #item-slot="{ item, key }">
        <template v-if="key === 'num_number'">
          <span class="font-mono text-body-2">{{ item.num_number }}</span>
        </template>

        <template v-else-if="key === 'max_grade'">
          <span class="font-mono text-body-2">{{ item.max_grade }}</span>
        </template>

        <template v-else-if="key === 'min_grade'">
          <span class="font-mono text-body-2">{{ item.min_grade }}</span>
        </template>

        <template v-else-if="key === 'requires_double_entry'">
          <v-chip size="x-small" :color="item.requires_double_entry ? 'primary' : 'grey'" variant="tonal" class="font-weight-medium">
            {{ item.requires_double_entry ? 'مزدوج' : 'مفرد' }}
          </v-chip>
        </template>

        <template v-else-if="key === 'distribution_status'">
          <v-chip
            size="small"
            :color="item.is_distribution_complete ? 'success' : 'warning'"
            variant="tonal"
            class="font-weight-medium cursor-pointer"
            @click="openDistribution(item)"
          >
            <v-icon start size="13">{{ item.is_distribution_complete ? 'mdi-check-circle-outline' : 'mdi-alert-circle-outline' }}</v-icon>
            {{ item.plans_count || 0 }} / {{ item.num_number }}
            ({{ item.plans_grade_sum || 0 }}/{{ item.max_grade }})
          </v-chip>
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
import AddMarkSystems from './AddMarkSystems.vue'
import MarksDistributionDialog from './MarksDistributionDialog.vue'

export default {
  name: 'MarkSystemsView',
  components: {
    AddMarkSystems,
    MarksDistributionDialog,
  },
  data() {
    return {
      url: 'api/academic/school-marks-systems/',
      data: {},
      items: {},
      drawer: false,
      distDialog: false,
      selectedSystem: null,
    }
  },
  computed: {
    headers() {
      return [
        { title: 'اسم نظام الدرجات', key: 'name', sortable: true },
        { title: 'عدد بنود التوزيع', key: 'num_number', sortable: true, align: 'center', width: '130px' },
        { title: 'النهاية العظمى', key: 'max_grade', sortable: true, align: 'center', width: '125px' },
        { title: 'النهاية الصغرى', key: 'min_grade', sortable: true, align: 'center', width: '125px' },
        { title: 'الإدخال المزدوج', key: 'requires_double_entry', sortable: true, align: 'center', width: '125px' },
        { title: 'حالة التوزيع', key: 'distribution_status', sortable: false, align: 'center', width: '175px' },
        { title: 'الحالة', key: 'is_active', sortable: true, align: 'center', width: '100px' },
      ]
    },
  },
  methods: {
    openCreate() {
      this.data = {
        num_number: 1,
        max_grade: 100,
        min_grade: 49,
        requires_double_entry: true,
        is_active: true,
      }
      this.drawer = true
    },
    editItem(item) {
      this.data = { ...item }
      this.drawer = true
    },
    openDistribution(item) {
      this.selectedSystem = { ...item }
      this.distDialog = true
    },
    actionList(item) {
      return [
        {
          title_ar: 'توزيع الدرجات',
          title_en: 'Grade Distribution',
          click: () => this.openDistribution(item),
        },
      ]
    },
    async getData(params = this.$params) {
      const res = await this.$axios(this.url, params)
      this.items = res.data
      return res
    },
  },
}
</script>
