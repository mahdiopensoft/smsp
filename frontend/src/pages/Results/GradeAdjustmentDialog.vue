<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`فحص الورقة وتوثيق التظلم — جلوس ${grade?.seat_number || ''}`"
    width="1040"
    height="auto"
    :showClose="true"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="pa-3">
      <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-3" />

      <div v-if="inspection?.grade" class="meta-strip pa-3 rounded-lg mb-4 d-flex flex-wrap gap-3 align-center justify-space-between">
        <div>
          <div class="text-subtitle-2 font-weight-bold">{{ inspection.grade.student_name }}</div>
          <div class="text-caption text-medium-emphasis">
            {{ inspection.grade.exam_title }} — {{ inspection.grade.subject_name }}
          </div>
        </div>
        <div class="d-flex flex-wrap gap-2">
          <v-chip size="small" variant="tonal" color="primary" class="font-weight-medium">
            الدرجة الحالية: {{ inspection.grade.final_grade }} / {{ inspection.grade.component_max_grade }}
          </v-chip>
          <v-chip size="small" variant="tonal" color="info" class="font-weight-medium">
            {{ inspection.grade.subject_status_display }}
          </v-chip>
          <v-chip size="small" variant="tonal" color="secondary" class="font-weight-medium">
            {{ inspection.grade.lifecycle_status_display }}
          </v-chip>
        </div>
      </div>

      <v-row dense>
        <v-col cols="12" md="6">
          <v-tabs v-model="inspectTab" density="compact" color="primary" class="mb-2">
            <v-tab value="image">صورة الورقة المصححة</v-tab>
            <v-tab value="questions">أسئلة OMR ({{ inspection?.questions?.length || 0 }})</v-tab>
            <v-tab value="history">التعديلات السابقة ({{ inspection?.adjustments?.length || 0 }})</v-tab>
          </v-tabs>

          <div class="inspect-box pa-2 rounded-lg">
            <template v-if="inspectTab === 'image'">
              <v-img
                v-if="sheetImageUrl"
                :src="sheetImageUrl"
                max-height="360"
                contain
                class="rounded"
              />
              <div v-else class="text-center text-caption text-medium-emphasis py-10">
                لا توجد صورة ورقة إجابة مرتبطة بهذا السجل (طالب غائب أو رصد يدوي).
              </div>
            </template>

            <template v-else-if="inspectTab === 'questions'">
              <v-table v-if="inspection?.questions?.length" density="compact" fixed-header height="340">
                <thead>
                  <tr>
                    <th>س</th>
                    <th>إجابة الطالب</th>
                    <th>الصحيحة</th>
                    <th>الحالة</th>
                    <th>الدرجة</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="q in inspection.questions" :key="q.question_number">
                    <td>{{ q.question_number }}</td>
                    <td>{{ q.marked_choice }}</td>
                    <td>{{ q.correct_choice }}</td>
                    <td>{{ q.bubble_state }}</td>
                    <td>{{ q.marks_awarded }} / {{ q.assigned_weight }}</td>
                  </tr>
                </tbody>
              </v-table>
              <div v-else class="text-center text-caption text-medium-emphasis py-10">
                لا توجد تفاصيل أسئلة OMR متاحة لهذا السجل.
              </div>
            </template>

            <template v-else>
              <div v-if="inspection?.adjustments?.length" class="d-flex flex-column gap-2">
                <div v-for="adj in inspection.adjustments" :key="adj.id" class="pa-2 rounded border text-caption">
                  <div class="d-flex justify-space-between font-weight-medium">
                    <span>قرار: {{ adj.decree_reference }}</span>
                    <span>{{ adj.old_grade }} ← {{ adj.new_grade }}</span>
                  </div>
                  <div class="text-medium-emphasis mt-1">{{ adj.reason }}</div>
                </div>
              </div>
              <div v-else class="text-center text-caption text-medium-emphasis py-10">
                لم تُسجّل أي تعديلات سابقة على هذا السجل.
              </div>
            </template>
          </div>
        </v-col>

        <v-col cols="12" md="6">
          <v-form ref="adjForm" @submit.prevent="submitAdjustment">
            <v-alert
              v-if="inspection?.grade?.lifecycle_status === 'DISPATCHED'"
              type="info"
              variant="tonal"
              density="compact"
              class="mb-3 text-caption"
            >
              هذه الدرجة مُرحّلة مسبقاً للكنترول؛ حفظ التعديل سيفتحها ويُوسمها تلقائياً بـ «يتطلب إعادة ترحيل».
            </v-alert>

            <v-row dense>
              <auto-list
                v-model="form.adjustment_type"
                name="GradeAdjustmentType"
                label="نوع الإجراء"
                :add="false"
                :resetIcon="false"
                :clearable="false"
                :rules="[$required]"
                hideDetails="auto"
                cols="12"
              />
              <custom-text-field
                v-model="form.new_grade"
                type="number"
                label="الدرجة الجديدة"
                :rules="[$required]"
                hideDetails="auto"
                cols="6"
              />
              <auto-list
                v-model="form.new_status"
                name="StudentSubjectStatus"
                label="الحالة الامتحانية"
                :objects="inspection?.status_choices || []"
                :add="false"
                :resetIcon="false"
                :clearable="false"
                :rules="[$required]"
                hideDetails="auto"
                cols="6"
              />
              <custom-text-field
                v-model="form.decree_reference"
                label="رقم المحضر / قرار اللجنة"
                :rules="[$required]"
                hideDetails="auto"
                cols="12"
              />
              <custom-text-note
                v-model="form.reason"
                label="سبب التعديل والمبرر الرسمي"
                :rules="[$required]"
                cols="12"
              />
            </v-row>

            <div class="d-flex justify-end gap-2 mt-4">
              <custom-btn label="إغلاق" color="grey" variant="tonal" :click="() => $emit('update:modelValue', false)" />
              <custom-btn label="حفظ وتوثيق التعديل" icon="content-save-outline" color="primary" :loading="saving" :click="submitAdjustment" />
            </div>
          </v-form>
        </v-col>
      </v-row>
    </div>
  </custom-dialog>
</template>

<script>
import { extractApiError, resultsService } from '@/services/resultsService'

export default {
  name: 'GradeAdjustmentDialog',
  props: {
    modelValue: { type: Boolean, default: false },
    grade: { type: Object, default: null },
  },
  emits: ['update:modelValue', 'saved'],
  data() {
    return {
      loading: false,
      saving: false,
      inspectTab: 'image',
      inspection: null,
      form: {
        adjustment_type: 'GRIEVANCE',
        new_grade: 0,
        new_status: '0.0',
        decree_reference: '',
        reason: '',
      },
    }
  },
  computed: {
    sheetImageUrl() {
      return this.inspection?.aligned_image_url || this.inspection?.original_image_url || ''
    },
  },
  watch: {
    modelValue(open) {
      if (open && this.grade?.id) this.loadInspection()
    },
  },
  methods: {
    async loadInspection() {
      this.loading = true
      this.inspectTab = 'image'
      try {
        const data = await resultsService.getGradeInspection(this.grade.id)
        this.inspection = data
        this.form = {
          adjustment_type: 'GRIEVANCE',
          new_grade: data?.grade?.final_grade ?? 0,
          new_status: String(data?.grade?.subject_status ?? '0.0'),
          decree_reference: '',
          reason: '',
        }
      } catch (err) {
        this.$alert('error', { title: 'تعذر تحميل بيانات الفحص', message: extractApiError(err) })
      } finally {
        this.loading = false
      }
    },
    async submitAdjustment() {
      const check = await this.$refs.adjForm?.validate()
      if (check && !check.valid) return
      this.saving = true
      try {
        const res = await resultsService.adjustGrade(this.grade.id, this.form)
        this.$alert('success', { title: 'تم التوثيق بنجاح', message: res.message })
        this.$emit('saved', res)
        this.$emit('update:modelValue', false)
      } catch (err) {
        this.$alert('error', { title: 'تعذر حفظ التعديل', message: extractApiError(err) })
      } finally {
        this.saving = false
      }
    },
  },
}
</script>

<style scoped>
.meta-strip,
.inspect-box {
  background: rgba(var(--v-theme-on-surface), 0.03);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}
</style>
