<template>
  <!-- LIVE MONITOR DIALOG -->
  <custom-dialog
    :model-value="showLiveMonitorDialog"
    width="1050"
    height="auto"
    title="المتابعة الميدانية الحية للاستلام والطباعة"
    :subTitle="selectedMonitorDistribution ? `${selectedMonitorDistribution.title} | رمز الاختبار: ${selectedMonitorDistribution.exam_unique_code}` : ''"
    @update:model-value="$emit('update:showLiveMonitorDialog', $event)"
  >
    <div v-if="selectedMonitorDistribution" class="pa-2">
      <!-- Live KPI Counters -->
      <v-row v-if="liveMonitorData" class="mb-4" dense>
        <v-col cols="6" sm="4" md="2">
          <div class="pa-3 rounded-xl border-subtle text-center h-100">
            <div class="text-h5 font-weight-black text-primary">{{ liveMonitorData.kpis.total_schools }}</div>
            <div class="text-caption text-medium-emphasis font-weight-bold">إجمالي المدارس</div>
          </div>
        </v-col>
        <v-col cols="6" sm="4" md="3">
          <div class="pa-3 rounded-xl border-subtle text-center h-100">
            <div class="text-h5 font-weight-black text-success">{{ liveMonitorData.kpis.received_schools }}</div>
            <div class="text-caption text-success font-weight-bold">
              استلمت الحزمة ({{ liveMonitorData.kpis.received_percentage }}%)
            </div>
          </div>
        </v-col>
        <v-col cols="6" sm="4" md="2">
          <div class="pa-3 rounded-xl border-subtle text-center h-100">
            <div class="text-h5 font-weight-black text-warning">{{ liveMonitorData.kpis.accessible_schools }}</div>
            <div class="text-caption text-warning font-weight-bold">أتيحت للطباعة</div>
          </div>
        </v-col>
        <v-col cols="6" sm="6" md="3">
          <div class="pa-3 rounded-xl border-subtle text-center h-100">
            <div class="text-h5 font-weight-black text-info">{{ liveMonitorData.kpis.total_printed_sheets }}</div>
            <div class="text-caption text-info font-weight-bold">أوراق OMR مطبوعة</div>
          </div>
        </v-col>
        <v-col cols="12" sm="6" md="2">
          <div class="pa-3 rounded-xl border-subtle text-center h-100">
            <div class="text-h5 font-weight-black text-secondary">{{ liveMonitorData.kpis.total_attended_students || 0 }}</div>
            <div class="text-caption text-medium-emphasis font-weight-bold">الطلاب الحاضرين</div>
          </div>
        </v-col>
      </v-row>

      <!-- Live Monitor Toolbar -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3 pa-2 rounded-xl border-subtle">
        <div class="d-flex align-center gap-2 flex-grow-1" style="max-width: 320px;">
          <v-text-field
            :model-value="liveMonitorSearchQuery"
            density="compact"
            variant="outlined"
            placeholder="بحث بالمدرسة أو كود الفرع..."
            prepend-inner-icon="mdi-magnify"
            hide-details
            clearable
            @update:model-value="$emit('update:liveMonitorSearchQuery', $event)"
          />
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <v-btn-toggle
            :model-value="liveMonitorFilterStatus"
            mandatory
            density="compact"
            color="primary"
            variant="outlined"
            rounded="lg"
            @update:model-value="$emit('update:liveMonitorFilterStatus', $event)"
          >
            <v-btn value="all" size="small">الكل</v-btn>
            <v-btn value="received" size="small">المستلمة فقط</v-btn>
            <v-btn value="pending" size="small">بانتظار السحب</v-btn>
          </v-btn-toggle>

          <custom-btn
            type="show"
            :label="showSimulatorPanel ? 'إخفاء المحاكي' : 'محاكي تفاعل المدارس'"
            icon="mdi-flask-outline"
            color="primary"
            :variant="showSimulatorPanel ? 'flat' : 'tonal'"
            class="font-weight-bold rounded-lg"
            :click="() => $emit('update:showSimulatorPanel', !showSimulatorPanel)"
          />

          <custom-btn
            type="show"
            label="تصدير CSV"
            icon="mdi-file-delimited-outline"
            color="secondary"
            variant="tonal"
            class="font-weight-bold rounded-lg"
            :click="() => $emit('export-csv')"
          />
        </div>
      </div>

      <!-- School Interaction Simulator -->
      <v-expand-transition>
        <div v-if="showSimulatorPanel" class="pa-4 rounded-xl border-subtle mb-4">
          <div class="d-flex align-center justify-space-between mb-3">
            <div class="d-flex align-center gap-2 text-primary font-weight-bold">
              <v-icon>mdi-laptop-account</v-icon>
              <span>محاكي استجابة نظام المدرسة (SMS Client Simulator)</span>
            </div>
            <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-medium">
              أداة فحص التفاعل الميداني
            </v-chip>
          </div>

          <v-row dense class="align-center">
            <auto-list
              :model-value="simulatorForm.school_id"
              name="LocalSchoolOption"
              :objects="(liveMonitorData?.schools || []).map(s => ({ id: s.school, name: s.school_name_ar }))"
              cols="3"
              label="اختر المدرسة لمحاكاتها"
              placeholder="اختر المدرسة لمحاكاتها"
              :add="false"
              @update:model-value="updateSim('school_id', $event)"
            />
            <custom-text-field
              :model-value="simulatorForm.printed_booklets"
              label="كراسات الأسئلة"
              type="number"
              min="0"
              max="100000"
              cols="3"
              @update:model-value="updateSim('printed_booklets', Number($event) || 0)"
            />
            <custom-text-field
              :model-value="simulatorForm.printed_sheets"
              label="أوراق OMR"
              type="number"
              min="0"
              max="100000"
              cols="3"
              @update:model-value="updateSim('printed_sheets', Number($event) || 0)"
            />
            <custom-text-field
              :model-value="simulatorForm.attended_students"
              label="الطلاب الحاضرين"
              type="number"
              min="0"
              max="100000"
              cols="3"
              @update:model-value="updateSim('attended_students', Number($event) || 0)"
            />
            <v-col cols="auto" class="d-flex align-center mb-6">
              <custom-btn
                type="save"
                label="تنفيذ المحاكاة"
                color="primary"
                class="font-weight-bold px-5"
                :loading="simulating"
                :disabled="!simulatorForm.school_id"
                :click="() => $emit('run-simulator')"
              />
            </v-col>
          </v-row>

          <v-alert
            v-if="simulatorResult"
            type="success"
            variant="tonal"
            class="mt-3 rounded-xl"
            closable
            @click:close="$emit('clear-simulator-result')"
          >
            <div class="font-weight-bold">{{ simulatorResult.message }}</div>
          </v-alert>
        </div>
      </v-expand-transition>

      <!-- Schools Live DataTable -->
      <div class="rounded-xl overflow-hidden border-subtle mt-2">
        <custom-data-table
          :headers="liveMonitorHeaders"
          :items="liveMonitorSchoolsTableItems"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :showSelect="false"
          :actions="false"
          class="bg-transparent"
        >
          <template #item-slot="{ item, key }">
            <template v-if="key === 'school_name_ar'">
              <div class="font-weight-bold py-1">{{ item.school_name_ar }}</div>
            </template>
            <template v-else-if="key === 'school_branch_no'">
              <span class="font-weight-medium font-mono text-body-2">{{ item.school_branch_no }}</span>
            </template>
            <template v-else-if="key === 'governorate_name'">
              <span>{{ item.governorate_name }}</span>
            </template>
            <template v-else-if="key === 'is_received'">
              <v-chip size="x-small" :color="item.is_received ? 'success' : 'warning'" variant="tonal" class="font-weight-medium">
                {{ item.is_received ? 'تم الاستلام' : 'بانتظار السحب' }}
              </v-chip>
            </template>
            <template v-else-if="key === 'received_at'">
              <span class="text-caption">{{ item.received_at ? formatDateTime(item.received_at) : '-' }}</span>
            </template>
            <template v-else-if="key === 'printed_booklets_count'">
              <span class="text-body-2 font-mono">{{ item.printed_booklets_count || 0 }} كراسة</span>
            </template>
            <template v-else-if="key === 'printed_sheets_count'">
              <span class="text-body-2 font-mono">{{ item.printed_sheets_count || 0 }} ورقة</span>
            </template>
            <template v-else-if="key === 'students_attended_count'">
              <span class="text-body-2 font-mono">{{ item.students_attended_count || 0 }} طالب</span>
            </template>
            <template v-else-if="key === 'results_synced_back'">
              <span class="text-caption font-weight-bold" :class="item.results_synced_back ? 'text-success' : 'text-medium-emphasis'">
                {{ item.results_synced_back ? 'متزامن' : '—' }}
              </span>
            </template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <template #actions>
      <custom-btn
        type="refresh"
        label="تحديث الحالة"
        color="primary"
        variant="tonal"
        class="font-weight-bold"
        :click="() => $emit('refresh-live-monitor')"
      />
      <custom-btn
        type="cancel"
        label="إغلاق"
        elevation="0"
        :click="() => $emit('update:showLiveMonitorDialog', false)"
      />
    </template>
  </custom-dialog>

  <!-- CONFIRM FORCE UNLOCK DIALOG -->
  <custom-dialog
    :model-value="showForceUnlockDialog"
    width="550"
    height="auto"
    title="تأكيد فك الحجب الفوري (حالة طوارئ)"
    subTitle="إتاحة نص الأسئلة للطباعة في المدارس قبل الموعد المجدول"
    @update:model-value="$emit('update:showForceUnlockDialog', $event)"
  >
    <div class="pa-4">
      <v-alert type="warning" variant="tonal" class="rounded-xl mb-4">
        هل أنت متأكد من رغبتك في فك حجب أسئلة هذا الاختبار فوراً؟ سيتم تمكين لجان الكنترول بجميع المؤسسات المستهدفة من سحب الأسئلة والبدء في طباعتها فوراً.
      </v-alert>
      <div v-if="distributionToUnlock" class="pa-3 rounded-xl border-subtle text-caption">
        <div><strong>المهمة:</strong> {{ distributionToUnlock.title }}</div>
        <div><strong>رمز الاختبار:</strong> {{ distributionToUnlock.exam_unique_code }}</div>
      </div>
    </div>
    <template #actions>
      <custom-btn
        type="cancel"
        elevation="0"
        :click="() => $emit('update:showForceUnlockDialog', false)"
      />
      <custom-btn
        type="save"
        label="تأكيد فك الحجب الآن"
        color="warning"
        class="font-weight-bold px-5"
        :loading="unlocking"
        :click="() => $emit('confirm-force-unlock')"
      />
    </template>
  </custom-dialog>

  <!-- CONFIRM CANCEL DISTRIBUTION DIALOG -->
  <custom-dialog
    :model-value="showCancelDialog"
    width="550"
    height="auto"
    title="تأكيد إلغاء مهمة التوزيع"
    subTitle="حجب الاختبار ومنع المدارس من استلام الحزمة"
    @update:model-value="$emit('update:showCancelDialog', $event)"
  >
    <div class="pa-4">
      <v-alert type="error" variant="tonal" class="rounded-xl mb-4">
        سيؤدي إلغاء مهمة التوزيع إلى حجب الأسئلة ومنع كافة الأنظمة الطرفية من سحبها أو استكمال الاختبار.
      </v-alert>
      <v-textarea
        :model-value="cancelReason"
        label="سبب الإلغاء (اختياري)"
        placeholder="اكتب سبب إلغاء مهمة التوزيع..."
        variant="outlined"
        density="compact"
        rows="2"
        :maxlength="500"
        :counter="500"
        :rules="[$max_length(500)]"
        hide-details="auto"
        @update:model-value="$emit('update:cancelReason', $event)"
      />
    </div>
    <template #actions>
      <custom-btn
        type="cancel"
        label="تراجع"
        elevation="0"
        :click="() => $emit('update:showCancelDialog', false)"
      />
      <custom-btn
        type="del"
        label="تأكيد الإلغاء"
        color="error"
        class="font-weight-bold px-5"
        :loading="cancelling"
        :click="() => $emit('confirm-cancel')"
      />
    </template>
  </custom-dialog>
</template>

<script setup>
defineProps({
  showLiveMonitorDialog: { type: Boolean, default: false },
  selectedMonitorDistribution: { type: Object, default: null },
  liveMonitorData: { type: Object, default: null },
  liveMonitorSearchQuery: { type: String, default: '' },
  liveMonitorFilterStatus: { type: String, default: 'all' },
  showSimulatorPanel: { type: Boolean, default: false },
  simulatorForm: { type: Object, required: true },
  simulatorResult: { type: Object, default: null },
  simulating: { type: Boolean, default: false },
  liveMonitorHeaders: { type: Array, required: true },
  liveMonitorSchoolsTableItems: { type: Object, required: true },
  showForceUnlockDialog: { type: Boolean, default: false },
  distributionToUnlock: { type: Object, default: null },
  unlocking: { type: Boolean, default: false },
  showCancelDialog: { type: Boolean, default: false },
  distributionToCancel: { type: Object, default: null },
  cancelReason: { type: String, default: '' },
  cancelling: { type: Boolean, default: false },
  formatDateTime: { type: Function, required: true },
})

const emit = defineEmits([
  'update:showLiveMonitorDialog',
  'update:liveMonitorSearchQuery',
  'update:liveMonitorFilterStatus',
  'update:showSimulatorPanel',
  'update-simulator-field',
  'clear-simulator-result',
  'run-simulator',
  'export-csv',
  'refresh-live-monitor',
  'update:showForceUnlockDialog',
  'confirm-force-unlock',
  'update:showCancelDialog',
  'update:cancelReason',
  'confirm-cancel',
])

function updateSim(key, value) {
  emit('update-simulator-field', { key, value })
}
</script>
