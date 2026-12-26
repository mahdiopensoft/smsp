<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    :title="`مُدرِج الآيات القرآنية بالرسم العثماني (حفص — مجمع الملك فهد) • ${targetLabel || 'نص السؤال'}`"
    width="960"
    height="86vh"
  >
    <!-- Loading / Error State -->
    <div v-if="loading" class="pa-8 text-center">
      <v-progress-circular indeterminate color="teal-darken-2" size="42" class="mb-3" />
      <div class="text-body-2 font-weight-bold">جاري تحميل بيانات المصحف العثماني المحلي...</div>
    </div>

    <div v-else-if="loadError" class="pa-4">
      <v-alert type="error" variant="tonal" rounded="lg">
        {{ loadError }}
      </v-alert>
    </div>

    <!-- Main Picker Body -->
    <div v-else>
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
        <span class="text-caption text-medium-emphasis">
          يعمل 100% محلياً بدون إنترنت • 114 سورة / 6,236 آية بالرسم العثماني المعتمد لمجمع الملك فهد
        </span>
        <v-chip size="x-small" color="info" variant="tonal" label class="font-weight-regular">
          الوجهة: {{ targetLabel || 'نص السؤال' }}
        </v-chip>
      </div>
        <!-- Lookup Mode Tabs -->
        <v-tabs v-model="lookupMode" color="teal-darken-2" density="compact" class="mb-4 border-b">
          <v-tab value="surah" prepend-icon="mdi-format-list-numbered">الجزء والسورة والآية</v-tab>
          <v-tab value="search" prepend-icon="mdi-magnify">البحث الفوري بدون تشكيل</v-tab>
          <v-tab value="page" prepend-icon="mdi-book-open-outline">صفحة المصحف (1–604)</v-tab>
        </v-tabs>

        <!-- MODE 1: Juz / Surah / Ayah Range (Core unified auto-list) -->
        <div v-if="lookupMode === 'surah'">
          <v-row dense class="mb-2">
            <auto-list
              v-model="selectedJuz"
              name="LocalTextOption"
              :objects="juzOptions"
              label="الجزء (اختياري)"
              cols="3"
              :add="false"
            />
            <auto-list
              v-model="selectedSurahNumber"
              name="LocalTextOption"
              :objects="surahOptions"
              label="السورة (1–114)"
              cols="5"
              :add="false"
            />
            <auto-list
              v-model="fromAyah"
              name="LocalTextOption"
              :objects="ayahNumberOptions"
              label="من آية"
              cols="2"
              :add="false"
            />
            <auto-list
              v-model="toAyah"
              name="LocalTextOption"
              :objects="toAyahNumberOptions"
              label="إلى آية"
              cols="2"
              :add="false"
            />
          </v-row>
        </div>

        <!-- MODE 2: Instant Search Without Diacritics (Core unified fields) -->
        <div v-else-if="lookupMode === 'search'">
          <v-row dense class="mb-2 align-center">
            <v-col cols="12" sm="8">
              <custom-text-field
                v-model="searchQuery"
                label="اكتب أي كلمة أو مقطع من الآية بدون تشكيل (مثال: الله لا اله الا هو)"
                icon="magnify"
                clearable
              />
            </v-col>
            <auto-list
              v-model="selectedJuz"
              name="LocalTextOption"
              :objects="juzOptions"
              label="تصفية حسب الجزء (اختياري)"
              cols="4"
              :add="false"
            />
          </v-row>

          <div v-if="searchQuery && searchQuery.trim().length >= 2" class="search-results-box rounded-lg border mb-3">
            <div v-if="searchResults.length === 0" class="pa-4 text-center text-caption text-medium-emphasis">
              لم يتم العثور على آيات مطابقة لـ «{{ searchQuery }}»
            </div>
            <v-list v-else density="compact" max-height="210" class="overflow-y-auto py-1">
              <v-list-item
                v-for="res in searchResults"
                :key="`${res.surahNumber}-${res.ayahNumber}`"
                class="border-b-subtle cursor-pointer"
                @click="pickSearchResult(res)"
              >
                <v-list-item-title class="quran-uthmani-text text-body-1 py-1" style="white-space: normal; line-height: 2;">
                  {{ res.text }}
                </v-list-item-title>
                <v-list-item-subtitle class="d-flex align-center gap-2 mt-1">
                  <v-chip size="x-small" color="secondary" variant="tonal" label class="font-weight-regular">
                    {{ res.surahName }} — آية {{ res.ayahNumber }}
                  </v-chip>
                  <span class="text-caption">الجزء {{ res.juz }} • صفحة {{ res.page }}</span>
                </v-list-item-subtitle>
              </v-list-item>
            </v-list>
          </div>
          <div v-else class="text-caption text-medium-emphasis mb-3 px-1">
            اكتب حرفين على الأقل للبحث الفوري في جميع آيات القرآن الكريم (6,236 آية). عند اختيار نتيجة يتم تحميلها تلقائياً بالأسفل لتحديد النطاق أو اقتطاع الكلمات.
          </div>
        </div>

        <!-- MODE 3: Mushaf Page (1..604) -->
        <div v-else-if="lookupMode === 'page'">
          <v-row dense class="mb-2 align-center">
            <v-col cols="8" sm="4">
              <v-text-field
                v-model.number="mushafPage"
                type="number"
                min="1"
                max="604" :rules="[(v) => !v || (Number(v) >= 1 && Number(v) <= 604) || '1–604']"
                label="رقم صفحة المصحف (1–604)"
                variant="outlined"
                density="compact"
                hide-details="auto"
              />
            </v-col>
            <v-col cols="4" sm="4" class="d-flex gap-1">
              <v-btn size="small" variant="tonal" color="teal" icon="mdi-chevron-right" :disabled="mushafPage <= 1" @click="mushafPage = Math.max(1, mushafPage - 1)" />
              <v-btn size="small" variant="tonal" color="teal" icon="mdi-chevron-left" :disabled="mushafPage >= 604" @click="mushafPage = Math.min(604, mushafPage + 1)" />
            </v-col>
          </v-row>
          <div class="search-results-box rounded-lg border mb-3">
            <v-list density="compact" max-height="200" class="overflow-y-auto py-1">
              <v-list-item
                v-for="ay in pageAyahs"
                :key="`p-${ay.surahNumber}-${ay.ayahNumber}`"
                class="border-b-subtle cursor-pointer"
                :active="ay.surahNumber === selectedSurahNumber && ay.ayahNumber >= fromAyah && ay.ayahNumber <= toAyah"
                active-color="teal"
                @click="pickSearchResult(ay)"
              >
                <v-list-item-title class="quran-uthmani-text text-body-1 py-1" style="white-space: normal; line-height: 2;">
                  {{ ay.text }} {{ toArabicIndicDigits(ay.ayahNumber) }}
                </v-list-item-title>
                <v-list-item-subtitle class="text-caption">
                  {{ ay.surahName }} • آية {{ ay.ayahNumber }} • الجزء {{ ay.juz }}
                </v-list-item-subtitle>
              </v-list-item>
            </v-list>
          </div>
        </div>

        <!-- Word-Range Clipping & Ayah/Word Masking Tool (Zero Diacritic Corruption) -->
        <QuranWordMaskBar
          v-model:hidden-indices="hiddenWordIndices"
          v-model:mask-style="maskStyle"
          v-model:keep-hidden-ayah-number="keepHiddenAyahNumber"
          :word-tokens="wordTokens"
          :word-start="wordStart"
          :word-end="wordEnd"
          :show-ayah-numbers="showAyahNumbers"
          @word-click="onWordClick"
          @reset-clip="resetWordSelection"
        />

        <!-- Formatting Options -->
        <div class="d-flex align-center flex-wrap gap-3 mb-3 px-2 py-2 rounded-lg bg-surface-variant-soft border">
          <v-checkbox
            v-model="showBrackets"
            label="أقواس ﴿...﴾"
            density="compact"
            color="teal"
            hide-details
          />
          <v-checkbox
            v-model="showAyahNumbers"
            label="رقم الآية بزخرفة المصحف"
            density="compact"
            color="teal"
            hide-details
          />
          <v-checkbox
            v-model="showReference"
            label="اسم السورة ورقم الآية"
            density="compact"
            color="teal"
            hide-details
          />
          <v-checkbox
            v-if="canIncludeBasmalah"
            v-model="includeBasmalah"
            label="إدراج البسملة"
            density="compact"
            color="teal"
            hide-details
          />

          <v-spacer />

          <v-btn-toggle v-model="displayMode" mandatory density="compact" color="teal" variant="outlined" rounded="lg">
            <v-btn value="inline" size="small">مضمن بالسطر</v-btn>
            <v-btn value="block" size="small">فقرة مستقلة بالمنتصف</v-btn>
          </v-btn-toggle>
        </div>

        <!-- Authentic Uthmani Live Preview -->
        <div class="preview-box rounded-xl pa-4 border-teal">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption font-weight-bold text-teal-darken-3 d-flex align-center gap-1">
              <v-icon size="16" color="teal-darken-2">mdi-eye-check</v-icon>
              المعاينة الحية بالرسم العثماني (كما ستظهر في ورقة الاختبار المطبوعة)
            </span>
            <v-chip v-if="currentMetaLabel" size="x-small" color="secondary" variant="tonal" label class="font-weight-regular">
              {{ currentMetaLabel }}
            </v-chip>
          </div>

          <div
            class="uthmani-preview-stage pa-3 rounded-lg"
            :class="displayMode === 'block' ? 'text-center' : 'text-right'"
          >
            <span class="quran-uthmani-text preview-verse-text">
              {{ snippetPreview.plainText }}
            </span>
            <span v-if="snippetPreview.refLabel" class="quran-ref-badge">
              [{{ snippetPreview.refLabel }}]
            </span>
          </div>
        </div>
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">
        إلغاء
      </v-btn>
      <custom-btn
        type="save"
        label="إدراج الآية بالرسم العثماني"
        icon="mdi-check-circle"
        color="teal-darken-2"
        variant="flat"
        class="font-weight-bold px-5"
        :disabled="!snippetPreview.markup"
        :click="confirmInsert"
      />
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import QuranWordMaskBar from '@/components/common/QuranWordMaskBar.vue'
import {
  loadQuranDataset,
  ensureUthmaniFontReady,
  getSurahsList,
  getSurahAyahs,
  getAyahsByPage,
  searchQuranAyahs,
  tokenizeUthmaniWords,
  buildQuranSnippet,
  toArabicIndicDigits,
} from '@/utils/quranService'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  targetLabel: { type: String, default: 'نص السؤال' },
})

const emit = defineEmits(['update:modelValue', 'insert'])

const loading = ref(false)
const loadError = ref('')
const dataset = ref(null)

const lookupMode = ref('surah')
const selectedJuz = ref(null)
const selectedSurahNumber = ref(1)
const fromAyah = ref(1)
const toAyah = ref(1)
const searchQuery = ref('')
const mushafPage = ref(1)

// Word range clipper & masking state
const wordStart = ref(0)
const wordEnd = ref(0)
const clickAnchorStep = ref(0)
const hiddenWordIndices = ref([])
const maskStyle = ref('line')
const keepHiddenAyahNumber = ref(true)

// Formatting options
const showBrackets = ref(true)
const showAyahNumbers = ref(true)
const showReference = ref(true)
const includeBasmalah = ref(false)
const displayMode = ref('inline')

const juzOptions = [
  { text: 'جميع الأجزاء (1–30)', value: null },
  ...Array.from({ length: 30 }, (_, i) => ({
    text: `الجزء ${i + 1}`,
    value: i + 1,
  })),
]

watch(
  () => props.modelValue,
  async (opened) => {
    if (!opened) return
    // Ensure MathLive virtual keyboard is never left open over the Quran dialog
    try {
      window.mathVirtualKeyboard?.hide?.()
    } catch {
      // ignore
    }
    if (!dataset.value) {
      loading.value = true
      loadError.value = ''
      try {
        dataset.value = await loadQuranDataset()
        await ensureUthmaniFontReady()
      } catch (err) {
        loadError.value = err?.message || 'تعذر تحميل بيانات القرآن الكريم'
      } finally {
        loading.value = false
      }
    }
  },
  { immediate: true }
)

const surahsList = computed(() => getSurahsList(dataset.value, selectedJuz.value))

const surahOptions = computed(() =>
  surahsList.value.map((s) => ({
    text: `${s.number}. ${s.name} (${s.ayahCount} آية)`,
    value: s.number,
  }))
)

// When Juz changes, ensure selectedSurahNumber is valid inside that Juz
watch(selectedJuz, (newJuz) => {
  if (!dataset.value) return
  const list = getSurahsList(dataset.value, newJuz)
  if (list.length > 0 && !list.some((s) => s.number === selectedSurahNumber.value)) {
    selectedSurahNumber.value = list[0].number
  }
})

const currentSurahObj = computed(() =>
  dataset.value?.surahs?.find((s) => s.n === Number(selectedSurahNumber.value)) || null
)

const availableAyahs = computed(() =>
  getSurahAyahs(dataset.value, selectedSurahNumber.value, selectedJuz.value)
)

const ayahNumberOptions = computed(() =>
  availableAyahs.value.map((a) => ({ text: `آية ${a.ayahNumber}`, value: a.ayahNumber }))
)

const toAyahNumberOptions = computed(() =>
  availableAyahs.value
    .filter((a) => a.ayahNumber >= fromAyah.value)
    .map((a) => ({ text: `آية ${a.ayahNumber}`, value: a.ayahNumber }))
)

watch(availableAyahs, (list) => {
  if (!list.length) return
  const nums = list.map((a) => a.ayahNumber)
  if (!nums.includes(fromAyah.value)) {
    fromAyah.value = nums[0]
  }
  if (!nums.includes(toAyah.value) || toAyah.value < fromAyah.value) {
    toAyah.value = fromAyah.value
  }
})

watch(fromAyah, (val) => {
  if (toAyah.value < val) {
    toAyah.value = val
  }
})

const selectedAyahs = computed(() =>
  availableAyahs.value.filter((a) => a.ayahNumber >= fromAyah.value && a.ayahNumber <= toAyah.value)
)

const wordTokens = computed(() => tokenizeUthmaniWords(selectedAyahs.value))

watch(wordTokens, (tks) => {
  wordStart.value = 0
  wordEnd.value = Math.max(0, tks.length - 1)
  clickAnchorStep.value = 0
  hiddenWordIndices.value = []
}, { immediate: true })

const canIncludeBasmalah = computed(() => {
  const sNum = Number(selectedSurahNumber.value)
  return sNum !== 1 && sNum !== 9 && fromAyah.value === 1
})

const searchResults = computed(() =>
  searchQuranAyahs(searchQuery.value, { juz: selectedJuz.value, limit: 45 })
)

const pageAyahs = computed(() => getAyahsByPage(dataset.value, mushafPage.value))

const snippetPreview = computed(() =>
  buildQuranSnippet({
    surahName: currentSurahObj.value?.name || '',
    surahNumber: currentSurahObj.value?.n || 1,
    ayahs: selectedAyahs.value,
    wordStart: wordStart.value,
    wordEnd: wordEnd.value,
    hiddenIndices: hiddenWordIndices.value,
    maskStyle: maskStyle.value,
    keepHiddenAyahNumber: keepHiddenAyahNumber.value,
    basmalah: dataset.value?.basmalah,
    includeBasmalah: canIncludeBasmalah.value && includeBasmalah.value,
    showBrackets: showBrackets.value,
    showAyahNumbers: showAyahNumbers.value,
    showReference: showReference.value,
    displayMode: displayMode.value,
  })
)

const currentMetaLabel = computed(() => {
  if (!selectedAyahs.value.length || !currentSurahObj.value) return ''
  const first = selectedAyahs.value[0]
  const last = selectedAyahs.value[selectedAyahs.value.length - 1]
  const range = first.ayahNumber === last.ayahNumber ? `آية ${first.ayahNumber}` : `آيات ${first.ayahNumber}–${last.ayahNumber}`
  return `${currentSurahObj.value.name} • ${range} • الجزء ${first.juz} • ص ${first.page}`
})

const pickSearchResult = (res) => {
  selectedJuz.value = null
  selectedSurahNumber.value = res.surahNumber
  fromAyah.value = res.ayahNumber
  toAyah.value = res.ayahNumber
  mushafPage.value = res.page || 1
}

const onWordClick = (idx) => {
  if (clickAnchorStep.value === 0) {
    wordStart.value = idx
    wordEnd.value = idx
    clickAnchorStep.value = 1
  } else {
    if (idx < wordStart.value) {
      wordEnd.value = wordStart.value
      wordStart.value = idx
    } else {
      wordEnd.value = idx
    }
    clickAnchorStep.value = 0
  }
}

const resetWordSelection = () => {
  wordStart.value = 0
  wordEnd.value = Math.max(0, wordTokens.value.length - 1)
  clickAnchorStep.value = 0
}

const closeDialog = () => {
  emit('update:modelValue', false)
}

const confirmInsert = () => {
  if (!snippetPreview.value.markup) return
  emit('insert', {
    markup: snippetPreview.value.markup,
    plainText: snippetPreview.value.plainText,
    refLabel: snippetPreview.value.refLabel,
  })
  closeDialog()
}
</script>

<style scoped>
.search-results-box {
  border-color: rgba(var(--v-border-color), 0.22);
}

.bg-surface-variant-soft {
  background: rgba(var(--v-theme-on-surface), 0.025);
  border-color: rgba(var(--v-border-color), 0.16) !important;
}

.border-teal {
  border: 1.5px solid rgba(15, 118, 110, 0.35);
  background: rgba(15, 118, 110, 0.03);
}

.uthmani-preview-stage {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(15, 118, 110, 0.18);
  min-height: 76px;
}

.preview-verse-text {
  font-size: 1.55rem;
  line-height: 2.3;
  color: rgb(var(--v-theme-on-surface));
}
</style>
