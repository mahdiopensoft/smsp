<template>
  <custom-dialog
    :model-value="modelValue"
    title="استيراد أنواع الدرجات من Excel"
    width="680"
    height="auto"
    :showClose="true"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="pa-3">
      <div class="ie-guide-card pa-4 rounded-xl mb-4">
        <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
          <div class="d-flex align-center gap-2">
            <v-icon color="primary" size="20">mdi-file-excel-outline</v-icon>
            <span class="text-subtitle-2 font-weight-bold">تعليمات وأعمدة ملف الاستيراد</span>
          </div>
          <custom-btn
            label="تحميل نموذج Excel المعتمد"
            icon="download-outline"
            color="primary"
            variant="outlined"
            :loading="downloadingTemplate"
            :click="downloadTemplate"
          />
        </div>
        <div class="text-caption text-medium-emphasis" style="line-height: 1.75;">
          يدعم الاستيراد ملفات <strong>.xlsx</strong> بنفس أعمدة نظام الكنترول:
          <code>exam_type_id</code> (رمز البند — إلزامي)،
          <code>exam_type_name</code> (الاسم بالعربي — إلزامي)،
          <code>exam_type_namex</code> (الاسم بالإنجليزي)،
          مع إمكانية إضافة <code>category</code> (1=محصلة أعمال سنة، 2=امتحان نهائي، 3=أنشطة) و<code>order</code> و<code>description</code>.
        </div>
      </div>

      <v-row dense>
        <v-col cols="12">
          <v-file-input
            v-model="selectedFile"
            label="اختر ملف Excel (.xlsx)"
            accept=".xlsx"
            variant="outlined"
            density="compact"
            prepend-icon=""
            prepend-inner-icon="mdi-paperclip"
            show-size
            clearable
            :disabled="uploading"
          />
        </v-col>
      </v-row>

      <div v-if="importResult" class="mt-3">
        <div class="ie-result-strip d-flex flex-wrap gap-3 pa-3 rounded-xl mb-3">
          <div class="ie-stat">
            <span class="text-caption text-medium-emphasis">إجمالي الصفوف</span>
            <strong class="text-subtitle-2">{{ importResult.total_processed }}</strong>
          </div>
          <div class="ie-stat">
            <span class="text-caption text-medium-emphasis">تم إنشاؤه</span>
            <strong class="text-subtitle-2 text-success">{{ importResult.created_count }}</strong>
          </div>
          <div class="ie-stat">
            <span class="text-caption text-medium-emphasis">تم تحديثه</span>
            <strong class="text-subtitle-2 text-primary">{{ importResult.updated_count }}</strong>
          </div>
          <div class="ie-stat">
            <span class="text-caption text-medium-emphasis">أخطاء</span>
            <strong class="text-subtitle-2" :class="importResult.errors_count > 0 ? 'text-error' : ''">{{ importResult.errors_count }}</strong>
          </div>
        </div>

        <v-alert v-if="importResult.errors && importResult.errors.length" type="warning" variant="tonal" density="compact" class="rounded-lg">
          <div class="text-caption font-weight-bold mb-1">تفاصيل الصفوف التي تعذّر استيرادها:</div>
          <div v-for="(e, idx) in importResult.errors.slice(0, 10)" :key="idx" class="text-caption">
            صف #{{ e.row }} ({{ e.name_ar || e.code || '—' }}): {{ e.error }}
          </div>
        </v-alert>
      </div>
    </div>

    <template #actions>
      <custom-btn
        type="cancel"
        label="إغلاق"
        variant="text"
        :click="() => $emit('update:modelValue', false)"
      />
      <div class="ms-auto">
        <custom-btn
          type="add"
          label="بدء الاستيراد"
          icon="mdi-database-import-outline"
          color="primary"
          :loading="uploading"
          :disabled="!resolvedFile || uploading"
          :click="runImport"
        />
      </div>
    </template>
  </custom-dialog>
</template>

<script>
export default {
  name: 'ImportExamTypesDialog',
  props: {
    modelValue: { type: Boolean, default: false },
  },
  emits: ['update:modelValue', 'imported'],
  data() {
    return {
      selectedFile: null,
      uploading: false,
      downloadingTemplate: false,
      importResult: null,
    }
  },
  computed: {
    resolvedFile() {
      if (!this.selectedFile) return null
      return Array.isArray(this.selectedFile) ? this.selectedFile[0] || null : this.selectedFile
    },
  },
  methods: {
    async downloadTemplate() {
      this.downloadingTemplate = true
      try {
        const res = await this.$axios.get('api/academic/school-type-of-grades/template/', {
          responseType: 'blob',
        })
        const blob = new Blob([res.data], {
          type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })
        const link = document.createElement('a')
        link.href = URL.createObjectURL(blob)
        link.download = 'قالب_استيراد_أنواع_الدرجات.xlsx'
        link.click()
        URL.revokeObjectURL(link.href)
      } catch (err) {
        console.error('Template download error:', err)
        this.$alert('errorData', { message: 'تعذّر تحميل قالب Excel.' })
      } finally {
        this.downloadingTemplate = false
      }
    },
    async runImport() {
      const file = this.resolvedFile
      if (!file) {
        this.$alert('errorData', { message: 'يرجى اختيار ملف Excel (.xlsx) أولاً.' })
        return
      }
      if (!String(file.name || '').toLowerCase().endsWith('.xlsx')) {
        this.$alert('errorData', { message: 'الملف يجب أن يكون بصيغة Excel (.xlsx) فقط.' })
        return
      }
      if (file.size > 5 * 1024 * 1024) {
        this.$alert('errorData', { message: 'حجم الملف يتجاوز الحد المسموح (5 ميجابايت).' })
        return
      }
      this.uploading = true
      this.importResult = null
      try {
        const formData = new FormData()
        formData.append('file', file)
        const res = await this.$axios.post('api/academic/school-type-of-grades/import/', formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
        })
        this.importResult = res.data?.data || null
        const msg = res.data?.message || 'تم استيراد أنواع الدرجات بنجاح.'
        this.$alert(res.data?.partial ? 'warning' : 'success', { message: msg })
        this.$emit('imported')
        if (!res.data?.partial) {
          this.$emit('update:modelValue', false)
        }
      } catch (err) {
        const resData = err?.response?.data
        this.importResult = resData?.data || null
        const msg = resData?.message || 'حدث خطأ أثناء استيراد ملف Excel.'
        this.$alert('errorData', { message: msg })
        console.error('Import exam types error:', resData || err)
      } finally {
        this.uploading = false
      }
    },
  },
}
</script>

<style scoped>
.ie-guide-card,
.ie-result-strip {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
}
.ie-stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 95px;
}
</style>
