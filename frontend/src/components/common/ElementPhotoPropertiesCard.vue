<template>
  <div v-if="element" class="el-photo-props rounded-xl border pa-3 mt-3">
    <v-row dense class="align-stretch">
      <!-- Real Offline Element Photo (Full uncropped + click to preview via Core <custom-dialog>) -->
      <v-col cols="12" md="4" class="d-flex flex-column">
        <div
          class="el-photo-frame rounded-lg border d-flex align-center justify-center position-relative flex-grow-1"
          :class="{ 'cursor-pointer': hasPhoto }"
          :title="hasPhoto ? 'انقر لمعاينة الصورة بالحجم الكامل' : ''"
          @click="hasPhoto && (previewOpen = true)"
        >
          <img
            v-if="hasPhoto"
            :src="element.imagePath"
            :alt="element.imageTitle || element.nameAr"
            class="el-photo-img"
            loading="lazy"
            @error="imgFailed = true"
          />
          <div v-else class="text-center pa-4 text-medium-emphasis">
            <v-icon size="32" class="mb-2" :color="element.number >= 104 || element.number === 61 ? 'warning' : 'secondary'">
              {{ element.number >= 104 || element.number === 61 ? 'mdi-radioactive' : 'mdi-image-off-outline' }}
            </v-icon>
            <div class="text-caption font-weight-bold text-high-emphasis mb-1">
              {{ element.number >= 104 || element.number === 61 ? 'عنصر مشعّ أو صناعي قصير العمر' : 'لا توجد صورة حقيقية متاحة' }}
            </div>
            <div class="text-caption" style="font-size: 11px;">
              {{ element.number >= 104 || element.number === 61
                ? 'لا يمكن تصوير كمية مرئية آمنة منه بالعين المجردة — يُدرس في المختبرات النووية فقط.'
                : 'لم تتوفر صورة موثّقة لهذا العنصر.' }}
            </div>
          </div>

          <span v-if="element.block && element.block !== '—'" class="el-block-badge font-mono" dir="ltr">
            {{ element.block }}-block
          </span>
          <span v-if="hasPhoto && imageKindBadge" class="el-kind-badge">
            {{ imageKindBadge }}
          </span>
          <v-btn
            v-if="hasPhoto"
            icon="mdi-magnify-plus-outline"
            size="x-small"
            variant="elevated"
            color="surface"
            class="el-zoom-btn"
            aria-label="معاينة الصورة"
            @click.stop="previewOpen = true"
          />
        </div>

        <div
          v-if="element.imageTitle"
          dir="ltr"
          class="el-photo-caption text-medium-emphasis mt-1.5"
          :title="element.imageTitle"
        >
          {{ element.imageTitle }}
        </div>
      </v-col>

      <!-- Organized Physical & Discovery Properties -->
      <v-col cols="12" md="8" class="d-flex flex-column ga-2">
        <div class="el-props-grid">
          <div class="el-prop-cell">
            <span class="el-prop-lbl">الكثافة</span>
            <strong class="el-prop-val font-mono" dir="ltr">
              {{ element.density !== null ? `${element.density} ${formattedDensityUnit}` : '—' }}
            </strong>
          </div>
          <div class="el-prop-cell">
            <span class="el-prop-lbl">درجة الانصهار</span>
            <strong class="el-prop-val font-mono" dir="ltr">
              {{ element.meltC !== null ? `${element.meltC}°C (${element.meltK} K)` : '—' }}
            </strong>
          </div>
          <div class="el-prop-cell">
            <span class="el-prop-lbl">درجة الغليان</span>
            <strong class="el-prop-val font-mono" dir="ltr">
              {{ element.boilC !== null ? `${element.boilC}°C (${element.boilK} K)` : '—' }}
            </strong>
          </div>
          <div class="el-prop-cell">
            <span class="el-prop-lbl">أول طاقة تأين</span>
            <strong class="el-prop-val font-mono" dir="ltr">
              {{ element.firstIonization !== null ? `${element.firstIonization} kJ/mol` : '—' }}
            </strong>
          </div>
          <div class="el-prop-cell">
            <span class="el-prop-lbl">الألفة الإلكترونية</span>
            <strong class="el-prop-val font-mono" dir="ltr">
              {{ element.electronAffinity !== null ? `${element.electronAffinity} kJ/mol` : '—' }}
            </strong>
          </div>
          <div class="el-prop-cell">
            <span class="el-prop-lbl">الحرارة المولية</span>
            <strong class="el-prop-val font-mono" dir="ltr">
              {{ element.molarHeat !== null ? `${element.molarHeat} J/mol·K` : '—' }}
            </strong>
          </div>
          <div class="el-prop-cell">
            <span class="el-prop-lbl">المظهر</span>
            <strong class="el-prop-val text-truncate" :dir="hasLatin(element.appearance) ? 'ltr' : 'rtl'" :title="element.appearance">
              {{ element.appearance }}
            </strong>
          </div>
          <div class="el-prop-cell">
            <span class="el-prop-lbl">المكتشف</span>
            <strong class="el-prop-val text-truncate" :dir="hasLatin(element.discoveredBy) ? 'ltr' : 'rtl'" :title="element.discoveredBy">
              {{ element.discoveredBy }}
            </strong>
          </div>
        </div>

        <div v-if="element.summary" class="el-summary-box rounded-lg border pa-2.5 text-caption" dir="ltr">
          {{ element.summary }}
        </div>

        <div v-if="element.imageAttribution" class="el-attrib-note text-medium-emphasis" dir="ltr">
          {{ element.imageAttribution }}
        </div>
      </v-col>
    </v-row>

    <!-- Core Read-Only Image Preview Dialog -->
    <custom-dialog
      v-model="previewOpen"
      :title="`${element.nameAr} (${element.symbol} - ${element.number})`"
      :subTitle="element.imageTitle || element.nameEn"
      width="min(760px, 94vw)"
      height="auto"
      :showClose="true"
    >
      <div class="pa-3 text-center">
        <v-img
          v-if="hasPhoto"
          :src="element.imagePath"
          :alt="element.imageTitle || element.nameAr"
          max-height="65vh"
          contain
          class="rounded-lg bg-grey-lighten-4 mx-auto"
        />
        <div v-if="element.imageAttribution" class="text-caption text-medium-emphasis mt-3" dir="ltr">
          {{ element.imageAttribution }}
        </div>
      </div>
      <template #actions>
        <custom-btn
          type="show"
          label="إغلاق"
          icon="mdi-close"
          color="secondary"
          variant="outlined"
          :click="() => { previewOpen = false }"
        />
      </template>
    </custom-dialog>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  element: { type: Object, default: null },
})

const imgFailed = ref(false)
const previewOpen = ref(false)
const hasPhoto = computed(() => Boolean(props.element?.imagePath && !imgFailed.value))
const imageKindBadge = computed(() => {
  const k = props.element?.imageKind
  if (k === 'illustration') return 'تصوّر علمي توضيحي'
  if (k === 'historical') return 'صورة توثيقية تاريخية'
  return ''
})
const formattedDensityUnit = computed(() => String(props.element?.densityUnit || 'g/cm³').replace('cm3', 'cm³'))
const hasLatin = (val) => /[A-Za-z]/.test(String(val || ''))

watch(() => props.element?.number, () => {
  imgFailed.value = false
})
</script>

<style scoped>
.el-photo-props { background: rgba(var(--v-theme-on-surface), 0.015); }
.el-photo-frame {
  background: rgb(var(--v-theme-surface));
  min-height: 190px;
  max-height: 230px;
  padding: 6px;
  overflow: hidden;
}
.el-photo-img {
  width: 100%;
  height: 100%;
  max-height: 216px;
  object-fit: contain;
  display: block;
  border-radius: 6px;
}
.el-block-badge {
  position: absolute;
  top: 8px;
  left: 8px;
  background: rgba(15, 23, 42, 0.78);
  color: #f8fafc;
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 6px;
}
.el-kind-badge {
  position: absolute;
  top: 8px;
  right: 8px;
  background: rgba(180, 83, 9, 0.88);
  color: #fff;
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 6px;
}
.el-zoom-btn {
  position: absolute;
  bottom: 8px;
  left: 8px;
  opacity: 0.9;
}
.el-photo-caption {
  font-size: 11px;
  text-align: center;
  line-height: 1.35;
}
.el-props-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.el-prop-cell {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.16);
  border-radius: 8px;
  padding: 7px 9px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-width: 0;
}
.el-prop-lbl {
  font-size: 10px;
  color: rgba(var(--v-theme-on-surface), 0.62);
  line-height: 1.25;
}
.el-prop-val {
  font-size: 12px;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.4;
  margin-top: 2px;
}
.el-summary-box {
  background: rgb(var(--v-theme-surface));
  line-height: 1.55;
  text-align: left;
  color: rgba(var(--v-theme-on-surface), 0.86);
}
.el-attrib-note {
  font-size: 10.5px;
  text-align: left;
  line-height: 1.4;
  word-break: break-word;
  opacity: 0.72;
}
.font-mono { font-family: ui-monospace, monospace !important; }
@media (max-width: 960px) {
  .el-props-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
