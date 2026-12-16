<template>
  <div class="omr-scoring-policy-view pa-3 pa-md-6" dir="rtl">
    <!-- تنبيه الحالة (حفظ / خطأ) -->
    <v-alert
      v-if="feedback.text"
      :type="feedback.type"
      variant="tonal"
      closable
      class="mb-4 rounded-xl"
      @click:close="feedback.text = ''"
    >
      {{ feedback.text }}
    </v-alert>

    <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-4 rounded" />

    <!-- ══════════════════════════════════════════════════════════════════ -->
    <!-- 0. وحدة عتاد الذكاء الاصطناعي (التبديل الحي بين GPU و CPU)         -->
    <!-- ══════════════════════════════════════════════════════════════════ -->
    <filter-fields
      label="عتاد تشغيل الذكاء الاصطناعي (كرت الشاشة GPU / المعالج CPU)"
      class="main-card border-0 pa-5 rounded-2xl mb-5"
    >
      <div class="d-flex flex-wrap align-center justify-space-between" style="gap: 12px;">
        <div class="d-flex flex-wrap align-center" style="gap: 8px;">
          <v-chip
            :color="aiHardware.is_gpu ? 'success' : 'info'"
            variant="flat"
            size="small"
            class="font-weight-bold"
          >
            <v-icon start size="16">{{ aiHardware.is_gpu ? 'mdi-expansion-card' : 'mdi-cpu-64-bit' }}</v-icon>
            {{ aiHardware.is_gpu ? `يعمل على كرت الشاشة (${aiHardware.gpu_name || 'CUDA GPU'})` : `يعمل على المعالج المركزي (CPU — ${aiHardware.cpu_threads} خيوط)` }}
          </v-chip>

          <v-chip variant="tonal" size="small" color="primary">
            YOLO: {{ aiHardware.yolo_device }}
          </v-chip>
          <v-chip variant="tonal" size="small" color="secondary">
            CNN: {{ aiHardware.cnn_device }}
          </v-chip>
          <v-chip v-if="aiHardware.cuda_available" variant="outlined" size="small" color="grey-darken-2">
            VRAM: {{ aiHardware.gpu_vram_used_mb }} / {{ aiHardware.gpu_vram_total_mb }} MB
          </v-chip>
        </div>

        <div class="d-flex flex-wrap align-center" style="gap: 8px;">
          <v-btn
            size="small"
            :color="aiHardware.is_gpu ? 'success' : 'grey-darken-1'"
            :variant="aiHardware.is_gpu ? 'flat' : 'outlined'"
            :disabled="!aiHardware.cuda_available || switchingDevice"
            :loading="switchingDevice && pendingDevice === 'gpu'"
            prepend-icon="mdi-expansion-card"
            @click="switchAiDevice('gpu')"
          >
            تشغيل على كرت الشاشة (GPU)
          </v-btn>
          <v-btn
            size="small"
            :color="!aiHardware.is_gpu ? 'primary' : 'grey-darken-1'"
            :variant="!aiHardware.is_gpu ? 'flat' : 'outlined'"
            :disabled="switchingDevice"
            :loading="switchingDevice && pendingDevice === 'cpu'"
            prepend-icon="mdi-cpu-64-bit"
            @click="switchAiDevice('cpu')"
          >
            تشغيل على المعالج (CPU)
          </v-btn>
          <v-btn
            size="small"
            variant="tonal"
            color="secondary"
            :disabled="switchingDevice"
            :loading="switchingDevice && pendingDevice === 'auto'"
            prepend-icon="mdi-auto-fix"
            @click="switchAiDevice('auto')"
          >
            تلقائي
          </v-btn>
        </div>
      </div>
    </filter-fields>

    <!-- ══════════════════════════════════════════════════════════════════ -->
    <!-- 1. نطاق تطبيق سياسات التصحيح والقوالب الجاهزة                      -->
    <!-- ══════════════════════════════════════════════════════════════════ -->
    <filter-fields
      label="1. نطاق تطبيق سياسات التصحيح واحتساب الدرجات"
      class="main-card border-0 pa-5 rounded-2xl mb-5"
    >
      <v-row dense class="align-center">
        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="scope"
            name="LocalTextOption"
            :objects="scopeOptions"
            cols="12"
            label="نطاق التطبيق"
            icon="layers-triple-outline"
            :add="false"
            :clearable="false"
            @update:model-value="onScopeChange"
          />
        </v-col>

        <v-col v-if="scope === 'template'" cols="12" sm="6" md="4">
          <auto-list
            v-model="selectedTemplateId"
            name="LocalNameOption"
            :objects="templates"
            cols="12"
            label="القالب المستهدف"
            icon="file-document-outline"
            :add="false"
            :clearable="false"
            @update:model-value="loadPolicy"
          />
        </v-col>

        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="selectedPreset"
            name="LocalTextOption"
            :objects="presetOptions"
            cols="12"
            label="قالب سياسة جاهز"
            icon="shield-check-outline"
            :add="false"
            :clearable="false"
            @update:model-value="applyPreset"
          />
        </v-col>

        <v-col cols="12" md="auto" class="d-flex align-center gap-2 ms-auto py-2">
          <custom-btn
            type="show"
            label="العودة للتصحيح الآلي"
            icon="mdi-arrow-right"
            color="secondary"
            variant="tonal"
            :click="goBackToScanner"
          />
          <custom-btn
            type="show"
            label="حفظ واعتماد السياسات"
            icon="mdi-content-save-check-outline"
            color="primary"
            :loading="saving"
            :click="savePolicy"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- ══════════════════════════════════════════════════════════════════ -->
    <!-- 2. قواعد التظليل المزدوج، النصفي، الشطب، والمسح                    -->
    <!-- ══════════════════════════════════════════════════════════════════ -->
    <filter-fields
      label="2. قواعد التصحيح والتعامل مع حالات التظليل"
      class="main-card border-0 pa-5 rounded-2xl mb-5"
    >
      <v-row dense>
        <!-- مزدوج: صح + خطأ -->
        <v-col cols="12" md="6">
          <auto-list
            v-model="policy.multi_one_correct_policy"
            name="LocalTextOption"
            :objects="multiOneCorrectOptions"
            cols="12"
            label="تظليل دائرتين وإحداهما صحيحة (صح + خطأ)"
            icon="checkbox-multiple-marked-outline"
            :add="false"
            :clearable="false"
          />
        </v-col>

        <!-- مزدوج: خطأ + خطأ -->
        <v-col cols="12" md="6">
          <auto-list
            v-model="policy.multi_both_wrong_policy"
            name="LocalTextOption"
            :objects="multiBothWrongOptions"
            cols="12"
            label="تظليل دائرتين وكلاهما خطأ (مثل س39)"
            icon="close-circle-outline"
            :add="false"
            :clearable="false"
          />
        </v-col>

        <!-- الشطب بالقلم -->
        <v-col cols="12" md="6">
          <auto-list
            v-model="policy.crossed_choice_policy"
            name="LocalTextOption"
            :objects="crossedOptions"
            cols="12"
            label="شطب خيار بالقلم (×) وتظليل خيار بديل"
            icon="close-box-outline"
            :add="false"
            :clearable="false"
          />
        </v-col>

        <!-- المسح بالممحاة -->
        <v-col cols="12" md="6">
          <auto-list
            v-model="policy.erased_choice_policy"
            name="LocalTextOption"
            :objects="erasedOptions"
            cols="12"
            label="أثر المسح بالممحاة وتظليل بديل (مثل س33)"
            icon="eraser"
            :add="false"
            :clearable="false"
          />
        </v-col>

        <!-- التظليل الباهت المنفرد -->
        <v-col cols="12" md="6">
          <auto-list
            v-model="policy.half_filled_policy"
            name="LocalTextOption"
            :objects="halfFilledOptions"
            cols="12"
            label="التظليل الباهت أو النصفي المنفرد (دائرة واحدة)"
            icon="circle-half-full"
            :add="false"
            :clearable="false"
          />
        </v-col>

        <!-- الدرجات السالبة -->
        <v-col cols="12" md="6">
          <auto-list
            v-model="policy.wrong_answer_penalty"
            name="LocalTextOption"
            :objects="penaltyOptions"
            cols="12"
            label="خصم الإجابة الخاطئة (الدرجات السالبة)"
            icon="minus-circle-outline"
            :add="false"
            :clearable="false"
          />
        </v-col>

        <!-- سقف الخصم السالب -->
        <v-col v-if="Number(policy.wrong_answer_penalty) > 0" cols="12" md="6">
          <auto-list
            v-model="policy.score_floor_mode"
            name="LocalTextOption"
            :objects="floorOptions"
            cols="12"
            label="سقف الخصم السالب"
            icon="shield-outline"
            :add="false"
            :clearable="false"
          />
        </v-col>
      </v-row>

      <v-divider class="my-4" />

      <!-- خيارات التظليل النصفي + الكامل والمراجعة الذكية -->
      <v-row dense class="align-center">
        <v-col cols="12" md="6">
          <div class="d-flex align-center justify-space-between pa-3 rounded-xl border">
            <div class="pe-3">
              <div class="text-body-2 font-weight-bold">
                اعتماد الدائرة الأغمق تلقائياً عند التظليل النصفي + الكامل (مثل س30)
              </div>
              <div class="text-caption text-medium-emphasis mt-1">
                عند التفعيل: تُعتمد الدائرة الكاملة تلقائياً إذا زاد امتلاؤها عن النصفية بالفارق المحدد؛ وإلا يُحال السؤال للتدقيق.
              </div>
            </div>
            <v-switch
              v-model="policy.dominant_fill_enabled"
              color="primary"
              hide-details
              density="compact"
            />
          </div>
        </v-col>

        <v-col v-if="policy.dominant_fill_enabled" cols="12" md="6">
          <auto-list
            v-model="policy.dominant_fill_delta"
            name="LocalTextOption"
            :objects="deltaOptions"
            cols="12"
            label="أقل فارق امتلاء لاعتماد الدائرة الأغمق"
            icon="percent-outline"
            :add="false"
            :clearable="false"
          />
        </v-col>

        <v-col cols="12" md="6">
          <div class="d-flex align-center justify-space-between pa-3 rounded-xl border">
            <div class="pe-3">
              <div class="text-body-2 font-weight-bold">
                المراجعة الذكية (توفير وقت لجان الكنترول)
              </div>
              <div class="text-caption text-medium-emphasis mt-1">
                تخطي المراجعة البشرية تلقائياً للأسئلة المزدوجة التي كلا خياريها خاطئان لأن درجتها صفر حتماً.
              </div>
            </div>
            <v-switch
              v-model="policy.smart_review_skip_both_wrong"
              color="primary"
              hide-details
              density="compact"
            />
          </div>
        </v-col>
      </v-row>
    </filter-fields>

    <!-- ══════════════════════════════════════════════════════════════════ -->
    <!-- 3. معاينة القرار التلقائي على حالات واقعية (سؤال من درجتين)        -->
    <!-- ══════════════════════════════════════════════════════════════════ -->
    <filter-fields
      label="3. معاينة فورية لقرار المحرك وفق السياسة المختارة (مثال: سؤال من درجتين)"
      class="main-card border-0 pa-5 rounded-2xl"
    >
      <v-table density="comfortable" class="bg-transparent">
        <thead>
          <tr>
            <th class="text-right font-weight-bold">الحالة العملية على ورقة الطالب</th>
            <th class="text-center font-weight-bold">الدرجة والنتيجة</th>
            <th class="text-center font-weight-bold">مسار المراجعة في الكنترول</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="sim in simulatedCases" :key="sim.id">
            <td class="py-3">
              <div class="text-body-2 font-weight-bold">{{ sim.title }}</div>
              <div class="text-caption text-medium-emphasis">{{ sim.desc }}</div>
            </td>
            <td class="text-center">
              <v-chip :color="sim.color" size="small" variant="tonal" class="font-weight-bold">
                {{ sim.result }}
              </v-chip>
            </td>
            <td class="text-center">
              <v-chip
                :color="sim.review ? 'warning' : 'secondary'"
                size="small"
                variant="tonal"
                class="font-weight-bold"
              >
                {{ sim.review ? 'يُرفع للمراجعة البشرية' : 'حسم تلقائي مباشر' }}
              </v-chip>
            </td>
          </tr>
        </tbody>
      </v-table>
    </filter-fields>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/services/omr/client.js'

const router = useRouter()
const loading = ref(false)
const saving = ref(false)
const switchingDevice = ref(false)
const pendingDevice = ref('')
const aiHardware = reactive({
  active_device: 'auto',
  requested_mode: 'auto',
  is_gpu: false,
  cuda_available: false,
  gpu_name: '',
  gpu_vram_used_mb: 0,
  gpu_vram_total_mb: 0,
  yolo_device: '—',
  cnn_device: '—',
  cpu_threads: 1,
})

const loadAiDeviceStatus = async () => {
  try {
    const { data } = await api.get('/api/omr/ai-device/')
    if (data?.hardware) Object.assign(aiHardware, data.hardware)
  } catch {
    // non-blocking
  }
}

const switchAiDevice = async (mode: 'gpu' | 'cpu' | 'auto') => {
  switchingDevice.value = true
  pendingDevice.value = mode
  try {
    const { data } = await api.post('/api/omr/ai-device/', { device: mode })
    if (data?.hardware) Object.assign(aiHardware, data.hardware)
    feedback.type = 'success'
    feedback.text = data?.message || 'تم تبديل معالج الذكاء الاصطناعي بنجاح.'
  } catch (err: any) {
    feedback.type = 'error'
    feedback.text = err?.response?.data?.error || 'تعذر تبديل معالج الذكاء الاصطناعي.'
  } finally {
    switchingDevice.value = false
    pendingDevice.value = ''
  }
}
const scope = ref<'global' | 'template'>('global')
const selectedTemplateId = ref<number | null>(null)
const selectedPreset = ref<string>('custom')
const templates = ref<Array<{ id: number; name: string; has_override: boolean }>>([])
const feedback = reactive<{ type: 'success' | 'error' | 'info'; text: string }>({
  type: 'success',
  text: '',
})

const scopeOptions = [
  { value: 'global', text: 'عام على جميع الاختبارات والقوالب' },
  { value: 'template', text: 'تخصيص لقالب محدد' },
]

const presetOptions = [
  { value: 'custom', text: 'إعداد مخصص (الحالي)' },
  { value: 'ministry', text: 'اللائحة الوزارية القياسية (موصى به)' },
  { value: 'strict_review', text: 'التدقيق البشري الكامل لجميع الحالات' },
  { value: 'lenient', text: 'السياسة المرنة (مراعاة الطالب)' },
]

const multiOneCorrectOptions = [
  { value: 'ZERO', text: 'صفر — إلغاء السؤال (اللائحة الوزارية القياسية)' },
  { value: 'PARTIAL_50', text: 'نصف الدرجة (50%) مع إشارة للمراجعة' },
  { value: 'FULL', text: 'الدرجة الكاملة (100%) تلقائياً' },
  { value: 'FLAG_REVIEW', text: 'تجميد الدرجة وإحالته للمراجعة البشرية' },
  { value: 'SPLIT_PENALTY', text: 'الدرجة مع خصم عقوبة الخطأ' },
]

const multiBothWrongOptions = [
  { value: 'ZERO', text: 'صفر تلقائياً بدون خصم إضافي (موصى به)' },
  { value: 'FLAG_REVIEW', text: 'صفر مع تحويل للتدقيق البشري' },
  { value: 'APPLY_PENALTY', text: 'صفر مع تطبيق خصم الخطأ العادي' },
  { value: 'DOUBLE_PENALTY', text: 'خصم مضاعف (عقوبة التخمين)' },
]

const crossedOptions = [
  { value: 'ACCEPT_FILLED', text: 'اعتماد الدائرة المظللة وتجاهل المشطوبة تلقائياً' },
  { value: 'FLAG_REVIEW', text: 'إحالة السؤال للتدقيق البشري' },
  { value: 'DISQUALIFY', text: 'إلغاء وتصفير السؤال (يُمنع الشطب)' },
]

const erasedOptions = [
  { value: 'ACCEPT_FILLED', text: 'اعتماد الإجابة الجديدة وتجاهل أثر المسح الخفيف' },
  { value: 'FLAG_REVIEW', text: 'إحالة للمراجعة إذا كان أثر المسح غامقاً' },
]

const halfFilledOptions = [
  { value: 'FLAG_REVIEW', text: 'إحالة للتدقيق البشري (موصى به)' },
  { value: 'ACCEPT_HALF', text: 'اعتمادها تلقائياً كإجابة' },
  { value: 'REJECT_EMPTY', text: 'اعتبارها فارغة (صفر)' },
]

const penaltyOptions = [
  { value: 0, text: 'بدون خصم سالب (0%)' },
  { value: 0.25, text: 'خصم ربع درجة (25%)' },
  { value: 0.33, text: 'خصم ثلث درجة (33%)' },
  { value: 0.5, text: 'خصم نصف درجة (50%)' },
]

const floorOptions = [
  { value: 'ALLOW_NEGATIVE', text: 'يُخصم من المجموع الكلي للطالب' },
  { value: 'PER_QUESTION_ZERO', text: 'لا يقل السؤال عن صفر' },
]

const deltaOptions = [
  { value: 0.15, text: 'فارق 15% فأكثر' },
  { value: 0.2, text: 'فارق 20% فأكثر (موصى به)' },
  { value: 0.25, text: 'فارق 25% فأكثر' },
  { value: 0.3, text: 'فارق 30% فأكثر' },
  { value: 0.35, text: 'فارق 35% فأكثر' },
]

const policy = reactive({
  multi_one_correct_policy: 'ZERO',
  multi_both_wrong_policy: 'ZERO',
  crossed_choice_policy: 'ACCEPT_FILLED',
  erased_choice_policy: 'ACCEPT_FILLED',
  half_filled_policy: 'FLAG_REVIEW',
  dominant_fill_enabled: false,
  dominant_fill_delta: 0.2,
  smart_review_skip_both_wrong: true,
  wrong_answer_penalty: 0,
  blank_answer_penalty: 0,
  score_floor_mode: 'ALLOW_NEGATIVE',
})

const applyPolicyData = (p: Record<string, any>) => {
  if (!p) return
  policy.multi_one_correct_policy = p.multi_one_correct_policy || p.multi_choice_policy || 'ZERO'
  policy.multi_both_wrong_policy = p.multi_both_wrong_policy || 'ZERO'
  policy.crossed_choice_policy = p.crossed_choice_policy || 'ACCEPT_FILLED'
  policy.erased_choice_policy = p.erased_choice_policy || 'ACCEPT_FILLED'
  policy.half_filled_policy = p.half_filled_policy || 'FLAG_REVIEW'
  policy.dominant_fill_enabled = Boolean(p.dominant_fill_enabled)
  policy.dominant_fill_delta = Number(p.dominant_fill_delta ?? 0.2)
  policy.smart_review_skip_both_wrong = p.smart_review_skip_both_wrong !== false
  policy.wrong_answer_penalty = Number(p.wrong_answer_penalty ?? 0)
  policy.blank_answer_penalty = Number(p.blank_answer_penalty ?? 0)
  policy.score_floor_mode = p.score_floor_mode || 'ALLOW_NEGATIVE'
}

const loadPolicy = async () => {
  loading.value = true
  try {
    const params: Record<string, any> = {}
    if (scope.value === 'template' && selectedTemplateId.value) {
      params.template_id = selectedTemplateId.value
    }
    const { data } = await api.get('/api/omr/scoring-policy/', { params })
    templates.value = data?.templates || []
    if (scope.value === 'template' && !selectedTemplateId.value && templates.value.length > 0) {
      selectedTemplateId.value = templates.value[0].id
    }
    applyPolicyData(data?.policy || {})
  } catch (err: any) {
    feedback.type = 'error'
    feedback.text = err?.response?.data?.error || 'تعذّر تحميل سياسات التصحيح.'
  } finally {
    loading.value = false
  }
}

const onScopeChange = () => {
  if (scope.value === 'template' && !selectedTemplateId.value && templates.value.length > 0) {
    selectedTemplateId.value = templates.value[0].id
  }
  loadPolicy()
}

const applyPreset = (name: string) => {
  if (!name || name === 'custom') return
  if (name === 'ministry') {
    applyPolicyData({
      multi_one_correct_policy: 'ZERO',
      multi_both_wrong_policy: 'ZERO',
      crossed_choice_policy: 'ACCEPT_FILLED',
      erased_choice_policy: 'ACCEPT_FILLED',
      half_filled_policy: 'FLAG_REVIEW',
      dominant_fill_enabled: false,
      dominant_fill_delta: 0.2,
      smart_review_skip_both_wrong: true,
      wrong_answer_penalty: 0,
    })
  } else if (name === 'strict_review') {
    applyPolicyData({
      multi_one_correct_policy: 'FLAG_REVIEW',
      multi_both_wrong_policy: 'FLAG_REVIEW',
      crossed_choice_policy: 'FLAG_REVIEW',
      erased_choice_policy: 'FLAG_REVIEW',
      half_filled_policy: 'FLAG_REVIEW',
      dominant_fill_enabled: false,
      dominant_fill_delta: 0.25,
      smart_review_skip_both_wrong: false,
      wrong_answer_penalty: 0,
    })
  } else if (name === 'lenient') {
    applyPolicyData({
      multi_one_correct_policy: 'PARTIAL_50',
      multi_both_wrong_policy: 'ZERO',
      crossed_choice_policy: 'ACCEPT_FILLED',
      erased_choice_policy: 'ACCEPT_FILLED',
      half_filled_policy: 'ACCEPT_HALF',
      dominant_fill_enabled: true,
      dominant_fill_delta: 0.2,
      smart_review_skip_both_wrong: true,
      wrong_answer_penalty: 0,
    })
  }
  feedback.type = 'info'
  feedback.text = 'تم تحميل القالب السريع — اضغط «حفظ واعتماد السياسات» لتفعيله.'
}

const savePolicy = async () => {
  saving.value = true
  feedback.text = ''
  try {
    const payload: Record<string, any> = {
      scope: scope.value,
      apply_to_all_templates: scope.value === 'global',
      policy: {
        ...policy,
        multi_choice_policy: policy.multi_one_correct_policy,
      },
    }
    if (scope.value === 'template') {
      payload.template_id = selectedTemplateId.value
    }
    const { data } = await api.post('/api/omr/scoring-policy/', payload)
    feedback.type = 'success'
    feedback.text = data?.message || 'تم حفظ سياسات التصحيح بنجاح.'
  } catch (err: any) {
    feedback.type = 'error'
    feedback.text = err?.response?.data?.error || 'حدث خطأ أثناء حفظ السياسات.'
  } finally {
    saving.value = false
  }
}

const goBackToScanner = () => {
  router.push('/omr-scanner')
}

const simulatedCases = computed(() => {
  const maxM = 2.0
  const pen = Number(policy.wrong_answer_penalty || 0) * maxM

  let bwRes = '0.0 / 2'
  let bwRev = !policy.smart_review_skip_both_wrong
  let bwColor = 'error'
  if (policy.multi_both_wrong_policy === 'FLAG_REVIEW') {
    bwRes = '0.0 (معلّق)'
    bwRev = true
    bwColor = 'warning'
  } else if (policy.multi_both_wrong_policy === 'APPLY_PENALTY') {
    bwRes = pen > 0 ? `-${pen.toFixed(2)}` : '0.0 / 2'
    bwRev = false
  } else if (policy.multi_both_wrong_policy === 'DOUBLE_PENALTY') {
    bwRes = pen > 0 ? `-${(pen * 2).toFixed(2)}` : '0.0 / 2'
    bwRev = true
  }

  let ocRes = '0.0 / 2'
  let ocRev = true
  let ocColor = 'error'
  if (policy.multi_one_correct_policy === 'PARTIAL_50') {
    ocRes = '1.0 / 2 (نصف الدرجة)'
    ocColor = 'primary'
  } else if (policy.multi_one_correct_policy === 'FULL') {
    ocRes = '2.0 / 2 (الدرجة الكاملة)'
    ocRev = false
    ocColor = 'success'
  } else if (policy.multi_one_correct_policy === 'FLAG_REVIEW') {
    ocRes = 'معلّق للتدقيق'
    ocColor = 'warning'
  } else if (policy.multi_one_correct_policy === 'SPLIT_PENALTY') {
    ocRes = `${Math.max(0, maxM - pen).toFixed(2)} / 2`
    ocColor = 'primary'
  }

  let q30Res = ocRes
  let q30Rev = ocRev
  let q30Color = ocColor
  if (policy.dominant_fill_enabled && 0.74 - 0.5 >= Number(policy.dominant_fill_delta)) {
    q30Res = '2.0 / 2 (اعتماد الأغمق)'
    q30Rev = false
    q30Color = 'success'
  }

  let crRes = '2.0 / 2 (اعتماد البديل)'
  let crRev = false
  let crColor = 'success'
  if (policy.crossed_choice_policy === 'FLAG_REVIEW') {
    crRes = 'معلّق للتدقيق'
    crRev = true
    crColor = 'warning'
  } else if (policy.crossed_choice_policy === 'DISQUALIFY') {
    crRes = '0.0 / 2 (ملغي)'
    crRev = false
    crColor = 'error'
  }

  return [
    { id: 'bw', title: 'تظليل دائرتين وكلاهما خطأ (مثل س39)', desc: 'الطالب ظلّل 1 و 4 بينما الإجابة الصحيحة 2', result: bwRes, review: bwRev, color: bwColor },
    { id: 'oc', title: 'تظليل دائرتين وإحداهما صحيحة', desc: 'الطالب ظلّل الإجابة الصحيحة ومعها خيار خاطئ', result: ocRes, review: ocRev, color: ocColor },
    { id: 'q30', title: 'تظليل نصفي (50%) + تظليل كامل صحيح (74%) (مثل س30)', desc: 'فارق الامتلاء 24% بين الدائرتين', result: q30Res, review: q30Rev, color: q30Color },
    { id: 'cr', title: 'شطب بالقلم (×) على خيار + تظليل الصحيح', desc: 'تراجع الطالب بشطب واضح وظلّل البديل', result: crRes, review: crRev, color: crColor },
  ]
})

onMounted(() => {
  loadPolicy()
  loadAiDeviceStatus()
})
</script>
