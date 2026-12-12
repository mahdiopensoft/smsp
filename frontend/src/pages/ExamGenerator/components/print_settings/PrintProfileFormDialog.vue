<template>
  <CustomDialog
    :model-value="modelValue"
    width="880"
    :title="dialogTitle"
    subTitle="ضبط سياسات تقسيم المظاريف، نقاط الإيقاف، الاحتياط، ومواصفات أوراق الأسئلة والتظليل"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="print-form-dialog-body px-6 py-4">
      <v-form ref="formRef">
        <!-- Basic Identity Row -->
        <v-row class="spacious-form-row mb-2">
          <custom-text-field
            v-model="form.name"
            cols="6"
            label="اسم ملف الإعدادات"
            placeholder="مثال: إعداد الثانوية العامة (110 ورقة)"
            icon="tag-text-outline"
            :readonly="readonly"
            :clearable="!readonly"
            hide-details="auto"
            :rules="readonly ? [] : [requiredRule]"
          />
          <auto-list
            v-model="form.scope_mode"
            name="LocalTextOption"
            :objects="options.scopeOptions"
            cols="6"
            label="نطاق التطبيق"
            icon="layers-triple-outline"
            :add="false"
            :clearable="false"
            :readonly="readonly"
            hide-details="auto"
          />
          <custom-text-field
            v-model="form.description"
            cols="8"
            label="وصف مختصر (اختياري)"
            placeholder="ملاحظة توضيحية عن متى يُستخدم هذا الإعداد..."
            icon="text-box-outline"
            :readonly="readonly"
            :clearable="!readonly"
            hide-details
          />
          <v-col cols="12" md="4" class="d-flex align-center py-2">
            <v-switch
              v-model="form.is_default"
              label="اعتماده كإعداد افتراضي"
              color="success"
              density="compact"
              inset
              hide-details
              :readonly="readonly"
              class="font-weight-bold"
            />
          </v-col>
        </v-row>

        <!-- Clean Minimalist Underline Tabs -->
        <v-tabs v-model="activeTab" color="primary" class="clean-tabs mb-6">
          <v-tab :value="0">
            <v-icon start size="18">mdi-package-variant-closed</v-icon>
            المظاريف والتوقف
          </v-tab>
          <v-tab :value="1">
            <v-icon start size="18">mdi-file-document-outline</v-icon>
            ورقة الأسئلة
          </v-tab>
          <v-tab :value="2">
            <v-icon start size="18">mdi-checkbox-multiple-marked-circle-outline</v-icon>
            ورقة الإجابة (OMR)
          </v-tab>
          <v-tab :value="3">
            <v-icon start size="18">mdi-label-outline</v-icon>
            الملصقات والفواصل
          </v-tab>
          <v-tab :value="4">
            <v-icon start size="18">mdi-shield-lock-outline</v-icon>
            الحوكمة والترويسة
          </v-tab>
        </v-tabs>

        <v-window v-model="activeTab">
          <!-- TAB 1: ENVELOPES & BOUNDARIES -->
          <v-window-item :value="0">
            <v-row class="spacious-form-row">
              <auto-list
                v-model="form.packing_strategy"
                name="LocalTextOption"
                :objects="options.packingStrategyOptions"
                cols="6"
                label="معيار تقسيم المظاريف"
                icon="package-variant-closed"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <custom-text-field
                v-model="form.envelope_capacity"
                type="number"
                cols="6"
                label="سعة المظروف (عدد الأوراق)"
                icon="counter"
                :readonly="readonly"
                :clearable="false"
                min="1"
                max="1000"
                hide-details="auto"
              />

              <auto-list
                v-model="form.center_boundary_mode"
                name="LocalTextOption"
                :objects="options.centerBoundaryOptions"
                cols="6"
                label="سلوك الطباعة عند نهاية المركز أو المظروف"
                icon="pause-circle-outline"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <auto-list
                v-model="form.envelope_cover_timing"
                name="LocalTextOption"
                :objects="options.coverTimingOptions"
                cols="6"
                label="توقيت طباعة غلاف / ملصق المظروف"
                icon="label-outline"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />

              <auto-list
                v-model="form.remainder_policy"
                name="LocalTextOption"
                :objects="options.remainderOptions"
                :cols="form.remainder_policy === 'merge_if_small' ? '6' : '12'"
                label="سياسة بقايا المظروف الأخير في المركز"
                icon="scale-balance"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <custom-text-field
                v-if="form.remainder_policy === 'merge_if_small'"
                v-model="form.remainder_merge_threshold"
                type="number"
                cols="6"
                label="الحد الأقصى للباقي الصغير المدمج"
                icon="call-merge"
                :readonly="readonly"
                :clearable="false"
                min="1"
                max="100"
                hide-details="auto"
              />

              <auto-list
                v-model="form.reserve_mode"
                name="LocalTextOption"
                :objects="options.reserveModeOptions"
                :cols="form.reserve_mode !== 'none' ? '6' : '12'"
                label="سياسة أوراق الاحتياط"
                icon="plus-box-multiple-outline"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <custom-text-field
                v-if="form.reserve_mode !== 'none'"
                v-model="form.reserve_value"
                type="number"
                cols="6"
                :label="form.reserve_mode === 'percent_per_envelope' ? 'نسبة الاحتياط (%)' : 'عدد أوراق الاحتياط'"
                icon="numeric"
                :readonly="readonly"
                :clearable="false"
                min="0"
                max="200"
                hide-details="auto"
              />

              <auto-list
                v-model="form.envelope_numbering_mode"
                name="LocalTextOption"
                :objects="options.numberingOptions"
                cols="6"
                label="نظام ترقيم المظاريف"
                icon="format-list-numbered"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <auto-list
                v-model="form.sheet_order"
                name="LocalTextOption"
                :objects="options.sheetOrderOptions"
                cols="6"
                label="ترتيب خروج الأوراق من الطابعة"
                icon="sort-variant"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />

              <v-col v-if="form.reserve_mode !== 'none'" cols="12" class="pt-2">
                <div class="clean-switch-row">
                  <div>
                    <div class="font-weight-bold text-body-2">احتساب الاحتياط ضمن سعة المظروف</div>
                    <div class="text-caption text-medium-emphasis">خصم عدد أوراق الاحتياط من سعة المظروف الأساسية لئلا يتجاوز الإجمالي السعة المحددة</div>
                  </div>
                  <v-switch
                    v-model="form.reserve_counted_inside_capacity"
                    color="primary"
                    density="compact"
                    inset
                    hide-details
                    :readonly="readonly"
                  />
                </div>
              </v-col>
            </v-row>
          </v-window-item>

          <!-- TAB 2: QUESTION PAPER -->
          <v-window-item :value="1">
            <v-row class="spacious-form-row">
              <auto-list
                v-model="form.question_paper_layout"
                name="LocalTextOption"
                :objects="options.questionLayoutOptions"
                cols="6"
                label="مقاس وتخطيط ورقة الأسئلة"
                icon="file-document-outline"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <auto-list
                v-model="form.export_dpi"
                name="LocalTextOption"
                :objects="options.dpiOptions"
                cols="3"
                label="دقة التصدير"
                icon="image-size-select-large"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <auto-list
                v-model="form.question_language_mode"
                name="LocalTextOption"
                :objects="options.languageOptions"
                cols="3"
                label="لغة الورقة"
                icon="translate"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
            </v-row>

            <div class="clean-switches-list mt-4">
              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">تخصيص ورقة الأسئلة باسم ورقم جلوس الطالب</div>
                  <div class="text-caption text-medium-emphasis">طباعة بيانات الطالب الفردية على كل ورقة أسئلة</div>
                </div>
                <v-switch v-model="form.personalize_question_paper" color="primary" density="compact" inset hide-details :readonly="readonly" />
              </div>

              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">إظهار رمز QR التتبع في ترويسة الأسئلة</div>
                  <div class="text-caption text-medium-emphasis">إدراج رمز التحقق السريع في أعلى ورقة الأسئلة</div>
                </div>
                <v-switch v-model="form.show_question_qr" color="primary" density="compact" inset hide-details :readonly="readonly" />
              </div>

              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">تفعيل العلامة المائية الأمنية</div>
                  <div class="text-caption text-medium-emphasis">طباعة علامة مائية خلفية على أوراق الأسئلة للحماية</div>
                </div>
                <v-switch v-model="form.show_watermark" color="primary" density="compact" inset hide-details :readonly="readonly" />
              </div>
            </div>

            <v-row v-if="form.show_watermark" class="spacious-form-row mt-3 align-center">
              <custom-text-field
                v-model="form.watermark_text"
                cols="8"
                label="نص العلامة المائية"
                icon="watermark"
                :readonly="readonly"
                :clearable="!readonly"
                hide-details
              />
              <v-col cols="12" md="4" class="py-2">
                <div class="d-flex justify-space-between text-caption mb-1">
                  <span class="text-medium-emphasis">درجة الشفافية</span>
                  <span class="font-weight-bold">{{ Math.round((Number(form.watermark_opacity) || 0.21) * 100) }}%</span>
                </div>
                <v-slider
                  v-model="form.watermark_opacity"
                  :min="0.1"
                  :max="0.45"
                  :step="0.01"
                  color="primary"
                  density="compact"
                  :readonly="readonly"
                  hide-details
                />
              </v-col>
            </v-row>
          </v-window-item>

          <!-- TAB 3: OMR ANSWER SHEET -->
          <v-window-item :value="2">
            <v-row class="spacious-form-row">
              <auto-list
                v-model="form.omr_sheet_size"
                name="LocalTextOption"
                :objects="options.omrSizeOptions"
                cols="4"
                label="مقاس ورقة الإجابة (OMR)"
                icon="crop-landscape"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <auto-list
                v-model="form.omr_template_mode"
                name="LocalTextOption"
                :objects="options.omrTemplateModeOptions"
                cols="4"
                label="ربط قالب OMR المعياري"
                icon="auto-fix"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <custom-text-field
                v-model="form.omr_qr_pattern"
                cols="4"
                label="صيغة QR ورقة الإجابة"
                icon="qrcode-scan"
                :readonly="readonly"
                :clearable="!readonly"
                hide-details="auto"
              />
            </v-row>

            <div class="clean-switches-list mt-4">
              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">طباعة صورة الطالب الشخصية على ورقة OMR</div>
                  <div class="text-caption text-medium-emphasis">تسهيل التحقق البصري من هوية الطالب داخل اللجنة</div>
                </div>
                <v-switch v-model="form.show_student_photo" color="primary" density="compact" inset hide-details :readonly="readonly" />
              </div>

              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">إظهار دوائر الغياب والغش والمخالفات</div>
                  <div class="text-caption text-medium-emphasis">إدراج دوائر التظليل (غائب / غش / تلفون / شغب / أخرى)</div>
                </div>
                <v-switch v-model="form.show_attendance_bubbles" color="primary" density="compact" inset hide-details :readonly="readonly" />
              </div>
            </div>
          </v-window-item>

          <!-- TAB 4: LABELS & SEPARATORS -->
          <v-window-item :value="3">
            <v-row class="spacious-form-row">
              <auto-list
                v-model="form.document_bundling_mode"
                name="LocalTextOption"
                :objects="options.bundlingOptions"
                cols="8"
                label="علاقة مظاريف الأسئلة بمظاريف أوراق التظليل (OMR)"
                icon="folder-zip-outline"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
              <auto-list
                v-model="form.envelope_label_size"
                name="LocalTextOption"
                :objects="options.labelSizeOptions"
                cols="4"
                label="مقاس ملصق المظروف"
                icon="label-outline"
                :add="false"
                :clearable="false"
                :readonly="readonly"
                hide-details="auto"
              />
            </v-row>

            <div class="clean-switches-list mt-4">
              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">توليد ملصق المظروف الخارجي (مع QR)</div>
                  <div class="text-caption text-medium-emphasis">بطاقة تعريفية خارجية لكل مظروف ببيانات المركز وأرقام الجلوس</div>
                </div>
                <v-switch v-model="form.include_envelope_label" color="success" density="compact" inset hide-details :readonly="readonly" />
              </div>

              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">إدراج ورقة فاصلة بين المراكز والمظاريف</div>
                  <div class="text-caption text-medium-emphasis">ورقة فاصلة واضحة لتسهيل الفرز والتغليف في المطبعة</div>
                </div>
                <v-switch v-model="form.include_separator_sheet" color="success" density="compact" inset hide-details :readonly="readonly" />
              </div>

              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">توليد كشف الاستلام والتسليم للمركز</div>
                  <div class="text-caption text-medium-emphasis">محضر رسمي بعدد المظاريف والأوراق لتوقيع رئيس المركز</div>
                </div>
                <v-switch v-model="form.include_center_manifest" color="success" density="compact" inset hide-details :readonly="readonly" />
              </div>
            </div>
          </v-window-item>

          <!-- TAB 5: GOVERNANCE & HEADER -->
          <v-window-item :value="4">
            <div class="clean-switches-list mb-4">
              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">إلزامية ذكر السبب عند إعادة طباعة تالف</div>
                  <div class="text-caption text-medium-emphasis">تسجيل سبب إعادة الطباعة في سجل الرقابة قبل السماح بالطباعة</div>
                </div>
                <v-switch v-model="form.require_reprint_reason" color="warning" density="compact" inset hide-details :readonly="readonly" />
              </div>

              <div class="clean-switch-row">
                <div>
                  <div class="font-weight-bold text-body-2">وسم الأوراق المعاد طباعتها (نسخة بديلة)</div>
                  <div class="text-caption text-medium-emphasis">تمييز النسخ البديلة لمنع ازدواجية الأوراق</div>
                </div>
                <v-switch v-model="form.mark_reprinted_sheets" color="warning" density="compact" inset hide-details :readonly="readonly" />
              </div>
            </div>

            <v-row class="spacious-form-row">
              <custom-text-field
                v-model="form.batch_chunk_size"
                type="number"
                cols="6"
                label="الحد الأقصى للدفعة التقنية (ورقة / دفعة)"
                icon="layers-outline"
                :readonly="readonly"
                :clearable="false"
                min="20"
                max="1000"
                hide-details="auto"
              />
            </v-row>

            <v-divider class="my-4" />
            <div class="text-subtitle-2 font-weight-bold mb-3">نصوص الترويسة الوزارية الرسمية</div>

            <v-row class="spacious-form-row">
              <custom-text-field
                v-model="form.header_line_1"
                cols="4"
                label="سطر الترويسة 1"
                icon="format-header-1"
                :readonly="readonly"
                :clearable="!readonly"
                hide-details
              />
              <custom-text-field
                v-model="form.header_line_2"
                cols="4"
                label="سطر الترويسة 2"
                icon="format-header-2"
                :readonly="readonly"
                :clearable="!readonly"
                hide-details
              />
              <custom-text-field
                v-model="form.header_line_3"
                cols="4"
                label="سطر الترويسة 3"
                icon="format-header-3"
                :readonly="readonly"
                :clearable="!readonly"
                hide-details
              />
            </v-row>
          </v-window-item>
        </v-window>
      </v-form>
    </div>

    <template #actions>
      <div class="w-100 d-flex align-center justify-space-between flex-wrap gap-2">
        <custom-btn
          type="show"
          label="معاينة محاكاة المظاريف"
          icon="mdi-calculator-variant-outline"
          variant="tonal"
          color="info"
          :click="() => $emit('simulate', form)"
        />
        <div class="d-flex align-center gap-2">
          <custom-btn
            type="cancel"
            :label="readonly ? 'إغلاق' : 'إلغاء'"
            variant="tonal"
            color="secondary"
            :click="() => $emit('update:modelValue', false)"
          />
          <custom-btn
            v-if="readonly"
            type="update"
            label="تعديل الإعدادات"
            color="primary"
            :click="() => $emit('switch-to-edit')"
          />
          <custom-btn
            v-else
            type="add"
            label="حفظ الإعدادات"
            icon="mdi-content-save-check-outline"
            color="success"
            :loading="saving"
            :click="() => $emit('save')"
          />
        </div>
      </div>
    </template>
  </CustomDialog>
</template>

<script>
export default {
  name: 'PrintProfileFormDialog',
  props: {
    modelValue: {
      type: Boolean,
      default: false,
    },
    form: {
      type: Object,
      required: true,
    },
    options: {
      type: Object,
      required: true,
    },
    saving: {
      type: Boolean,
      default: false,
    },
    readonly: {
      type: Boolean,
      default: false,
    },
  },
  emits: ['update:modelValue', 'save', 'simulate', 'switch-to-edit'],
  data() {
    return {
      activeTab: 0,
    }
  },
  computed: {
    dialogTitle() {
      if (this.readonly) return 'عرض إعدادات الطباعة والمظاريف'
      return this.form?.id ? 'تعديل إعدادات الطباعة والمظاريف' : 'إضافة إعداد طباعة ومظاريف جديد'
    },
  },
  watch: {
    modelValue(open) {
      if (open) this.activeTab = 0
    },
  },
  methods: {
    requiredRule(v) {
      return (!!v && String(v).trim().length > 0) || 'هذا الحقل مطلوب'
    },
  },
}
</script>

<style scoped>
/* Ensure generous horizontal breathing room between adjacent fields despite global .v-row { margin: 0 } */
.spacious-form-row :deep(> .v-col) {
  padding-inline: 10px !important;
  padding-block: 8px !important;
}

.clean-tabs {
  border-bottom: 1px solid rgba(var(--v-border-color), 0.16);
}

.clean-switches-list {
  display: flex;
  flex-direction: column;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  border-radius: 12px;
  overflow: hidden;
}

.clean-switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 16px;
  background: rgb(var(--v-theme-surface));
}

.clean-switch-row + .clean-switch-row {
  border-top: 1px solid rgba(var(--v-border-color), 0.12);
}

.gap-2 {
  gap: 8px;
}
</style>
