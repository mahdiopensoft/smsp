<template>
  <div class="student-card-settings">
    <!-- Student Card Toggle -->
    <div class="pa-4 rounded-xl border bg-surface mb-4 d-flex justify-space-between align-center">
      <div>
        <label class="text-subtitle-2 font-weight-bold d-block">بطاقة بيانات الطالب الرسمية المدمجة</label>
        <span class="text-caption text-medium-emphasis">تتضمن الترويسة والشعار والهوية المؤسسية والدوائر الأمنية</span>
      </div>
      <v-switch
        v-model="config.student_fields.enabled"
        color="primary"
        hide-details
        density="compact"
      />
    </div>

    <template v-if="config.student_fields.enabled">
      <!-- ── Dynamic Institution Identity Switcher (School vs University vs Institute) ── -->
      <div class="pa-4 rounded-xl border bg-surface mb-4">
        <div class="d-flex align-center justify-space-between mb-2">
          <label class="text-subtitle-2 font-weight-bold d-flex align-center gap-2">
            <v-icon color="primary" size="20">mdi-domain-switch</v-icon>
            نمط ونطاق حقول هوية الطالب:
          </label>
          <v-chip size="x-small" :color="activeProfile.color" variant="flat" class="font-weight-bold">
            {{ activeProfile.name }}
          </v-chip>
        </div>

        <!-- Dynamic Switcher Buttons from Registry -->
        <v-btn-toggle
          v-model="currentInstitutionType"
          mandatory
          color="primary"
          density="comfortable"
          rounded="lg"
          grow
          class="w-100 mb-2"
          @update:model-value="onInstitutionChange"
        >
          <v-btn
            v-for="profile in INSTITUTION_PROFILES"
            :key="profile.id"
            :value="profile.id"
            class="font-weight-bold"
          >
            <v-icon start size="18">{{ profile.icon }}</v-icon>
            {{ profile.name }}
          </v-btn>
        </v-btn-toggle>

        <div class="d-flex align-center justify-space-between text-caption text-medium-emphasis">
          <span>{{ activeProfile.fullName }}</span>
          <custom-btn
            type="show"
            :label="`استعادة نموذج ${activeProfile.name}`"
            icon="mdi-restore"
            color="primary"
            variant="text"
            class="font-weight-bold"
            :click="() => { applyProfileDefaults(activeProfile) }"
          />
        </div>
      </div>

      <!-- ── Official Institution Emblem / Eagle Switcher Card ── -->
      <EmblemSettingsCard :config="config" :institution-type="currentInstitutionType" />

      <!-- Institutional Header & Seal (Dynamic Labels) -->
      <div class="pa-4 rounded-xl border bg-surface mb-4">
        <label class="text-subtitle-2 font-weight-bold mb-2 d-block">
          الترويسة والشعار — {{ activeProfile.fullName }}
        </label>
        <v-row dense>
          <custom-text-field
            v-model="config.header.institution_name"
            :label="activeProfile.labels.institution" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="12"
            icon="domain"
            :clearable="false"
          />
          <custom-text-field
            v-model="config.header.sub_title"
            :label="activeProfile.labels.subTitle" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="12"
            icon="text"
            :clearable="false"
          />
          <custom-text-field
            v-model="config.header.exam_stage_title"
            :label="activeProfile.labels.examStage" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="6"
            icon="school-outline"
            :clearable="false"
          />
          <custom-text-field
            v-model="config.metadata.academic_year"
            :label="activeProfile.labels.academicYear" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="6"
            icon="calendar-clock"
            :clearable="false"
          />
        </v-row>
      </div>

      <!-- Exam & Subject Information (Dynamic Labels) -->
      <div class="pa-4 rounded-xl border bg-surface mb-4">
        <label class="text-subtitle-2 font-weight-bold mb-2 d-block">بيانات المقرر وموقع الاختبار</label>
        <v-row dense>
          <custom-text-field
            v-model="config.header.exam_name"
            :label="activeProfile.labels.examSubject" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="12"
            icon="book-open-outline"
            :clearable="false"
          />
          <custom-text-field
            v-model="config.header.governorate"
            :label="activeProfile.labels.area1" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="6"
            icon="map-marker-outline"
            :clearable="false"
          />
          <custom-text-field
            v-model="config.header.directorate"
            :label="activeProfile.labels.area2" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="6"
            icon="city-variant-outline"
            :clearable="false"
          />
          <custom-text-field
            v-model="config.header.center_name"
            :label="activeProfile.labels.centerName" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="6"
            icon="domain"
            :clearable="false"
          />
          <custom-text-field
            v-model="config.header.center_code"
            :label="activeProfile.labels.centerCode" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="6"
            icon="pound"
            :clearable="false"
          />
        </v-row>
      </div>

      <!-- Student Identifier & Serial Box (Dynamic Labels) -->
      <div class="pa-4 rounded-xl border bg-surface mb-4">
        <label class="text-subtitle-2 font-weight-bold mb-2 d-block">
          صندوق {{ activeProfile.labels.seatNumber }} والرقم التسلسلي
        </label>
        <v-row dense>
          <custom-text-field
            v-model="config.header.seat_number"
            :label="activeProfile.labels.seatNumber" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="7"
            icon="card-account-details-outline"
            :clearable="false"
          />
          <custom-text-field
            v-model="config.header.serial_number"
            :label="activeProfile.labels.serialNumber" :max-length="100" :counter="100" :rules="[$max_length(100)]"
            cols="5"
            icon="numeric"
            :clearable="false"
          />
        </v-row>
      </div>

      <!-- Absence & Violations Section -->
      <div class="pa-4 rounded-xl border bg-surface">
        <div class="d-flex align-center justify-space-between mb-2">
          <label class="text-subtitle-2 font-weight-bold">دوائر الملاحظة ولجنة النظام والمراقبة</label>
          <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold rounded-s">5 حالات معتمدة</v-chip>
        </div>
        <p class="text-caption text-medium-emphasis mb-3">
          يتم تضمين دوائر تظليل الحالات الخاصة لتمكين رئيس المركز ولجنة المراقبة من رصد الغياب أو المخالفات آلياً:
        </p>
        <div class="d-flex gap-1 flex-wrap">
          <v-chip size="small" variant="outlined" color="primary" class="rounded-s font-weight-bold">غائب</v-chip>
          <v-chip size="small" variant="outlined" color="error" class="rounded-s font-weight-bold">غش</v-chip>
          <v-chip size="small" variant="outlined" color="error" class="rounded-s font-weight-bold">شغب</v-chip>
          <v-chip size="small" variant="outlined" color="warning" class="rounded-s font-weight-bold">تلفون</v-chip>
          <v-chip size="small" variant="outlined" color="grey-darken-1" class="rounded-s font-weight-bold">أخرى</v-chip>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { INSTITUTION_PROFILES, getProfileById, type InstitutionProfile } from '../composables/useInstitutionProfiles'
import EmblemSettingsCard from './student/EmblemSettingsCard.vue'

const props = defineProps<{
  config: any
}>()

const currentInstitutionType = ref<string>(
  props.config?.institution_type ||
  (props.config?.header?.institution_name?.includes('التعليم العالي')
    ? 'university'
    : props.config?.header?.institution_name?.includes('التعليم الفني') || props.config?.header?.institution_name?.includes('المعهد')
    ? 'institute'
    : 'school')
)

const activeProfile = computed<InstitutionProfile>(() => {
  return getProfileById(currentInstitutionType.value)
})

function onInstitutionChange(typeId: string) {
  currentInstitutionType.value = typeId
  if (props.config) {
    props.config.institution_type = typeId
  }
  const prof = getProfileById(typeId)
  applyProfileDefaults(prof)
}

function applyProfileDefaults(prof: InstitutionProfile) {
  if (!props.config) return
  props.config.institution_type = prof.id
  if (props.config.header) {
    props.config.header.institution_name = prof.defaults.institution_name
    props.config.header.sub_title = prof.defaults.sub_title
    props.config.header.exam_stage_title = prof.defaults.exam_stage_title
    props.config.header.governorate = prof.defaults.governorate
    props.config.header.directorate = prof.defaults.directorate
    props.config.header.center_name = prof.defaults.center_name
    props.config.header.center_code = prof.defaults.center_code
    if (prof.defaults.primary_color) {
      props.config.header.primary_color = prof.defaults.primary_color
    }
    if (prof.defaults.emblem_type) {
      props.config.header.emblem_type = prof.defaults.emblem_type
    }
  }
  if (props.config.metadata) {
    props.config.metadata.academic_year = prof.defaults.academic_year
  }
}
</script>
