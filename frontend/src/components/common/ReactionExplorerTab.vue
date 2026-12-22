<template>
  <div>
    <!-- OFFLINE BALANCED REACTIONS LIBRARY -->
    <div v-if="mode === 'reactions'">
      <v-row dense class="align-center mb-3">
        <v-col cols="12" sm="8">
          <custom-text-field
            v-model="reactionQuery"
            label="ابحث باسم التفاعل أو المركبات (مثال: احتراق، ماء، O2، تعادل، HCl)"
            icon="magnify"
            clearable
          />
        </v-col>
        <auto-list
          v-model="reactionType"
          name="LocalTextOption"
          :objects="reactionTypeOptions"
          label="نوع التفاعل"
          cols="4"
          :add="false"
        />
      </v-row>

      <div class="reactions-list">
        <div
          v-if="filteredReactions.length === 0"
          class="text-center pa-6 text-caption text-medium-emphasis border rounded-xl"
        >
          لا توجد تفاعلات مطابقة لبحثك في المكتبة المحلية.
        </div>

        <div
          v-for="r in filteredReactions"
          :key="r.id"
          class="reaction-card rounded-xl border pa-3 mb-2 d-flex align-center justify-space-between flex-wrap gap-3"
        >
          <div class="flex-grow-1">
            <div class="d-flex align-center gap-2 mb-1 flex-wrap">
              <span class="text-body-2 font-weight-bold">{{ r.nameAr }}</span>
              <v-chip size="x-small" color="info" variant="tonal" label class="font-weight-regular">
                {{ r.typeAr }}
              </v-chip>
            </div>
            <div
              class="reaction-eq my-1"
              dir="ltr"
              v-html="$sanitizeHtml(renderEquation(r))"
            ></div>
            <div class="text-caption text-medium-emphasis">
              الشروط: {{ r.conditionsAr }}
            </div>
          </div>

          <custom-btn
            type="save"
            label="إدراج المعادلة"
            icon="mdi-plus-circle-outline"
            color="primary"
            variant="tonal"
            :click="() => $emit('insert-text', formatReactionLatex(r))"
          />
        </div>
      </div>
    </div>

    <!-- ONLINE PUBCHEM LOOKUP (OPTIONAL — WHEN INTERNET AVAILABLE) -->
    <div v-else>
      <v-alert type="info" variant="tonal" rounded="lg" density="compact" class="mb-3 text-caption">
        يبحث مباشرةً في قاعدة بيانات <strong>PubChem</strong> العالمية المفتوحة (يتطلب إنترنت). اكتب اسم المركب بالإنجليزية أو صيغته (مثال: <code>oxygen</code>، <code>glucose</code>، <code>aspirin</code>، <code>H2SO4</code>).
      </v-alert>

      <v-row dense class="align-center mb-3">
        <v-col cols="12" sm="9">
          <custom-text-field
            v-model="pubchemQuery"
            label="اسم المركب بالإنجليزية أو صيغته (مثال: water أو ethanol)"
            icon="earth"
            clearable
            @keyup.enter="runPubChemSearch"
          />
        </v-col>
        <v-col cols="12" sm="3" class="d-flex justify-end">
          <custom-btn
            type="show"
            label="بحث في الإنترنت"
            icon="mdi-magnify"
            color="primary"
            variant="flat"
            :loading="pubchemLoading"
            :click="runPubChemSearch"
          />
        </v-col>
      </v-row>

      <v-alert v-if="pubchemError" type="warning" variant="tonal" rounded="lg" density="compact" class="mb-3 text-caption">
        {{ pubchemError }}
      </v-alert>

      <div v-if="pubchemResults.length" class="reactions-list">
        <div
          v-for="item in pubchemResults"
          :key="item.cid"
          class="reaction-card rounded-xl border pa-3 mb-2 d-flex align-center gap-4 flex-wrap"
        >
          <img
            :src="item.imageUrl"
            :alt="item.title"
            class="pubchem-thumb rounded-lg border bg-white"
            loading="lazy"
          />
          <div class="flex-grow-1">
            <div class="text-subtitle-2 font-weight-bold">{{ item.title }}</div>
            <div class="text-caption text-medium-emphasis mt-1">
              <strong>الصيغة الجزيئية:</strong> <span dir="ltr" class="d-inline-block font-mono">{{ item.formula }}</span>
              • <strong>الكتلة المولية:</strong> {{ item.molecularWeight }} g/mol
              • <strong>CID:</strong> {{ item.cid }}
            </div>
            <div class="text-caption text-medium-emphasis mt-1" dir="ltr" style="text-align: right;">
              <strong>IUPAC:</strong> {{ item.iupacName }}
            </div>
          </div>

          <div class="d-flex flex-column gap-2">
            <v-btn
              size="small"
              color="primary"
              variant="flat"
              rounded="lg"
              prepend-icon="mdi-download-outline"
              :loading="savingCid === item.cid"
              @click="savePubChemImage(item)"
            >
              حفظ الصورة بالأرشيف
            </v-btn>
            <v-btn
              size="small"
              color="secondary"
              variant="tonal"
              rounded="lg"
              prepend-icon="mdi-code-tags"
              @click="$emit('insert-text', `$\\ce{${item.formula}}$`)"
            >
              إدراج الصيغة
            </v-btn>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import {
  REACTION_TYPE_OPTIONS,
  searchLocalReactions,
  formatReactionLatex,
  searchPubChemCompound,
} from '@/utils/chemistryReactionsData'
import { parseScientificMarkup } from '@/utils/scientificRenderer'
import { uploadStudioImageToArchive } from '@/utils/mediaArchiveUpload'

const props = defineProps({
  mode: { type: String, default: 'reactions' },
  academicContext: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['insert-text', 'saved'])

const reactionQuery = ref('')
const reactionType = ref('all')
const reactionTypeOptions = REACTION_TYPE_OPTIONS

const pubchemQuery = ref('oxygen')
const pubchemLoading = ref(false)
const pubchemError = ref('')
const pubchemResults = ref([])
const savingCid = ref(null)

const filteredReactions = computed(() =>
  searchLocalReactions(reactionQuery.value, reactionType.value)
)

function renderEquation(r) {
  return parseScientificMarkup(formatReactionLatex(r))
}

async function runPubChemSearch() {
  pubchemError.value = ''
  pubchemResults.value = []
  pubchemLoading.value = true
  try {
    pubchemResults.value = await searchPubChemCompound(pubchemQuery.value)
  } catch (err) {
    pubchemError.value = err?.message || 'تعذر الاتصال بخدمة PubChem حالياً.'
  } finally {
    pubchemLoading.value = false
  }
}

async function savePubChemImage(item) {
  savingCid.value = item.cid
  pubchemError.value = ''
  try {
    const res = await fetch(item.imageUrl)
    if (!res.ok) throw new Error(`تعذر تحميل صورة المركب (HTTP ${res.status}).`)
    const blob = await res.blob()
    const asset = await uploadStudioImageToArchive({
      blob,
      filename: `pubchem_${item.cid}_${Date.now()}.png`,
      title: `${item.title} (${item.formula})`,
      assetType: 'chem_structure',
      tags: `PubChem, كيمياء, ${item.title}, ${item.formula}`,
      sourceMetadata: { source: 'pubchem', cid: item.cid, formula: item.formula },
      academicContext: props.academicContext,
    })
    emit('saved', asset)
  } catch (err) {
    pubchemError.value = err?.message || 'تعذر حفظ صورة PubChem في الأرشيف.'
  } finally {
    savingCid.value = null
  }
}
</script>

<style scoped>
.reactions-list {
  max-height: 54vh;
  overflow-y: auto;
  padding-inline-end: 4px;
}
.reaction-card {
  background: rgb(var(--v-theme-surface));
}
.reaction-eq {
  text-align: center;
  font-size: 16px;
}
.pubchem-thumb {
  width: 96px;
  height: 96px;
  object-fit: contain;
  flex-shrink: 0;
}
.font-mono {
  font-family: ui-monospace, monospace !important;
}
</style>
