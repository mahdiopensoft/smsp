<template>
  <div class="section-group-card pa-6 rounded-2xl">
    <!-- Unified Flat Official Header -->
    <div class="matrix-subtab-header">
      <div class="d-flex align-center gap-3">
        <v-avatar size="40" color="primary" variant="tonal" class="rounded-xl">
          <v-icon size="22">mdi-radar</v-icon>
        </v-avatar>
        <div>
          <h4 class="text-subtitle-1 font-weight-black mb-0 text-high-emphasis">
            4. سجل ومتابعة مهام التوزيع والتصدير
          </h4>
          <span class="text-caption text-medium-emphasis">
            مراقبة استلام المؤسسات، فك الحجب الطارئ، والانتقال المباشر لمركز الطباعة والمظاريف
          </span>
        </div>
      </div>

      <div class="d-flex align-center gap-2">
        <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium">
          {{ tableItems.count || 0 }} مهمة مسجلة
        </v-chip>
        <custom-btn
          type="create"
          label="جدولة توزيع جديد"
          color="primary"
          class="font-weight-bold px-4"
          :click="() => $emit('open-new-wizard')"
        />
      </div>
    </div>

    <!-- Filters Bar -->
    <filter-fields label="خيارات البحث وتصفية مهام التوزيع" class="border-subtle pa-4 rounded-xl mb-4">
      <v-row dense class="align-center">
        <auto-list
          :model-value="filterInstitutionType"
          name="LocalLabelOption"
          :objects="institutionTypeFilterOptions"
          cols="3"
          label="نوع المؤسسة التعليمية"
          icon="domain"
          :add="false"
          @update:model-value="$emit('update:filterInstitutionType', $event)"
        />

        <auto-list
          :model-value="filterTargetLevel"
          name="LocalLabelOption"
          :objects="targetLevelFilterOptions"
          cols="3"
          label="مستوى الاستهداف"
          icon="sitemap"
          :add="false"
          @update:model-value="$emit('update:filterTargetLevel', $event)"
        />

        <auto-list
          :model-value="filterStatus"
          name="LocalLabelOption"
          :objects="statusFilterOptions"
          cols="3"
          label="حالة المهمة"
          icon="check-circle-outline"
          :add="false"
          @update:model-value="$emit('update:filterStatus', $event)"
        />

        <v-col cols="auto" class="d-flex align-center gap-2 mb-6">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold px-5"
            :click="() => $emit('apply-filters')"
          />
          <custom-btn
            icon="filter-off"
            label="الغاء فلترة"
            variant="tonal"
            color="error"
            class="font-weight-bold"
            :click="() => $emit('reset-filters')"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- Custom Data Table -->
    <div class="rounded-xl overflow-hidden border-subtle">
      <custom-data-table
        :headers="tableHeaders"
        :items="tableItems"
        :getData="getData"
        :customLoading="loading"
        class="bg-transparent"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :showSelect="false"
        :editItem="false"
        :hasInfo="false"
      >
        <template #item-slot="{ item, key }">
          <template v-if="key === 'title'">
            <div class="py-1">
              <div class="font-weight-bold text-subtitle-2">{{ item.title }}</div>
              <div class="text-caption text-medium-emphasis">
                {{ item.exam_title }}
                <span v-if="item.exam_unique_code" class="font-mono ms-1">({{ item.exam_unique_code }})</span>
                <span class="mx-1">•</span>
                <span>ورقي + OMR</span>
              </div>
            </div>
          </template>

          <template v-else-if="key === 'institution_type'">
            <span class="text-body-2 font-weight-medium">{{ getInstTypeLabel(item) }}</span>
          </template>

          <template v-else-if="key === 'target_level'">
            <span class="text-body-2 font-weight-medium">{{ getLevelLabel(item.target_level) }}</span>
          </template>

          <template v-else-if="key === 'targeted_schools_count'">
            <div class="d-flex align-center gap-2">
              <v-progress-linear
                :model-value="item.targeted_schools_count ? (item.received_schools_count / item.targeted_schools_count) * 100 : 0"
                color="primary"
                height="8"
                rounded
                style="width: 72px"
              />
              <span class="text-caption font-weight-bold font-mono">
                {{ item.received_schools_count || 0 }} / {{ item.targeted_schools_count || 0 }}
              </span>
            </div>
          </template>

          <template v-else-if="key === 'accessible_from'">
            <div class="text-caption font-weight-bold">{{ formatDateTime(item.accessible_from) }}</div>
            <div class="text-caption text-medium-emphasis">{{ formatDateTime(item.exam_start_at) }}</div>
          </template>

          <template v-else-if="key === 'status'">
            <v-chip size="small" :color="getStatusColor(item.status)" variant="tonal" class="font-weight-medium">
              {{ getStatusLabel(item.status) }}
            </v-chip>
          </template>
        </template>

        <template #action-row="{ item }">
          <custom-btn
            v-if="item.status !== 'cancelled'"
            type="show"
            is-icon
            icon="mdi-printer-pos-outline"
            color="success"
            label="الانتقال لمركز الطباعة والمظاريف"
            class="me-1"
            :click="() => $emit('go-to-print', item)"
          />
          <custom-btn
            type="show"
            is-icon
            icon="mdi-radar"
            color="primary"
            label="متابعة حية"
            class="me-1"
            :click="() => $emit('open-live-monitor', item)"
          />
          <custom-btn
            v-if="!['accessible', 'completed', 'cancelled'].includes(item.status)"
            type="show"
            is-icon
            icon="mdi-lock-open-alert"
            color="warning"
            label="فك حجب فوري (طوارئ)"
            class="me-1"
            :click="() => $emit('prompt-force-unlock', item)"
          />
          <custom-btn
            v-if="!['completed', 'cancelled'].includes(item.status)"
            type="del"
            is-icon
            icon="mdi-close-circle-outline"
            color="error"
            label="إلغاء مهمة التوزيع"
            :click="() => $emit('prompt-cancel-dispatch', item)"
          />
        </template>
      </custom-data-table>
    </div>
  </div>
</template>

<script setup>
defineProps({
  institutionTypeFilterOptions: { type: Array, required: true },
  targetLevelFilterOptions: { type: Array, required: true },
  statusFilterOptions: { type: Array, required: true },
  filterInstitutionType: { type: [String, Object], default: null },
  filterTargetLevel: { type: [String, Object], default: null },
  filterStatus: { type: [String, Object], default: null },
  tableHeaders: { type: Array, required: true },
  tableItems: { type: Object, required: true },
  getData: { type: Function, required: true },
  loading: { type: Boolean, default: false },
  getInstTypeLabel: { type: Function, required: true },
  getLevelLabel: { type: Function, required: true },
  formatDateTime: { type: Function, required: true },
  getStatusColor: { type: Function, required: true },
  getStatusLabel: { type: Function, required: true },
})

defineEmits([
  'update:filterInstitutionType',
  'update:filterTargetLevel',
  'update:filterStatus',
  'apply-filters',
  'reset-filters',
  'open-new-wizard',
  'go-to-print',
  'open-live-monitor',
  'prompt-force-unlock',
  'prompt-cancel-dispatch',
])
</script>
