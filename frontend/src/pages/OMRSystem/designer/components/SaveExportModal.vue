<template>
  <custom-dialog
    :model-value="modelValue"
    title="حفظ القالب الهندسي في النظام"
    width="560"
    height="auto"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <v-row dense class="mb-2">
      <custom-text-field
        v-model="form.name"
        label="اسم القالب المعياري" :max-length="255" :counter="255" :rules="[$required, $max_length(255)]"
        placeholder="مثال: نموذج اختبار الشهادة الثانوية العامة (50 سؤال)"
        icon="file-document-outline"
        cols="12"
        :clearable="false"
        @update:model-value="onNameInput"
      />
      <custom-text-field
        v-model="form.subject_name"
        label="المادة الدراسية / التخصص" :max-length="100" :counter="100" :rules="[$required, $max_length(100)]"
        placeholder="مثال: القرآن الكريم والتربية الإسلامية"
        icon="book-open-outline"
        cols="12"
        :clearable="false"
        @update:model-value="userManuallyEditedSubject = true"
      />
      <custom-text-field
        v-model="form.version"
        label="رقم الإصدار" :max-length="20" :counter="20" :rules="[$max_length(20)]"
        placeholder="1.0"
        icon="tag-outline"
        cols="6"
        :clearable="false"
      />
      <custom-text-field
        :model-value="totalQuestions"
        label="إجمالي الأسئلة"
        icon="help-circle-outline"
        cols="6"
        :clearable="false"
        :disabled="true"
      />
      <custom-text-note
        v-model="form.description"
        label="الوصف والملاحظات الفنية"
        icon="text-box-outline"
        cols="12"
        :rows="3"
        :max-length="1000"
        :rules="[$max_length(1000)]"
        :hideDetails="'auto'"
        :clearable="false"
      />
    </v-row>

    <template #actions>
      <custom-btn
        type="show"
        label="إلغاء"
        icon="mdi-close"
        variant="text"
        class="font-weight-bold"
        :click="() => { emit('update:modelValue', false) }"
      />
      <custom-btn
        type="show"
        label="تأكيد الحفظ والتوثيق"
        icon="mdi-check"
        color="primary"
        variant="flat"
        class="font-weight-bold px-6"
        :loading="isSaving"
        :disabled="!form.name?.trim()"
        :click="handleSave"
      />
    </template>
  </custom-dialog>
</template>

<script setup lang="ts">
import { reactive, watch } from 'vue'

const props = defineProps<{
  modelValue: boolean
  isSaving?: boolean
  initialName?: string
  initialSubject?: string
  initialDescription?: string
  initialVersion?: string
  totalQuestions?: number
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'save', form: any): void
}>()

let userManuallyEditedSubject = false

const form = reactive({
  name: props.initialName || '',
  subject_name: props.initialSubject || '',
  version: props.initialVersion || '1.0',
  description: props.initialDescription || '',
})

watch(() => props.modelValue, (val) => {
  if (val) {
    form.name = props.initialName || ''
    form.subject_name = props.initialSubject || props.initialName || ''
    form.version = props.initialVersion || '1.0'
    form.description = props.initialDescription || ''
    userManuallyEditedSubject = false
  }
})

function onNameInput(val: string) {
  if (!userManuallyEditedSubject || !form.subject_name || form.subject_name === 'القرآن الكريم') {
    form.subject_name = val
  }
}

function handleSave() {
  if (!form.name?.trim()) return
  if (!form.subject_name?.trim()) {
    form.subject_name = form.name.trim()
  }
  emit('save', {
    ...form,
    name: form.name.trim(),
    subject_name: form.subject_name.trim(),
    version: form.version?.trim() || '1.0',
    description: form.description?.trim() || '',
  })
}
</script>
