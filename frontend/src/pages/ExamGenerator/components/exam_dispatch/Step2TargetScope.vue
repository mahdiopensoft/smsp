<template>
  <div class="section-group-card pa-6 rounded-2xl">
    <!-- Unified Flat Official Header (matching Step2SpecificationsMatrix) -->
    <div class="matrix-subtab-header">
      <div class="d-flex align-center gap-3">
        <v-avatar size="40" color="primary" variant="tonal" class="rounded-xl">
          <v-icon size="22">mdi-domain</v-icon>
        </v-avatar>
        <div>
          <div class="d-flex align-center gap-2 flex-wrap">
            <h4 class="text-subtitle-1 font-weight-black mb-0 text-high-emphasis">
              {{ isSchoolTarget ? '2. نطاق المدارس المستهدفة فعلياً' : '2. نطاق المؤسسات والفروع المستهدفة فعلياً' }}
            </h4>
            <v-chip size="x-small" color="primary" variant="tonal" label class="font-weight-medium">
              {{ getPreDeterminedScopeTitle(selectedExam) }}
            </v-chip>
          </div>
          <span class="text-caption text-medium-emphasis d-block mt-0.5">
            الاختبار المحدد: <strong>{{ selectedExam?.title || '—' }}</strong>
            <template v-if="selectedExam?.subject_name"> • {{ selectedExam.subject_name }}</template>
          </span>
        </div>
      </div>

      <div
        class="hero-total-badge d-flex align-center gap-2 px-3 py-1.5 rounded-lg"
        :class="totalResolvedSchoolsCount > 0 ? 'badge-success' : 'badge-warning'"
      >
        <div>
          <div class="text-caption font-weight-bold opacity-80">المؤسسات المحصورة</div>
          <div class="font-weight-black text-subtitle-1 font-mono leading-none">
            {{ totalResolvedSchoolsCount }} {{ isSchoolTarget ? 'مدرسة' : 'مؤسسة' }}
          </div>
        </div>
        <v-icon size="20">
          {{ totalResolvedSchoolsCount > 0 ? 'mdi-check-decagram' : 'mdi-alert-circle-outline' }}
        </v-icon>
      </div>
    </div>

    <!-- Standard Core FilterFields Bar -->
    <filter-fields label="خيارات تصفية المؤسسات والمدارس المستهدفة" class="border-subtle pa-4 rounded-xl mb-4">
      <v-row dense class="align-center">
        <auto-list
          :model-value="step2FilterGovernorate"
          name="Governorate"
          :objects="governoratesList"
          cols="3"
          label="المحافظة"
          placeholder="كل المحافظات"
          :add="false"
          @update:model-value="onGovChange"
        />

        <auto-list
          v-if="isSchoolTarget"
          :model-value="step2FilterDirectorate"
          name="Directorate"
          :objects="directoratesList"
          cols="3"
          label="المديرية"
          placeholder="كل المديريات"
          :add="false"
          @update:model-value="$emit('update:step2FilterDirectorate', $event)"
        />

        <v-col cols="auto" class="d-flex align-center gap-2 mb-6">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold px-5"
            :loading="loadingSchools"
            :click="() => $emit('filter')"
          />
          <custom-btn
            icon="filter-off"
            label="الغاء فلترة"
            color="error"
            variant="tonal"
            class="font-weight-bold"
            :click="() => $emit('reset')"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- Targeted Schools Table -->
    <div class="rounded-xl overflow-hidden border-subtle">
      <custom-data-table
        :headers="schoolTableHeaders"
        :items="resolvedSchoolsTableItems"
        :getData="getResolvedSchoolsData"
        :customLoading="loadingSchools"
        class="bg-transparent"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :showSelect="false"
        :editItem="false"
        :actions="false"
      >
        <template #item-slot="{ item, key }">
          <template v-if="key === 'name_ar'">
            <span class="font-weight-bold">{{ item.name_ar }}</span>
          </template>

          <template v-else-if="key === 'branch_no'">
            <span class="font-weight-medium font-mono text-body-2">{{ item.branch_no }}</span>
          </template>

          <template v-else-if="key === 'governorate'">
            <span class="text-body-2">{{ item.governorate }}</span>
          </template>

          <template v-else-if="key === 'directorate'">
            <span class="text-body-2 text-medium-emphasis">{{ item.directorate }}</span>
          </template>

          <template v-else-if="key === 'status'">
            <v-chip size="x-small" color="success" variant="tonal" class="font-weight-medium">
              جاهزة للاستلام
            </v-chip>
          </template>
        </template>
      </custom-data-table>
    </div>
  </div>
</template>

<script setup>
defineProps({
  selectedExam: { type: Object, default: null },
  isSchoolTarget: { type: Boolean, default: true },
  totalResolvedSchoolsCount: { type: Number, default: 0 },
  governoratesList: { type: Array, required: true },
  directoratesList: { type: Array, required: true },
  step2FilterGovernorate: { type: [Number, String, Object], default: null },
  step2FilterDirectorate: { type: [Number, String, Object], default: null },
  schoolTableHeaders: { type: Array, required: true },
  resolvedSchoolsTableItems: { type: Object, required: true },
  getResolvedSchoolsData: { type: Function, required: true },
  loadingSchools: { type: Boolean, default: false },
  getPreDeterminedScopeTitle: { type: Function, required: true },
})

const emit = defineEmits([
  'update:step2FilterGovernorate',
  'update:step2FilterDirectorate',
  'filter',
  'reset',
])

function onGovChange(val) {
  emit('update:step2FilterGovernorate', val)
  emit('update:step2FilterDirectorate', null)
}
</script>
