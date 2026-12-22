<template>
  <div>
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
        class="reaction-card rounded-xl border pa-3 mb-2 d-flex align-center justify-space-between flex-wrap ga-3"
      >
        <div class="flex-grow-1">
          <div class="d-flex align-center ga-2 mb-1 flex-wrap">
            <span class="text-body-2 font-weight-bold">{{ r.nameAr }}</span>
            <v-chip size="x-small" color="info" variant="tonal" label class="font-weight-regular">
              {{ r.typeAr }}
            </v-chip>
          </div>
          <div class="reaction-eq my-1" dir="ltr" v-html="$sanitizeHtml(renderEquation(r))"></div>
          <div class="text-caption text-medium-emphasis">الشروط: {{ r.conditionsAr }}</div>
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
</template>

<script setup>
import { ref, computed } from 'vue'
import {
  REACTION_TYPE_OPTIONS,
  searchLocalReactions,
  formatReactionLatex,
} from '@/utils/chemistryReactionsData'
import { parseScientificMarkup } from '@/utils/scientificRenderer'

defineEmits(['insert-text'])

const reactionQuery = ref('')
const reactionType = ref('all')
const reactionTypeOptions = REACTION_TYPE_OPTIONS

const filteredReactions = computed(() =>
  searchLocalReactions(reactionQuery.value, reactionType.value)
)

const renderEquation = (r) => parseScientificMarkup(formatReactionLatex(r))
</script>

<style scoped>
.reactions-list {
  max-height: 58vh;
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
</style>
