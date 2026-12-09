<template>
  <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-4 mb-6">
    <div class="d-flex align-center">
      <v-avatar size="44" color="primary" variant="tonal" class="me-3 rounded-xl">
        <v-icon size="24">
          {{
            pageMode === 'library'
              ? 'mdi-folder-multiple-outline'
              : pageMode === 'scoring_settings'
                ? 'mdi-brain'
                : pageMode === 'external_calibrator'
                  ? 'mdi-crosshairs-gps'
                  : 'mdi-tune-vertical'
          }}
        </v-icon>
      </v-avatar>
      <div>
        <h1 class="text-h5 font-weight-black text-on-surface mb-0">
          {{
            pageMode === 'library'
              ? 'مكتبة قوالب التصحيح المعيارية'
              : pageMode === 'scoring_settings'
                ? 'إعدادات وسياسات الذكاء الاصطناعي والتصحيح'
                : pageMode === 'external_calibrator'
                  ? 'معايرة أوراق الوزارة المطبوعة خارجياً'
                  : 'مصمم القوالب الهندسية المعيارية'
          }}
        </h1>
        <p class="text-caption text-medium-emphasis mb-0">
          {{
            pageMode === 'library'
              ? 'استعراض وإدارة قوالب الامتحانات المعتمدة واستخدامها المباشر في التصحيح'
              : pageMode === 'scoring_settings'
                ? 'ضبط معايير الرؤية الحاسوبية ونماذج YOLOv8 والشبكات العصبية وقواعد احتساب الدرجات'
                : pageMode === 'external_calibrator'
                  ? 'توليد ومطابقة وتجميد الشبكة الهندسية لأوراق الوزارة المطبوعة مسبقاً مع 5 دوائر كنترول'
                  : 'إنشاء وتخصيص وتوثيق أوراق الإجابة بدقة مليمترية معتمدة'
          }}
        </p>
      </div>
    </div>

    <div class="d-flex align-center gap-2 flex-wrap">
      <template v-if="pageMode === 'designer'">
        <custom-btn
          type="show"
          label="استيراد من اختبار"
          icon="mdi-database-import-outline"
          color="primary"
          variant="tonal"
          class="font-weight-bold"
          :click="() => { $emit('open-import') }"
        />

        <custom-btn
          type="show"
          label="إعادة تعيين"
          icon="mdi-refresh"
          variant="outlined"
          class="font-weight-bold"
          :click="() => { $emit('reset') }"
        />

        <custom-btn
          type="show"
          label="حفظ التعديلات"
          icon="mdi-content-save-check"
          color="primary"
          variant="flat"
          v-if="savedDbId"
          class="font-weight-bold"
          :loading="isSaving"
          :click="() => { $emit('update') }"
        />

        <custom-btn
          type="show"
          label="حفظ كقالب جديد"
          icon="mdi-content-save-plus"
          color="primary"
          variant="flat"
          class="font-weight-bold px-5"
          :loading="isSaving"
          :click="() => { $emit('open-save-modal') }"
        />
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  pageMode: 'library' | 'designer' | 'scoring_settings' | 'external_calibrator'
  savedDbId: number | string | null
  isSaving: boolean
}>()

defineEmits<{
  (e: 'switch-mode', mode: 'library' | 'designer' | 'scoring_settings' | 'external_calibrator'): void
  (e: 'create-new'): void
  (e: 'open-import'): void
  (e: 'reset'): void
  (e: 'update'): void
  (e: 'open-save-modal'): void
}>()
</script>
