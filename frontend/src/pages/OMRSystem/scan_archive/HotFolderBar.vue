<template>
  <div class="rounded-lg border bg-grey-lighten-5 overflow-hidden">
    <!-- شريط مختصر غير مزعج للمستخدم العادي (مطوي افتراضياً) -->
    <div
      class="pa-3 d-flex align-center justify-space-between flex-wrap gap-2 cursor-pointer"
      @click="expanded = !expanded"
    >
      <div class="d-flex align-center flex-wrap gap-2 text-caption">
        <v-icon size="18" color="secondary">mdi-folder-sync-outline</v-icon>
        <span class="font-weight-medium text-body-2">خيار متقدم: السحب من مجلد الماسحة الشبكي (للمراكز الكبيرة فقط)</span>
        <v-chip size="x-small" :color="inboxCount > 0 ? 'primary' : 'secondary'" variant="tonal" label class="font-weight-medium font-mono">
          {{ inboxCount }} ملف بانتظار السحب
        </v-chip>
      </div>
      <div class="d-flex align-center gap-2">
        <span class="text-caption text-medium-emphasis">{{ expanded ? 'إخفاء الشرح' : 'كيف يعمل؟' }}</span>
        <v-icon size="18" class="text-medium-emphasis">{{ expanded ? 'mdi-chevron-up' : 'mdi-chevron-down' }}</v-icon>
      </div>
    </div>

    <!-- شرح عملي مبسّط من 3 خطوات عند الفتح -->
    <div v-if="expanded" class="pa-3 pt-2 border-t bg-surface">
      <div class="text-caption text-medium-emphasis mb-3">
        إذا كنت ترفع الملفات بيدك من الخطوة 3 بالأعلى <strong>لا تحتاج هذا القسم</strong>. يُستخدم فقط عند ربط ماسحة ضوئية تحفظ ملفاتها تلقائياً على السيرفر:
      </div>

      <v-row dense class="mb-3">
        <v-col cols="12" md="4">
          <div class="rounded border pa-2 h-100 text-caption">
            <div class="font-weight-bold text-primary mb-1">1. اضبط الماسحة مرة واحدة</div>
            <div>ضع هذا المجلد كوجهة حفظ في إعدادات الماسحة الضوئية:</div>
            <div class="d-flex align-center gap-1 mt-1" dir="ltr">
              <code class="px-1.5 py-0.5 rounded bg-grey-lighten-4 font-mono text-truncate" style="flex: 1;">
                {{ inboxDisplayPath }}
              </code>
              <v-btn icon size="x-small" variant="text" color="primary" title="نسخ المسار الكامل" @click.stop="copyInboxPath">
                <v-icon size="14">mdi-content-copy</v-icon>
              </v-btn>
            </div>
          </div>
        </v-col>
        <v-col cols="12" md="4">
          <div class="rounded border pa-2 h-100 text-caption">
            <div class="font-weight-bold text-primary mb-1">2. تأكد من وصول الملفات</div>
            <div>بعد سحب الرزمة على جهاز الماسحة، اضغط <strong>«تحديث»</strong> لترى عدد الملفات التي وصلت للمجلد.</div>
          </div>
        </v-col>
        <v-col cols="12" md="4">
          <div class="rounded border pa-2 h-100 text-caption">
            <div class="font-weight-bold text-primary mb-1">3. ابدأ الفرز والأرشفة</div>
            <div>اضغط <strong>«سحب المجلد الآن»</strong> ليقرأ النظام الـ QR ويفرز كل ورقة تلقائياً إلى مجلد مركزها ومظروفها.</div>
          </div>
        </v-col>
      </v-row>

      <div class="d-flex align-center justify-between flex-wrap gap-2">
        <v-btn prepend-icon="mdi-clipboard-text-outline" variant="outlined" color="primary" density="comfortable" @click="copyItGuide">
          نسخ تعليمات فني الشبكة (IT)
        </v-btn>
        <div class="d-flex align-center gap-2 ms-auto">
          <v-btn prepend-icon="mdi-refresh" variant="tonal" color="secondary" density="comfortable" :loading="loadingHf" @click="fetchHotfolder">
            تحديث
          </v-btn>
          <v-btn
            prepend-icon="mdi-play-circle-outline"
            variant="flat"
            color="primary"
            density="comfortable"
            :loading="sweepingHf"
            :disabled="!examId || inboxCount === 0"
            @click="sweepHotfolder"
          >
            سحب المجلد الآن
          </v-btn>
        </div>
      </div>

      <!-- مرجع فني سريع داخل النظام (لا حاجة للبحث خارج النظام) -->
      <div class="rounded border bg-grey-lighten-5 pa-2 mt-3 text-caption" dir="rtl">
        <div class="font-weight-bold mb-1">دليل سريع لفني الشبكة (إعداد مرة واحدة):</div>
        <div>• شارك المسار <code>{{ fullInboxPath }}</code> على الشبكة باسم <code>\\SERVER\omr_inbox</code> بصلاحية كتابة للماسحات.</div>
        <div>• اضبط الماسحة (<code>Scan to Folder</code>) بصيغة <code>PDF / JPG / TIFF</code> ودقة <code>220–300 DPI</code> (يقرأ المجلدات الفرعية تلقائياً إن وُجدت).</div>
        <div>• للتشغيل التلقائي كل 3 ثوانٍ: <code dir="ltr">python manage.py run_omr_hotfolder --exam-id {{ examId || 'ID' }} --interval 3</code></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  examId: { type: [Number, String], default: null },
  dpi: { type: Number, default: 220 },
})

const emit = defineEmits(['swept'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const expanded = ref(false)
const loadingHf = ref(false)
const sweepingHf = ref(false)
const hfStatus = ref(null)

const inboxCount = computed(() => Number(hfStatus.value?.counts?.inbox ?? hfStatus.value?.inbox_count ?? 0))
const fullInboxPath = computed(() => hfStatus.value?.inbox_dir || `${hfStatus.value?.watch_dir || 'backend/media/omr_hotfolder'}/inbox`)
const inboxDisplayPath = computed(() => 'omr_hotfolder/inbox/')

const copyInboxPath = async () => {
  try {
    await navigator.clipboard.writeText(fullInboxPath.value)
    showSnack('success', { title: 'تم النسخ', message: `تم نسخ المسار: ${fullInboxPath.value}` })
  } catch (err) {
    showAlert('errorData', { message: 'تعذر نسخ المسار تلقائياً.' })
  }
}

const copyItGuide = async () => {
  const guide = [
    'تعليمات ربط الماسحة الضوئية بنظام الأرشفة (إعداد مرة واحدة):',
    `1) شارك المجلد على السيرفر: ${fullInboxPath.value} باسم \\\\SERVER\\omr_inbox بصلاحية Write للماسحات.`,
    '2) اضبط الماسحة (Scan to Folder) بصيغة PDF أو JPG أو TIFF ودقة 220-300 DPI (النظام يقرأ المجلدات الفرعية تلقائياً).',
    `3) للتشغيل التلقائي كل 3 ثوانٍ: python manage.py run_omr_hotfolder --exam-id ${props.examId || 'ID'} --interval 3`,
  ].join('\n')
  try {
    await navigator.clipboard.writeText(guide)
    showSnack('success', { title: 'تم نسخ الدليل', message: 'يمكنك لصقه وإرساله مباشرة لفني الشبكة (IT).' })
  } catch (err) {
    showAlert('errorData', { message: 'تعذر نسخ التعليمات تلقائياً.' })
  }
}

const fetchHotfolder = async () => {
  loadingHf.value = true
  try {
    const resp = await api.get('/api/omr/hotfolder/status/')
    hfStatus.value = resp.data || null
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر قراءة حالة مجلد السحب.' })
  } finally {
    loadingHf.value = false
  }
}

const sweepHotfolder = async () => {
  if (!props.examId) return
  sweepingHf.value = true
  try {
    const resp = await api.post('/api/omr/hotfolder/scan-now/', {
      exam_id: Number(props.examId),
      mode: 'scan_only',
      dpi: props.dpi,
    })
    if (resp.data?.hotfolder) hfStatus.value = resp.data.hotfolder
    const sweep = resp.data?.sweep || {}
    showSnack('success', {
      title: 'تم فحص مجلد السحب',
      message: `ملفات موجودة: ${sweep.files_found ?? 0} — معالجة: ${(sweep.processed || []).length} — مكررة: ${(sweep.duplicates || []).length}`,
    })
    emit('swept', sweep)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر سحب مجلد Hot-Folder.' })
  } finally {
    sweepingHf.value = false
  }
}

onMounted(fetchHotfolder)
</script>
