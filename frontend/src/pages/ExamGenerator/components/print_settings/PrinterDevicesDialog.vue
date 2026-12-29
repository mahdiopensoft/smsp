<template>
  <CustomDialog
    :model-value="modelValue"
    width="940"
    height="85vh"
    title="إدارة الطابعات الشبكية والمحلية المباشرة"
    subTitle="ربط طابعات المطبعة المركزية عبر الشبكة (TCP 9100 / IPP 631) أو طابور النظام للطباعة الفورية"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="px-5 py-3">
      <!-- Add / Edit Form Panel using Unified Core Components -->
      <v-form ref="printerFormRef" @submit.prevent="savePrinter">
        <filter-fields
          :label="editingId ? 'تعديل بيانات الطابعة المباشرة' : 'تعريف طابعة جديدة على الشبكة المحلية'"
          class="border-subtle pa-4 rounded-xl mb-4"
        >
          <v-row dense class="align-center">
            <custom-text-field v-model="form.name" cols="4" label="اسم الطابعة" placeholder="مثال: طابعة القاعة 1 — Ricoh Pro" icon="printer-outline" :required="true" hide-details="auto" />
            <auto-list v-model="form.connection_type" name="LocalTextOption" :objects="connectionOptions" cols="4" label="بروتوكول الاتصال" icon="lan-connect" :add="false" :clearable="false" :required="true" hide-details="auto" @update:model-value="onProtocolChange" />
            <auto-list v-model="form.default_track" name="LocalTextOption" :objects="trackOptions" cols="4" label="المسار المخصّص" icon="layers-outline" :add="false" :clearable="false" hide-details="auto" />

            <template v-if="form.connection_type !== 'os_spooler'">
              <custom-text-field v-model="form.host" cols="4" label="عنوان IP الطابعة على الشبكة" placeholder="مثال: 192.168.1.200" icon="ip-network-outline" :required="true" hide-details="auto" />
              <custom-text-field v-model="form.port" type="number" cols="2" label="المنفذ (Port)" icon="numeric" :required="true" hide-details="auto" />
              <custom-text-field v-if="form.connection_type === 'ipp'" v-model="form.ipp_resource_path" cols="3" label="مسار IPP" placeholder="/ipp/print" icon="link-variant" hide-details="auto" />
            </template>

            <template v-else>
              <auto-list v-model="form.os_printer_name" name="LocalTextOption" :objects="localPrinterSelectOptions" cols="6" label="الطابعة المعرّفة في نظام التشغيل" icon="printer-check" :add="false" :required="true" hide-details="auto" />
              <v-col cols="auto" class="py-2">
                <custom-btn type="refresh" label="اكتشاف طابعات النظام" :loading="discovering" :click="discoverLocal" />
              </v-col>
            </template>

            <auto-list v-model="form.duplex_mode" name="LocalTextOption" :objects="duplexOptions" cols="3" label="الطباعة على الوجهين" icon="book-open-page-variant-outline" :add="false" :clearable="false" hide-details="auto" />

            <custom-check-box v-if="form.connection_type === 'raw_9100'" v-model="form.enable_job_offset" cols="6" label="إزاحة رزمة كل مظروف في درج الخروج (Job Offset)" />
            <custom-check-box v-model="form.is_default" cols="3" label="طابعة افتراضية" />

            <v-col cols="12" class="d-flex align-center justify-end gap-2 mt-1">
              <custom-btn v-if="editingId" type="cancel" label="إلغاء التعديل" elevation="0" :click="resetForm" />
              <custom-btn :type="editingId ? 'update' : 'add'" :label="editingId ? 'حفظ التعديلات' : 'إضافة الطابعة'" :loading="saving" :click="savePrinter" />
            </v-col>
          </v-row>
        </filter-fields>
      </v-form>

      <!-- Registered Printers Table -->
      <div class="rounded-xl overflow-hidden border-subtle bg-surface">
        <custom-data-table
          :headers="headers"
          :items="tableItems"
          :getData="loadPrinters"
          :customLoading="loading"
          :editItem="editPrinter"
          delItem="api/exams/printers/"
          :canSelectDelete="false"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :showSelect="false"
          :hasInfo="false"
          :ExportToExcel="false"
          :actionList="(item) => getPrinterActionList(item)"
          class="bg-transparent"
        >
          <template #item-slot="{ item, key }">
            <template v-if="key === 'name'">
              <div class="py-1">
                <div class="font-weight-medium text-body-2">{{ item.name }}</div>
                <div class="text-caption text-medium-emphasis">{{ item.connection_type_display }}</div>
              </div>
            </template>

            <template v-else-if="key === 'endpoint'">
              <span class="font-mono text-body-2">
                {{ item.connection_type === 'os_spooler' ? item.os_printer_name : `${item.host}:${item.port}` }}
              </span>
            </template>

            <template v-else-if="key === 'default_track_display'">
              <v-chip label size="small" color="secondary" variant="tonal" class="font-weight-medium">
                {{ item.default_track_display }}
              </v-chip>
            </template>

            <template v-else-if="key === 'last_status'">
              <v-chip label size="small" :color="statusChipColor(item.last_status)" variant="tonal" class="font-weight-medium">
                {{ item.last_status_display || 'غير مفحوصة' }}
              </v-chip>
            </template>

            <template v-else-if="key === 'is_default'">
              <v-chip v-if="item.is_default" label size="small" color="success" variant="tonal" class="font-weight-medium">
                افتراضية
              </v-chip>
              <span v-else class="text-caption text-medium-emphasis">—</span>
            </template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <template #actions>
      <custom-btn type="cancel" label="إغلاق" elevation="0" :click="() => $emit('update:modelValue', false)" />
    </template>
  </CustomDialog>
</template>

<script setup>
import { ref, computed, watch, getCurrentInstance } from 'vue'
import { directPrintService } from '@/services/directPrintService'

const props = defineProps({ modelValue: { type: Boolean, default: false } })
const emit = defineEmits(['update:modelValue', 'printers-updated'])
const { proxy } = getCurrentInstance()

const printerFormRef = ref(null)
const loading = ref(false)
const saving = ref(false)
const discovering = ref(false)
const editingId = ref(null)
const printers = ref([])
const discoveredOsPrinters = ref([])

const defaultForm = () => ({
  name: '', connection_type: 'raw_9100', host: '', port: 9100,
  ipp_resource_path: '/ipp/print', os_printer_name: '', default_track: 'all',
  duplex_mode: 'simplex', use_pjl_headers: true, enable_job_offset: true,
  is_default: false, is_active: true,
})
const form = ref(defaultForm())

const connectionOptions = [
  { text: 'اتصال شبكي صناعي مباشر (TCP Raw / Port 9100)', value: 'raw_9100' },
  { text: 'بروتوكول الطباعة الشبكي (IPP / Port 631)', value: 'ipp' },
  { text: 'طابور طابعات نظام التشغيل المحلي', value: 'os_spooler' },
]
const trackOptions = [
  { text: 'جميع المسارات (أسئلة + OMR + أغلفة)', value: 'all' },
  { text: 'أوراق الأسئلة (A3 / A4)', value: 'questions' },
  { text: 'أوراق التظليل (OMR)', value: 'omr_sheets' },
  { text: 'أغلفة المظاريف الرسمية', value: 'envelope_covers' },
]
const duplexOptions = [
  { text: 'وجه واحد (Simplex)', value: 'simplex' },
  { text: 'وجهان — حافة طويلة', value: 'duplex_long' },
  { text: 'وجهان — حافة قصيرة (A3 مطوي)', value: 'duplex_short' },
]
const headers = [
  { title: 'الطابعة والبروتوكول', key: 'name', sortable: true },
  { title: 'العنوان / الطابور', key: 'endpoint', sortable: false },
  { title: 'التخصيص', key: 'default_track_display', align: 'center', sortable: false },
  { title: 'حالة الاتصال', key: 'last_status', align: 'center', sortable: false },
  { title: 'الافتراضية', key: 'is_default', align: 'center', sortable: false },
]

const localPrinterSelectOptions = computed(() =>
  discoveredOsPrinters.value.map((p) => ({
    text: p.is_virtual_prompt ? `${p.name} (افتراضية لحفظ ملف — غير صالحة للبث الصامت)` : `${p.name} (${p.port})`,
    value: p.name,
  }))
)
const tableItems = computed(() => ({
  results: printers.value,
  pagination: { count: printers.value.length, current_page: 1, num_pages: 1, page_size: Math.max(10, printers.value.length) },
}))

function notify(msg, type = 'success') {
  if (proxy?.$alert) proxy.$alert(type === 'error' ? 'errorData' : type, { message: msg })
}
function statusChipColor(st) {
  return { online: 'success', busy: 'warning', offline: 'error', error: 'error' }[st] || 'secondary'
}
function onProtocolChange(val) {
  if (val === 'raw_9100') form.value.port = 9100
  else if (val === 'ipp') form.value.port = 631
  else if (val === 'os_spooler' && !discoveredOsPrinters.value.length) discoverLocal()
}
function resetForm() {
  editingId.value = null
  form.value = defaultForm()
  printerFormRef.value?.resetValidation?.()
}
function editPrinter(item) {
  editingId.value = item.id
  form.value = { ...defaultForm(), ...item }
  if (item.connection_type === 'os_spooler' && !discoveredOsPrinters.value.length) discoverLocal()
}

async function loadPrinters() {
  loading.value = true
  try {
    const res = await directPrintService.getPrinters()
    printers.value = res?.results || []
    emit('printers-updated', printers.value)
  } catch (err) {
    notify(err?.response?.data?.message || 'تعذّر تحميل قائمة الطابعات.', 'error')
  } finally {
    loading.value = false
  }
  return tableItems.value
}

async function discoverLocal() {
  discovering.value = true
  try {
    const res = await directPrintService.discoverLocalPrinters()
    discoveredOsPrinters.value = res?.printers || []
    const firstReady = discoveredOsPrinters.value.find((p) => p.ready)
    if (firstReady && !form.value.os_printer_name) {
      form.value.os_printer_name = firstReady.name
      if (!form.value.name) form.value.name = firstReady.name
    }
  } catch (err) {
    notify('تعذّر اكتشاف طابعات النظام المحلية.', 'error')
  } finally {
    discovering.value = false
  }
}

async function savePrinter() {
  const validation = await printerFormRef.value?.validate?.()
  if (validation && validation.valid === false) return
  saving.value = true
  try {
    if (editingId.value) {
      await directPrintService.updatePrinter(editingId.value, form.value)
      notify('تم تحديث بيانات الطابعة بنجاح.')
    } else {
      await directPrintService.createPrinter(form.value)
      notify('تمت إضافة الطابعة المباشرة بنجاح.')
    }
    resetForm()
    await loadPrinters()
  } catch (err) {
    const d = err?.response?.data
    notify(d?.message || d?.name?.[0] || d?.host?.[0] || d?.os_printer_name?.[0] || 'تعذّر حفظ بيانات الطابعة.', 'error')
  } finally {
    saving.value = false
  }
}

async function makeDefault(item) {
  try {
    await directPrintService.setDefaultPrinter(item.id)
    await loadPrinters()
    notify(`تم تعيين «${item.name}» كطابعة افتراضية.`)
  } catch (err) {
    notify('تعذّر تعيين الطابعة الافتراضية.', 'error')
  }
}

async function testConnection(item) {
  try {
    const res = await directPrintService.testPrinterConnection(item.id)
    await loadPrinters()
    notify(res?.message || 'الطابعة متصلة وجاهزة.')
  } catch (err) {
    await loadPrinters()
    notify(err?.response?.data?.message || 'تعذّر الاتصال بالطابعة.', 'error')
  }
}

async function printTestPage(item) {
  try {
    const res = await directPrintService.printCalibrationPage(item.id)
    await loadPrinters()
    notify(res?.message || 'أُرسلت صفحة الاختبار بنجاح.')
  } catch (err) {
    await loadPrinters()
    notify(err?.response?.data?.message || 'فشل إرسال صفحة الاختبار للطابعة.', 'error')
  }
}

function getPrinterActionList(item) {
  const list = [
    { title_ar: 'فحص اتصال الطابعة', title_en: 'Test Connection', click: () => testConnection(item) },
    { title_ar: 'طباعة ورقة اختبار مباشرة', title_en: 'Print Test Page', click: () => printTestPage(item) },
  ]
  if (!item.is_default) {
    list.push({ title_ar: 'تعيين كطابعة افتراضية', title_en: 'Set Default', click: () => makeDefault(item) })
  }
  return list
}

watch(() => props.modelValue, (open) => {
  if (open) { resetForm(); loadPrinters() }
})
</script>

<style scoped>
.border-subtle { border: 1px solid rgba(var(--v-border-color), 0.16); }
.gap-2 { gap: 8px; }
</style>
