<template>
  <div class="external-calibrator-panel" dir="rtl">
    <!-- ── Header Banner ───────────────────────────────────────────── -->
    <v-card class="main-card pa-4 pa-md-5 rounded-xl border mb-5" elevation="0">
      <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
        <div class="d-flex align-center gap-3">
          <v-avatar size="48" color="deep-purple" variant="tonal" class="rounded-xl">
            <v-icon size="26">mdi-crosshairs-gps</v-icon>
          </v-avatar>
          <div>
            <h2 class="text-h6 font-weight-black text-on-surface mb-1">
              معايرة واختبار أوراق الوزارة المطبوعة خارجياً (External Sheet Calibrator)
            </h2>
            <p class="text-caption text-medium-emphasis mb-0">
              طابق شبكة الدوائر الـ 160 وعلامات الزوايا والباركود ودوائر الكنترول الـ 5 واختبر القراءة الحية بالذكاء الاصطناعي قبل تجميد القالب
            </p>
          </div>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <v-chip color="info" variant="tonal" size="small" class="font-weight-bold">
            <v-icon start size="14">mdi-vector-square</v-icon>
            4 علامات زاوية + QR/CODE128
          </v-chip>
          <v-chip color="success" variant="tonal" size="small" class="font-weight-bold">
            <v-icon start size="14">mdi-brain</v-icon>
            قراءة حية بـ YOLOv8 + CNN
          </v-chip>
          <v-chip color="error" variant="tonal" size="small" class="font-weight-bold">
            <v-icon start size="14">mdi-shield-alert-outline</v-icon>
            5 دوائر كنترول إدارية
          </v-chip>
        </div>
      </div>
    </v-card>

    <v-alert
      v-if="errorMsg"
      type="error"
      variant="tonal"
      rounded="xl"
      class="mb-4"
      closable
      @click:close="errorMsg = ''"
    >
      <div class="font-weight-bold">{{ errorMsg }}</div>
    </v-alert>

    <v-alert
      v-if="savedResult && savedResult.template_id"
      type="success"
      variant="tonal"
      rounded="xl"
      class="mb-4"
    >
      <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
        <div>
          <div class="font-weight-black text-subtitle-2">
            تم اعتماد وتجميد القالب الخارجي بنجاح في قاعدة البيانات (Template ID: #{{ savedResult.template_id }})
          </div>
          <div class="text-caption">
            بصمة الهندسة (Checksum):
            <code class="font-mono font-weight-bold">{{ savedResult.geometry_checksum }}</code>
            — جاهز الآن للاستخدام المباشر في التصحيح الآلي.
          </div>
        </div>
        <v-btn
          color="success"
          variant="flat"
          rounded="lg"
          size="small"
          class="font-weight-bold"
          prepend-icon="mdi-scanner"
          @click="openInScanner(savedResult.template_id)"
        >
          الذهاب مباشرة للمسح بهذا القالب
        </v-btn>
      </div>
    </v-alert>

    <v-row>
      <!-- ── Right Column: Configuration, Offsets & Upload ─────────── -->
      <v-col cols="12" lg="5">
        <v-card class="main-card pa-4 pa-md-5 rounded-xl border h-100" elevation="0">
          <div class="text-subtitle-1 font-weight-black mb-4 d-flex align-center gap-2">
            <v-icon color="primary" size="20">mdi-tune-variant</v-icon>
            1. إعدادات وهندسة الورقة الخارجية
          </div>

          <v-text-field
            v-model="form.name"
            label="اسم القالب المعاير *"
            variant="outlined"
            density="comfortable"
            rounded="lg"
            class="mb-3"
            prepend-inner-icon="mdi-file-certificate-outline"
            placeholder="مثال: ورقة إجابة الصف التاسع — اللغة الإنجليزية (50 سؤال)"
          />

          <v-row dense class="mb-2">
            <v-col cols="12" sm="4">
              <v-text-field
                v-model="form.version"
                label="الإصدار"
                variant="outlined"
                density="comfortable"
                rounded="lg"
                placeholder="1.0"
              />
            </v-col>
            <v-col cols="12" sm="8">
              <v-select
                v-model="form.preset"
                :items="presetOptions"
                item-title="title"
                item-value="value"
                label="نمط المعايرة الهندسية"
                variant="outlined"
                density="comfortable"
                rounded="lg"
              />
            </v-col>
          </v-row>

          <v-text-field
            v-model="form.description"
            label="وصف القالب والملاحظات التشغيلية"
            variant="outlined"
            density="comfortable"
            rounded="lg"
            class="mb-3"
          />

          <!-- Official Preset Architectural Breakdown -->
          <v-sheet
            v-if="form.preset === 'yemen_ministry_50q_ltr'"
            rounded="xl"
            class="pa-3 mb-4 border"
            style="background: rgba(var(--v-theme-primary), 0.04);"
          >
            <div class="text-caption font-weight-black text-primary mb-2 d-flex align-center gap-1">
              <v-icon size="16">mdi-check-decagram</v-icon>
              مواصفات القالب الرسمي المدمج (Yemen Ministry 50Q — A5 أفقي 210×148.5 مم)
            </div>
            <div class="d-flex flex-column gap-1 text-caption text-medium-emphasis">
              <div>• <strong>الكتلة 1 و 2:</strong> الأسئلة 1–20 (صح/خطأ True / False — 40 دائرة)</div>
              <div>• <strong>الكتلة 3 و 4:</strong> الأسئلة 21–50 (اختيار من متعدد 1–4 — 120 دائرة)</div>
              <div>• <strong>دوائر الكنترول الـ 5:</strong> غائب، غش، شغب، تلفون، أخرى</div>
              <div>• <strong>مرساة الاتجاه:</strong> QR أسفل اليمين + CODE128 أعلى الورقة (تصحيح تلقائي للورق المقلوب 180°)</div>
            </div>
          </v-sheet>

          <!-- Custom Grid Blocks Editor -->
          <div v-else class="mb-4">
            <v-row dense class="mb-2">
              <v-col cols="4">
                <v-select
                  v-model="form.paper_size"
                  :items="['A5', 'A4', 'B5', 'Custom']"
                  label="حجم الورق"
                  variant="outlined"
                  density="compact"
                  rounded="lg"
                />
              </v-col>
              <v-col cols="4">
                <v-text-field
                  v-model.number="form.paper_width_mm"
                  type="number"
                  label="العرض (مم)"
                  variant="outlined"
                  density="compact"
                  rounded="lg"
                />
              </v-col>
              <v-col cols="4">
                <v-text-field
                  v-model.number="form.paper_height_mm"
                  type="number"
                  label="الارتفاع (مم)"
                  variant="outlined"
                  density="compact"
                  rounded="lg"
                />
              </v-col>
            </v-row>

            <v-expansion-panels variant="accordion" class="mb-2">
              <v-expansion-panel rounded="lg" elevation="0" class="border">
                <v-expansion-panel-title class="text-caption font-weight-bold">
                  <v-icon start size="16" color="primary">mdi-grid</v-icon>
                  كتل الشبكة الهندسية (grid_blocks JSON)
                </v-expansion-panel-title>
                <v-expansion-panel-text>
                  <v-textarea
                    v-model="customJson.gridBlocks"
                    rows="6"
                    variant="outlined"
                    density="compact"
                    class="font-mono text-caption"
                    dir="ltr"
                    hide-details
                  />
                </v-expansion-panel-text>
              </v-expansion-panel>

              <v-expansion-panel rounded="lg" elevation="0" class="border mt-2">
                <v-expansion-panel-title class="text-caption font-weight-bold">
                  <v-icon start size="16" color="info">mdi-vector-square</v-icon>
                  علامات الزوايا الأربع (fiducial_marks JSON)
                </v-expansion-panel-title>
                <v-expansion-panel-text>
                  <v-textarea
                    v-model="customJson.fiducialMarks"
                    rows="5"
                    variant="outlined"
                    density="compact"
                    class="font-mono text-caption"
                    dir="ltr"
                    hide-details
                  />
                </v-expansion-panel-text>
              </v-expansion-panel>

              <v-expansion-panel rounded="lg" elevation="0" class="border mt-2">
                <v-expansion-panel-title class="text-caption font-weight-bold">
                  <v-icon start size="16" color="error">mdi-shield-alert-outline</v-icon>
                  دوائر الكنترول الإدارية (admin_status_bubbles JSON)
                </v-expansion-panel-title>
                <v-expansion-panel-text>
                  <v-textarea
                    v-model="customJson.adminBubbles"
                    rows="5"
                    variant="outlined"
                    density="compact"
                    class="font-mono text-caption"
                    dir="ltr"
                    hide-details
                  />
                </v-expansion-panel-text>
              </v-expansion-panel>
            </v-expansion-panels>
          </div>

          <!-- Precision Millimeter Micro-Nudge Controls -->
          <v-expansion-panels variant="accordion" class="mb-4">
            <v-expansion-panel rounded="xl" elevation="0" class="border">
              <v-expansion-panel-title class="text-caption font-weight-black">
                <div class="d-flex align-center justify-space-between w-100 pe-2">
                  <span class="d-flex align-center gap-1">
                    <v-icon size="16" color="deep-purple">mdi-axis-arrow</v-icon>
                    ضبط دقيق بالمليمتر (تعويض إزاحة المطبعة)
                  </span>
                  <v-chip
                    v-if="hasCustomOffsets"
                    size="x-small"
                    color="deep-purple"
                    variant="tonal"
                    class="font-mono font-weight-bold"
                  >
                    معدّل
                  </v-chip>
                </div>
              </v-expansion-panel-title>
              <v-expansion-panel-text>
                <div class="text-caption text-medium-emphasis mb-3">
                  إذا انزاحت طبعة المطبعة بجزء من المليمتر، عدّل الإزاحة هنا واضغط «معاينة» حتى تتمركز علامة (+) في منتصف كل دائرة تماماً.
                </div>

                <v-row dense>
                  <v-col cols="6">
                    <v-text-field
                      v-model.number="offsets.offset_x_mm"
                      type="number"
                      step="0.2"
                      min="-8"
                      max="8"
                      label="إزاحة الإجابات X (مم)"
                      variant="outlined"
                      density="compact"
                      rounded="lg"
                    />
                  </v-col>
                  <v-col cols="6">
                    <v-text-field
                      v-model.number="offsets.offset_y_mm"
                      type="number"
                      step="0.2"
                      min="-8"
                      max="8"
                      label="إزاحة الإجابات Y (مم)"
                      variant="outlined"
                      density="compact"
                      rounded="lg"
                    />
                  </v-col>
                  <v-col cols="6">
                    <v-text-field
                      v-model.number="offsets.admin_offset_x_mm"
                      type="number"
                      step="0.2"
                      min="-8"
                      max="8"
                      label="إزاحة دوائر الكنترول X (مم)"
                      variant="outlined"
                      density="compact"
                      rounded="lg"
                    />
                  </v-col>
                  <v-col cols="6">
                    <v-text-field
                      v-model.number="offsets.admin_offset_y_mm"
                      type="number"
                      step="0.2"
                      min="-8"
                      max="8"
                      label="إزاحة دوائر الكنترول Y (مم)"
                      variant="outlined"
                      density="compact"
                      rounded="lg"
                    />
                  </v-col>
                  <v-col cols="12">
                    <v-slider
                      v-model="offsets.radius_delta_mm"
                      :min="-0.5"
                      :max="0.5"
                      :step="0.1"
                      color="deep-purple"
                      thumb-label
                      hide-details
                      label="تعديل نصف قطر الدائرة (مم)"
                    />
                  </v-col>
                </v-row>

                <div class="d-flex justify-end mt-2">
                  <v-btn
                    size="x-small"
                    variant="text"
                    color="grey-darken-1"
                    prepend-icon="mdi-restore"
                    @click="resetOffsets"
                  >
                    تصفير جميع الإزاحات
                  </v-btn>
                </div>
              </v-expansion-panel-text>
            </v-expansion-panel>
          </v-expansion-panels>

          <v-divider class="my-4" />

          <!-- Sample Sheet Upload -->
          <div class="text-subtitle-1 font-weight-black mb-2 d-flex align-center gap-2">
            <v-icon color="primary" size="20">mdi-image-search-outline</v-icon>
            2. رفع ورقة فارغة أو عينة محلولة للاختبار الحي
          </div>

          <v-file-input
            v-model="selectedFiles"
            label="اختر صورة ورقة الوزارة (JPG / PNG / TIFF)"
            accept="image/*,.tif,.tiff"
            variant="outlined"
            density="comfortable"
            rounded="lg"
            prepend-icon=""
            prepend-inner-icon="mdi-cloud-upload-outline"
            show-size
            clearable
            hint="ارفع ورقة محلولة أو فارغة — سيقوم المحرك بتسوية الورقة وقراءة جميع الإجابات الـ 50 والباركود ودوائر الكنترول"
            persistent-hint
            class="mb-2"
          />

          <v-switch
            v-model="runLiveTestRead"
            color="success"
            density="compact"
            hide-details
            class="mb-4"
            label="تشغيل اختبار قراءة حيّ بالذكاء الاصطناعي (قراءة 50 سؤال + QR + دوائر الكنترول)"
          />

          <div class="d-flex flex-column gap-2 mt-2">
            <v-btn
              color="primary"
              variant="flat"
              size="large"
              rounded="xl"
              block
              class="font-weight-black"
              prepend-icon="mdi-eye-check-outline"
              :loading="loadingPreview"
              :disabled="loadingSave"
              @click="runCalibration(false)"
            >
              معايرة واختبار القراءة الحية على الورقة
            </v-btn>

            <v-btn
              color="success"
              variant="tonal"
              size="large"
              rounded="xl"
              block
              class="font-weight-black"
              prepend-icon="mdi-lock-check-outline"
              :loading="loadingSave"
              :disabled="loadingPreview || !form.name.trim()"
              @click="runCalibration(true)"
            >
              اعتماد وتجميد القالب في النظام (Lock & Save)
            </v-btn>
          </div>
        </v-card>
      </v-col>

      <!-- ── Left Column: Live Overlay Verification & Summary ──────── -->
      <v-col cols="12" lg="7">
        <v-card class="main-card pa-4 pa-md-5 rounded-xl border h-100" elevation="0">
          <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-4">
            <div class="text-subtitle-1 font-weight-black d-flex align-center gap-2">
              <v-icon color="success" size="20">mdi-target</v-icon>
              3. التحقق البصري الدقيق من العلامات والمطابقة
            </div>

            <div v-if="calibrationResult" class="d-flex align-center gap-2">
              <v-btn
                v-if="calibrationResult.preview_b64"
                size="small"
                variant="tonal"
                color="primary"
                rounded="lg"
                prepend-icon="mdi-magnify-plus-outline"
                class="font-weight-bold"
                @click="zoomDialog = true"
              >
                تكبير الصورة
              </v-btn>
              <v-btn
                size="small"
                variant="outlined"
                rounded="lg"
                prepend-icon="mdi-content-copy"
                class="font-weight-bold"
                @click="copyManifestJson"
              >
                {{ copiedJson ? 'تم النسخ' : 'نسخ JSON الهندسي' }}
              </v-btn>
            </div>
          </div>

          <!-- Empty State Guidance -->
          <div
            v-if="!calibrationResult && !loadingPreview && !loadingSave"
            class="empty-preview-box rounded-xl pa-8 text-center d-flex flex-column align-center justify-center"
          >
            <v-avatar size="64" color="deep-purple" variant="tonal" class="mb-4">
              <v-icon size="34">mdi-file-find-outline</v-icon>
            </v-avatar>
            <div class="text-subtitle-1 font-weight-black mb-2">
              جاهز لمعايرة واختبار الورقة الرسمية
            </div>
            <p class="text-body-2 text-medium-emphasis mb-4" style="max-width: 500px;">
              ارفع صورة ورقة الوزارة واضغط <strong>«معايرة واختبار القراءة الحية»</strong> ليقوم المحرك بتحديد الزوايا الأربع وفك الـ QR والباركود ورسم علامات الدقة فوق كل دائرة وقراءة جميع الإجابات الـ 50 أمام عينك فوراً.
            </p>
            <div class="d-flex flex-wrap justify-center gap-2">
              <v-chip size="small" color="success" variant="tonal" class="font-weight-bold">
                ● أخضر = إجابة مقروءة ومؤكدة
              </v-chip>
              <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold">
                ● أزرق (+) = دائرة فارغة ضمن الشبكة
              </v-chip>
              <v-chip size="small" color="warning" variant="tonal" class="font-weight-bold">
                ● برتقالي (×) = شطب أو شك يحتاج مراجعة
              </v-chip>
              <v-chip size="small" color="error" variant="tonal" class="font-weight-bold">
                ● أحمر = دوائر الكنترول الـ 5
              </v-chip>
              <v-chip size="small" color="info" variant="tonal" class="font-weight-bold">
                ■ سماوي = الزوايا الأربع + QR/CODE128
              </v-chip>
            </div>
          </div>

          <!-- Loading Skeleton -->
          <div
            v-else-if="loadingPreview || loadingSave"
            class="py-16 text-center d-flex flex-column align-center justify-center"
          >
            <v-progress-circular indeterminate color="primary" size="48" class="mb-3" />
            <div class="text-subtitle-2 font-weight-bold">
              جاري محاذاة الزوايا الأربع وفك الباركود وتشغيل الذكاء الاصطناعي (YOLOv8 / CNN) على الورقة...
            </div>
          </div>

          <!-- Calibration Results -->
          <template v-else-if="calibrationResult">
            <!-- Summary KPIs -->
            <v-row dense class="mb-4">
              <v-col cols="6" sm="3">
                <div class="metric-mini pa-3 rounded-xl border text-center">
                  <div class="text-caption text-medium-emphasis font-weight-bold">عدد الأسئلة</div>
                  <div class="text-h6 font-weight-black text-primary font-mono">
                    {{ calibrationResult.total_questions }}
                  </div>
                </div>
              </v-col>
              <v-col cols="6" sm="3">
                <div class="metric-mini pa-3 rounded-xl border text-center">
                  <div class="text-caption text-medium-emphasis font-weight-bold">دوائر الإجابة</div>
                  <div class="text-h6 font-weight-black text-success font-mono">
                    {{ totalAnswerBubbles }}
                  </div>
                </div>
              </v-col>
              <v-col cols="6" sm="3">
                <div class="metric-mini pa-3 rounded-xl border text-center">
                  <div class="text-caption text-medium-emphasis font-weight-bold">دوائر الكنترول</div>
                  <div class="text-h6 font-weight-black text-error font-mono">
                    {{ calibrationResult.admin_bubbles_count }}
                  </div>
                </div>
              </v-col>
              <v-col cols="6" sm="3">
                <div class="metric-mini pa-3 rounded-xl border text-center">
                  <div class="text-caption text-medium-emphasis font-weight-bold">بصمة الهندسة</div>
                  <div class="text-caption font-weight-black font-mono text-truncate mt-1" :title="calibrationResult.geometry_checksum">
                    {{ shortChecksum }}
                  </div>
                </div>
              </v-col>
            </v-row>

            <!-- Preview Image with Exact Legend -->
            <div v-if="calibrationResult.preview_b64" class="preview-frame rounded-xl border pa-2 mb-4">
              <v-img
                :src="calibrationResult.preview_b64"
                max-height="500"
                contain
                class="rounded-lg bg-grey-lighten-4 cursor-pointer"
                @click="zoomDialog = true"
              />
              <div class="d-flex flex-wrap align-center justify-center gap-3 mt-2 pt-2 border-t text-caption font-weight-bold">
                <span class="text-success">● أخضر: إجابة مقروءة</span>
                <span class="text-primary">● أزرق (+): دائرة فارغة</span>
                <span class="text-warning">● برتقالي (×): مراجعة/شطب</span>
                <span class="text-error">● أحمر: كنترول (غائب/غش/شغب/تلفون/أخرى)</span>
                <span class="text-info">■ سماوي: الزوايا الأربع + QR/الباركود</span>
              </div>
            </div>

            <v-alert v-else type="info" variant="tonal" rounded="xl" class="mb-4" density="compact">
              تم توليد خريطة الإحداثيات الهندسية بنجاح دون صورة مرفقة. ارفع صورة عينة من الورقة في العمود الأيمن لمشاهدة التطابق البصري والقراءة الحية.
            </v-alert>

            <!-- Collapsible Technical Manifest -->
            <v-expansion-panels variant="accordion">
              <v-expansion-panel rounded="xl" elevation="0" class="border">
                <v-expansion-panel-title class="text-caption font-weight-black">
                  <v-icon start size="16" color="primary">mdi-code-json</v-icon>
                  عرض المواصفة الهندسية الكاملة (Template Manifest JSON)
                </v-expansion-panel-title>
                <v-expansion-panel-text>
                  <pre class="manifest-pre rounded-lg pa-3 font-mono text-caption" dir="ltr">{{ formattedManifest }}</pre>
                </v-expansion-panel-text>
              </v-expansion-panel>
            </v-expansion-panels>
          </template>
        </v-card>
      </v-col>
    </v-row>

    <!-- ── Section 4: Live Dry-Run Reading Results (Full Width) ────── -->
    <v-card
      v-if="testRead"
      class="main-card pa-4 pa-md-5 rounded-xl border mt-5"
      elevation="0"
    >
      <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3 mb-4 pb-3 border-b">
        <div class="d-flex align-center gap-2">
          <v-avatar size="38" color="success" variant="tonal" class="rounded-lg">
            <v-icon size="22">mdi-clipboard-check-outline</v-icon>
          </v-avatar>
          <div>
            <h3 class="text-subtitle-1 font-weight-black mb-0">
              4. نتائج القراءة الحية للورقة المرفوعة (اختبار فعلي بمحرك الذكاء الاصطناعي)
            </h3>
            <div class="text-caption text-medium-emphasis">
              قارن هذه النتائج مباشرة مع ورقتك الأصلية للتحقق من الدقة 100% قبل اعتماد القالب
            </div>
          </div>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <v-chip color="primary" variant="tonal" size="small" class="font-mono font-weight-bold">
            <v-icon start size="14">mdi-timer-outline</v-icon>
            الزمن الكلي: {{ testRead.processing_ms }} ms
          </v-chip>
          <v-chip color="indigo" variant="tonal" size="small" class="font-mono font-weight-bold">
            <v-icon start size="14">mdi-brain</v-icon>
            قصاصات AI: {{ testRead.crops_sent_to_ai }}
          </v-chip>
          <v-chip color="success" variant="tonal" size="small" class="font-mono font-weight-bold">
            <v-icon start size="14">mdi-shield-check</v-icon>
            متوسط الثقة: {{ testRead.summary?.avg_confidence_pct || 0 }}%
          </v-chip>
        </div>
      </div>

      <!-- Identity (QR / CODE128) + 5 Control Bubbles Strip -->
      <v-row dense class="mb-4">
        <v-col cols="12" md="6">
          <v-sheet rounded="xl" class="pa-3 border h-100" style="background: rgba(var(--v-theme-info), 0.04);">
            <div class="text-caption font-weight-black text-info mb-2 d-flex align-center gap-1">
              <v-icon size="16">mdi-qrcode-scan</v-icon>
              الهوية والباركود المقروء من الورقة
            </div>
            <div class="d-flex flex-wrap gap-2">
              <v-chip
                size="small"
                :color="parsedBarcode.qr_raw ? 'success' : 'grey'"
                variant="tonal"
                class="font-mono font-weight-bold"
              >
                QR: {{ parsedBarcode.qr_raw || 'لم يُقرأ' }}
              </v-chip>
              <v-chip
                size="small"
                :color="parsedBarcode.barcode_raw ? 'success' : 'grey'"
                variant="tonal"
                class="font-mono font-weight-bold"
              >
                CODE128: {{ parsedBarcode.barcode_raw || 'لم يُقرأ' }}
              </v-chip>
              <v-chip
                v-if="parsedBarcode.secret_code"
                size="small"
                color="primary"
                variant="flat"
                class="font-mono font-weight-bold"
              >
                الرقم السري: {{ parsedBarcode.secret_code }}
              </v-chip>
              <v-chip
                v-if="parsedBarcode.serial_number"
                size="small"
                color="deep-purple"
                variant="tonal"
                class="font-mono font-weight-bold"
              >
                التسلسلي: {{ parsedBarcode.serial_number }}
              </v-chip>
            </div>
            <div v-if="testRead.timings" class="text-caption text-medium-emphasis font-mono mt-2">
              محاذاة: {{ testRead.timings.alignment_ms || 0 }}ms • تقطيع: {{ testRead.timings.crop_ms || 0 }}ms • AI: {{ testRead.timings.ai_inference_ms || 0 }}ms • قرار: {{ testRead.timings.decision_ms || 0 }}ms
            </div>
          </v-sheet>
        </v-col>

        <v-col cols="12" md="6">
          <v-sheet rounded="xl" class="pa-3 border h-100" style="background: rgba(var(--v-theme-error), 0.03);">
            <div class="text-caption font-weight-black text-error mb-2 d-flex align-center justify-space-between">
              <span class="d-flex align-center gap-1">
                <v-icon size="16">mdi-shield-alert-outline</v-icon>
                حالة دوائر الكنترول الإدارية الخمس
              </span>
              <v-chip
                size="x-small"
                :color="testRead.admin_status?.has_admin_flag ? 'error' : 'success'"
                variant="flat"
                class="font-weight-bold"
              >
                {{ testRead.admin_status?.has_admin_flag ? 'توجد حالة كنترول محددة!' : 'سليم — لا توجد حالة غياب/غش' }}
              </v-chip>
            </div>
            <div class="d-flex flex-wrap gap-2">
              <v-chip
                v-for="(info, lbl) in adminDetails"
                :key="lbl"
                size="small"
                :color="info.marked ? 'error' : 'grey'"
                :variant="info.marked ? 'flat' : 'tonal'"
                class="font-weight-bold"
              >
                <v-icon start size="14">{{ info.marked ? 'mdi-alert-circle' : 'mdi-check-circle-outline' }}</v-icon>
                {{ lbl }}
                <span class="ms-1 font-mono text-caption">({{ Math.round((info.darkness || 0) * 100) }}%)</span>
              </v-chip>
            </div>
          </v-sheet>
        </v-col>
      </v-row>

      <!-- Live Reading Summary KPIs & Filter -->
      <div class="d-flex flex-wrap align-center justify-space-between gap-2 mb-3">
        <div class="d-flex flex-wrap gap-2">
          <v-btn
            size="small"
            rounded="lg"
            :color="questionFilter === 'all' ? 'primary' : 'grey'"
            :variant="questionFilter === 'all' ? 'flat' : 'tonal'"
            class="font-weight-bold"
            @click="questionFilter = 'all'"
          >
            الكل ({{ testRead.summary?.total_questions || 0 }})
          </v-btn>
          <v-btn
            size="small"
            rounded="lg"
            :color="questionFilter === 'answered' ? 'success' : 'grey'"
            :variant="questionFilter === 'answered' ? 'flat' : 'tonal'"
            class="font-weight-bold"
            @click="questionFilter = 'answered'"
          >
            مقروءة بثقة ({{ testRead.summary?.answered_count || 0 }})
          </v-btn>
          <v-btn
            size="small"
            rounded="lg"
            :color="questionFilter === 'blank' ? 'secondary' : 'grey'"
            :variant="questionFilter === 'blank' ? 'flat' : 'tonal'"
            class="font-weight-bold"
            @click="questionFilter = 'blank'"
          >
            فارغة ({{ testRead.summary?.blank_count || 0 }})
          </v-btn>
          <v-btn
            size="small"
            rounded="lg"
            :color="questionFilter === 'review' ? 'warning' : 'grey'"
            :variant="questionFilter === 'review' ? 'flat' : 'tonal'"
            class="font-weight-bold"
            @click="questionFilter = 'review'"
          >
            تحتاج مراجعة ({{ testRead.summary?.review_count || 0 }})
          </v-btn>
        </div>

        <v-btn-toggle v-model="answersViewMode" mandatory density="compact" rounded="lg" color="primary">
          <v-btn value="grid" size="small" prepend-icon="mdi-view-grid-outline">شبكة سريعة</v-btn>
          <v-btn value="table" size="small" prepend-icon="mdi-table">تفاصيل الكثافة والذكاء</v-btn>
        </v-btn-toggle>
      </div>

      <!-- Compact 50-Question Visual Grid -->
      <div v-if="answersViewMode === 'grid'" class="answers-grid">
        <div
          v-for="q in filteredQuestions"
          :key="q.question_id"
          class="answer-pill pa-2 rounded-lg border d-flex align-center justify-space-between"
          :class="{
            'pill-answered': q.selected && !q.needs_review,
            'pill-review': q.needs_review,
            'pill-blank': !q.selected && !q.needs_review,
          }"
        >
          <span class="text-caption font-weight-black font-mono text-medium-emphasis">Q{{ q.question_id }}</span>
          <v-chip
            size="x-small"
            :color="q.needs_review ? 'warning' : (q.selected ? 'success' : 'grey')"
            :variant="q.selected || q.needs_review ? 'flat' : 'tonal'"
            class="font-weight-black font-mono"
          >
            {{ q.selected || (q.needs_review ? 'مراجعة!' : 'فارغ') }}
          </v-chip>
          <span class="text-caption font-mono text-medium-emphasis" style="font-size: 10px;">
            {{ q.confidence_pct }}%
          </span>
        </div>
      </div>

      <!-- Detailed Physics & AI Classification Table -->
      <v-table v-else density="compact" class="rounded-xl border">
        <thead>
          <tr>
            <th class="text-right font-weight-black">السؤال</th>
            <th class="text-center font-weight-black">الإجابة المقروءة</th>
            <th class="text-center font-weight-black">الحالة</th>
            <th class="text-center font-weight-black">ثقة القرار</th>
            <th class="text-right font-weight-black">تفصيل كل خيار (الكثافة الفيزيائية + تصنيف YOLOv8/CNN)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="q in filteredQuestions" :key="q.question_id">
            <td class="font-mono font-weight-black">Q{{ q.question_id }}</td>
            <td class="text-center">
              <v-chip
                size="x-small"
                :color="q.needs_review ? 'warning' : (q.selected ? 'success' : 'grey')"
                variant="flat"
                class="font-weight-black font-mono"
              >
                {{ q.selected || 'فارغ' }}
              </v-chip>
            </td>
            <td class="text-center text-caption">
              <span v-if="q.needs_review" class="text-warning font-weight-bold">
                مراجعة ({{ q.reason_code || q.bubble_state }})
              </span>
              <span v-else-if="q.selected" class="text-success font-weight-bold">مؤكد</span>
              <span v-else class="text-medium-emphasis">فارغ</span>
            </td>
            <td class="text-center font-mono text-caption font-weight-bold">
              {{ q.confidence_pct }}%
            </td>
            <td>
              <div class="d-flex flex-wrap gap-1 py-1">
                <v-chip
                  v-for="ch in q.choices"
                  :key="ch.label"
                  size="x-small"
                  :color="ch.is_selected ? 'success' : (ch.ai_state === 'crossed' ? 'warning' : 'grey')"
                  :variant="ch.is_selected ? 'flat' : 'tonal'"
                  class="font-mono"
                >
                  {{ ch.label }}: {{ ch.density_pct }}% [{{ ch.ai_state }}]
                </v-chip>
              </div>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <!-- Fullscreen Zoom Dialog -->
    <v-dialog v-model="zoomDialog" max-width="1360">
      <v-card rounded="xl" class="pa-3">
        <div class="d-flex align-center justify-space-between px-2 pb-2 mb-2 border-b">
          <div class="text-subtitle-2 font-weight-black">
            معاينة مكبرة عالية الدقة للعلامات الهندسية والقراءة الحية — {{ form.name }}
          </div>
          <v-btn icon="mdi-close" variant="text" size="small" @click="zoomDialog = false" />
        </div>
        <v-img
          v-if="calibrationResult?.preview_b64"
          :src="calibrationResult.preview_b64"
          max-height="82vh"
          contain
          class="rounded-lg bg-grey-lighten-4"
        />
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { useRouter } from 'vue-router'
import { omrTemplatesAPI } from '@/services/omr/endpoints'

const emit = defineEmits(['saved'])
const router = useRouter()

const presetOptions = [
  {
    title: 'القالب الرسمي المدمج — وزارة التربية والتعليم (50 سؤال A5 أفقي)',
    value: 'yemen_ministry_50q_ltr',
  },
  {
    title: 'معايرة مخصصة لورقة خارجية جديدة (Custom Grid Blocks)',
    value: 'custom',
  },
]

const form = reactive({
  name: 'ورقة إجابة الوزارة الرسمية — الصف التاسع (50 سؤال)',
  version: '1.0',
  description: 'قالب خارجي معاير هندسياً على ورقة وزارة التربية والتعليم المطبوعة خارجياً',
  preset: 'yemen_ministry_50q_ltr',
  paper_size: 'A5',
  paper_width_mm: 210.0,
  paper_height_mm: 148.5,
})

const offsets = reactive({
  offset_x_mm: 0.0,
  offset_y_mm: 0.0,
  admin_offset_x_mm: 0.0,
  admin_offset_y_mm: 0.0,
  radius_delta_mm: 0.0,
})

const customJson = reactive({
  gridBlocks: JSON.stringify(
    [
      {
        start_question: 1,
        rows: 10,
        start_y_mm: 24.0,
        end_y_mm: 77.82,
        choice_labels: ['T', 'F'],
        choice_xs_mm: [22.2, 30.2],
      },
    ],
    null,
    2
  ),
  fiducialMarks: JSON.stringify(
    [
      { id: 'TL', x_mm: 5.25, y_mm: 5.25, width_mm: 5.5, height_mm: 5.5 },
      { id: 'TR', x_mm: 199.25, y_mm: 5.25, width_mm: 5.5, height_mm: 5.5 },
      { id: 'BL', x_mm: 5.25, y_mm: 137.75, width_mm: 5.5, height_mm: 5.5 },
      { id: 'BR', x_mm: 199.25, y_mm: 137.75, width_mm: 5.5, height_mm: 5.5 },
    ],
    null,
    2
  ),
  adminBubbles: JSON.stringify(
    [
      { code: 'ABSENT', label: 'غائب', cx_mm: 194.0, cy_mm: 98.5, radius_mm: 2.2 },
      { code: 'CHEATING', label: 'غش', cx_mm: 183.5, cy_mm: 98.5, radius_mm: 2.2 },
      { code: 'DISRUPTION', label: 'شغب', cx_mm: 173.0, cy_mm: 98.5, radius_mm: 2.2 },
      { code: 'PHONE', label: 'تلفون', cx_mm: 162.5, cy_mm: 98.5, radius_mm: 2.2 },
      { code: 'OTHER', label: 'أخرى', cx_mm: 152.0, cy_mm: 98.5, radius_mm: 2.2 },
    ],
    null,
    2
  ),
})

const selectedFiles = ref(null)
const runLiveTestRead = ref(true)
const loadingPreview = ref(false)
const loadingSave = ref(false)
const errorMsg = ref('')
const calibrationResult = ref(null)
const savedResult = ref(null)
const zoomDialog = ref(false)
const copiedJson = ref(false)
const questionFilter = ref('all')
const answersViewMode = ref('grid')

const singleFile = computed(() => {
  if (!selectedFiles.value) return null
  if (Array.isArray(selectedFiles.value)) return selectedFiles.value[0] || null
  return selectedFiles.value
})

const hasCustomOffsets = computed(() => {
  return (
    Math.abs(Number(offsets.offset_x_mm || 0)) > 1e-4 ||
    Math.abs(Number(offsets.offset_y_mm || 0)) > 1e-4 ||
    Math.abs(Number(offsets.admin_offset_x_mm || 0)) > 1e-4 ||
    Math.abs(Number(offsets.admin_offset_y_mm || 0)) > 1e-4 ||
    Math.abs(Number(offsets.radius_delta_mm || 0)) > 1e-4
  )
})

const totalAnswerBubbles = computed(() => {
  const qs =
    calibrationResult.value?.template_data?.mcq_questions ||
    calibrationResult.value?.template_data?.questions
  if (!Array.isArray(qs)) return 0
  return qs.reduce((acc, q) => acc + (Array.isArray(q.choices) ? q.choices.length : 0), 0)
})

const shortChecksum = computed(() => {
  const cs = calibrationResult.value?.geometry_checksum || ''
  return cs ? cs.slice(0, 14) + '…' : '—'
})

const formattedManifest = computed(() => {
  if (!calibrationResult.value?.template_data) return ''
  return JSON.stringify(calibrationResult.value.template_data, null, 2)
})

const testRead = computed(() => calibrationResult.value?.test_read || null)
const parsedBarcode = computed(() => testRead.value?.parsed_barcode || {})
const adminDetails = computed(() => testRead.value?.admin_status?.details || {})

const filteredQuestions = computed(() => {
  const list = testRead.value?.questions || []
  if (questionFilter.value === 'answered') {
    return list.filter((q) => q.selected && !q.needs_review)
  }
  if (questionFilter.value === 'blank') {
    return list.filter((q) => !q.selected && !q.needs_review)
  }
  if (questionFilter.value === 'review') {
    return list.filter((q) => q.needs_review)
  }
  return list
})

function resetOffsets() {
  offsets.offset_x_mm = 0.0
  offsets.offset_y_mm = 0.0
  offsets.admin_offset_x_mm = 0.0
  offsets.admin_offset_y_mm = 0.0
  offsets.radius_delta_mm = 0.0
}

function buildFormData(shouldSave) {
  const fd = new FormData()
  fd.append('name', form.name.trim() || 'قالب خارجي معاير — وزارة التربية والتعليم')
  fd.append('version', form.version.trim() || '1.0')
  fd.append('description', form.description.trim() || 'قالب خارجي معاير عبر الشبكة الهندسية')
  fd.append('save', shouldSave ? 'true' : 'false')
  fd.append('lock', shouldSave ? 'true' : 'false')
  fd.append('run_test_read', runLiveTestRead.value ? 'true' : 'false')

  fd.append('offset_x_mm', String(Number(offsets.offset_x_mm || 0)))
  fd.append('offset_y_mm', String(Number(offsets.offset_y_mm || 0)))
  fd.append('admin_offset_x_mm', String(Number(offsets.admin_offset_x_mm || 0)))
  fd.append('admin_offset_y_mm', String(Number(offsets.admin_offset_y_mm || 0)))
  fd.append('radius_delta_mm', String(Number(offsets.radius_delta_mm || 0)))

  if (form.preset === 'yemen_ministry_50q_ltr') {
    fd.append('preset', 'yemen_ministry_50q_ltr')
  } else {
    JSON.parse(customJson.gridBlocks)
    JSON.parse(customJson.fiducialMarks)
    JSON.parse(customJson.adminBubbles)
    fd.append('paper_size', form.paper_size)
    fd.append('paper_width_mm', String(form.paper_width_mm))
    fd.append('paper_height_mm', String(form.paper_height_mm))
    fd.append('grid_blocks', customJson.gridBlocks)
    fd.append('fiducial_marks', customJson.fiducialMarks)
    fd.append('admin_status_bubbles', customJson.adminBubbles)
  }

  if (singleFile.value) {
    fd.append('file', singleFile.value)
  }
  return fd
}

async function runCalibration(shouldSave) {
  errorMsg.value = ''
  if (shouldSave) {
    loadingSave.value = true
  } else {
    loadingPreview.value = true
  }

  try {
    const fd = buildFormData(shouldSave)
    const res = await omrTemplatesAPI.calibrateExternal(fd)
    const data = res?.data ?? res
    calibrationResult.value = data
    if (shouldSave && data?.template_id) {
      savedResult.value = data
      emit('saved', data)
    }
  } catch (err) {
    if (err instanceof SyntaxError) {
      errorMsg.value = 'خطأ في تنسيق JSON لكتل الشبكة المخصصة. يرجى مراجعة الأقواس والفواصل.'
    } else {
      errorMsg.value =
        err?.response?.data?.detail ||
        err?.response?.data?.error ||
        err?.message ||
        'تعذر تنفيذ المعايرة على الخادم. تأكد من اتصالك وصلاحية الدخول.'
    }
  } finally {
    loadingPreview.value = false
    loadingSave.value = false
  }
}

async function copyManifestJson() {
  if (!formattedManifest.value) return
  try {
    await navigator.clipboard.writeText(formattedManifest.value)
    copiedJson.value = true
    setTimeout(() => {
      copiedJson.value = false
    }, 2000)
  } catch (_) {
    // Clipboard unavailable
  }
}

function openInScanner(templateId) {
  router.push({ path: '/omr-scanner', query: { template_id: templateId } })
}
</script>

<style scoped>
.external-calibrator-panel {
  direction: rtl;
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border-color: rgba(var(--v-border-color), 0.14) !important;
}

.empty-preview-box {
  min-height: 360px;
  border: 2px dashed rgba(var(--v-border-color), 0.28);
  background: rgba(var(--v-theme-surface-variant), 0.08);
}

.metric-mini {
  background: rgba(var(--v-theme-surface-variant), 0.1);
  border-color: rgba(var(--v-border-color), 0.14) !important;
}

.preview-frame {
  background: rgba(var(--v-theme-surface-variant), 0.06);
  border-color: rgba(var(--v-border-color), 0.16) !important;
}

.answers-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(128px, 1fr));
  gap: 8px;
}

.answer-pill {
  transition: transform 0.15s ease;
}

.pill-answered {
  background: rgba(var(--v-theme-success), 0.06);
  border-color: rgba(var(--v-theme-success), 0.28) !important;
}

.pill-review {
  background: rgba(var(--v-theme-warning), 0.09);
  border-color: rgba(var(--v-theme-warning), 0.42) !important;
}

.pill-blank {
  background: rgba(var(--v-theme-surface-variant), 0.08);
  border-color: rgba(var(--v-border-color), 0.16) !important;
}

.manifest-pre {
  max-height: 280px;
  overflow: auto;
  background: rgba(15, 23, 42, 0.92);
  color: #e2e8f0;
  font-size: 11px;
  line-height: 1.45;
}

.font-mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
</style>
