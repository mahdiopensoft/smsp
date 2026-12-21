<template>
  <div class="omr-model-arena pa-4 pa-md-6" dir="rtl">
    <!-- ── Header ──────────────────────────────────────────────────── -->
    <v-card class="main-card pa-4 pa-md-5 rounded-2xl border mb-5" elevation="0">
      <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
        <div class="d-flex align-center gap-3">
          <v-avatar size="48" color="primary" variant="tonal" class="rounded-lg">
            <v-icon size="26">mdi-flask-outline</v-icon>
          </v-avatar>
          <div>
            <h2 class="text-h6 font-weight-black mb-1">
              مختبر مقارنة النماذج الخام للمطورين (Raw Model Arena: YOLOv8 vs ResNet CNN v5)
            </h2>
            <p class="text-caption text-medium-emphasis mb-0">
              اختبار معزول 100% بدون صمامات أمان وبدون أي تعديل على نظام الإنتاج — يعرض القصاصات الحقيقية التي رآها كل نموذج وحكمه الخام ونقاط الاختلاف بدقة
            </p>
          </div>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <v-chip label color="info" variant="tonal" size="small" class="font-weight-regular">
            <v-icon start size="14">mdi-shield-off-outline</v-icon>
            خام بلا صمامات أمان (Raw Output)
          </v-chip>
          <v-chip label color="secondary" variant="tonal" size="small" class="font-weight-regular">
            <v-icon start size="14">mdi-eye-outline</v-icon>
            يعرض الصور الفعلية + Grad-CAM
          </v-chip>
        </div>
      </div>
    </v-card>

    <!-- ── Controls & Upload Bar ───────────────────────────────────── -->
    <v-card class="main-card pa-4 pa-md-5 rounded-2xl border mb-5" elevation="0">
      <v-row dense class="align-center">
        <v-col cols="12" md="3">
          <v-select
            v-model="mode"
            :items="modeOptions"
            item-title="title"
            item-value="value"
            label="وضع الاختبار"
            variant="outlined"
            density="comfortable"
            rounded="lg"
            hide-details
          />
        </v-col>

        <v-col v-if="mode === 'sheet'" cols="12" sm="6" md="3">
          <v-select
            v-model="selectedTemplateId"
            :items="templateOptions"
            item-title="title"
            item-value="value"
            label="قالب الورقة (Template)"
            variant="outlined"
            density="comfortable"
            rounded="lg"
            hide-details
          />
        </v-col>

        <v-col v-if="mode === 'sheet'" cols="12" sm="6" md="2">
          <v-select
            v-model="scope"
            :items="scopeOptions"
            item-title="title"
            item-value="value"
            label="نطاق الدوائر"
            variant="outlined"
            density="comfortable"
            rounded="lg"
            hide-details
          />
        </v-col>

        <v-col cols="12" sm="6" :md="mode === 'sheet' ? 2 : 3">
          <v-select
            v-model="includeGradcam"
            :items="gradcamOptions"
            item-title="title"
            item-value="value"
            label="Grad-CAM"
            variant="outlined"
            density="comfortable"
            rounded="lg"
            hide-details
          />
        </v-col>

        <v-col cols="12" :md="mode === 'sheet' ? 2 : 6">
          <v-file-input
            v-model="selectedFiles"
            :multiple="mode === 'crops'"
            :accept="mode === 'sheet' ? 'image/*,application/pdf,.pdf,.tif,.tiff' : 'image/*,.tif,.tiff'"
            :label="mode === 'sheet' ? 'صورة أو PDF الورقة' : 'ارفع قصاصة دائرة أو عدة قصاصات (حتى 50)'"
            variant="outlined"
            density="comfortable"
            rounded="lg"
            prepend-icon=""
            prepend-inner-icon="mdi-cloud-upload-outline"
            show-size
            clearable
            hide-details
          />
        </v-col>
      </v-row>

      <div class="d-flex align-center justify-space-between flex-wrap gap-3 mt-4 pt-3 border-t">
        <div class="text-caption text-medium-emphasis">
          <v-icon size="15" color="info" class="me-1">mdi-information-outline</v-icon>
          هذا المختبر لا يحفظ شيئاً في قاعدة البيانات ولا يغيّر أي إعداد في نظام التصحيح الإنتاجي.
        </div>
        <custom-btn
          type="show"
          label="تشغيل المقارنة الخام بين النموذجين الآن"
          icon="mdi-play-circle-outline"
          color="primary"
          variant="flat"
          class="font-weight-black px-6"
          :loading="isRunning"
          :disabled="!hasFiles"
          :click="runArena"
        />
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
      {{ errorMsg }}
    </v-alert>

    <!-- ── Loading State ───────────────────────────────────────────── -->
    <v-card v-if="isRunning" class="main-card pa-12 rounded-2xl border text-center mb-5" elevation="0">
      <v-progress-circular indeterminate color="primary" size="54" class="mb-4" />
      <div class="text-subtitle-1 font-weight-black mb-1">
        جاري تشغيل YOLOv8 الخام و ResNet CNN v4 الخام بالتوازي على نفس القصاصات...
      </div>
      <div class="text-caption text-medium-emphasis">
        يتم قياس زمن كل نموذج منفصلاً، واستخراج الصور الفعلية الداخلة لكل شبكة، وتوليد خرائط Grad-CAM لنقاط الاختلاف.
      </div>
    </v-card>

    <!-- ── Results Dashboard ───────────────────────────────────────── -->
    <template v-else-if="arenaResult">
      <v-alert
        v-if="arenaResult.resolved_template_name"
        type="info"
        variant="tonal"
        density="compact"
        rounded="lg"
        class="mb-4"
        icon="mdi-file-check-outline"
      >
        <strong>القالب المُطبّق على الورقة:</strong> {{ arenaResult.resolved_template_name }}
      </v-alert>
      <v-alert
        v-if="arenaResult.layout_warning"
        type="warning"
        variant="tonal"
        density="compact"
        rounded="lg"
        class="mb-4"
        icon="mdi-alert-outline"
      >
        {{ arenaResult.layout_warning }}
      </v-alert>
      <!-- Row 1: Brutally Honest 3-Card Scorecard -->
      <v-row dense class="mb-5">
        <!-- YOLOv8 Raw Card -->
        <v-col cols="12" md="4">
          <v-card class="main-card pa-4 rounded-2xl border h-100" elevation="0">
            <div class="d-flex align-center justify-space-between mb-2">
              <div class="d-flex align-center gap-2">
                <v-icon color="primary" size="22">mdi-target</v-icon>
                <span class="text-subtitle-2 font-weight-black">1. YOLOv8 الخام</span>
              </div>
              <v-chip label size="x-small" color="secondary" variant="tonal" class="font-mono font-weight-regular">
                {{ yoloInfo.inference_ms }} ms ({{ yoloInfo.ms_per_crop }} ms/دائرة)
              </v-chip>
            </div>
            <div class="text-caption text-medium-emphasis font-mono mb-3">
              {{ yoloInfo.file }} • imgsz={{ yoloInfo.imgsz }} • pad={{ yoloInfo.pad_ratio }} • {{ yoloInfo.device }}
            </div>
            <div class="d-flex flex-wrap gap-1 mb-2">
              <v-chip
                v-for="(cnt, lbl) in yoloInfo.class_counts"
                :key="lbl"
                label
                size="x-small"
                :color="labelColor(lbl)"
                variant="tonal"
                class="font-weight-regular"
              >
                {{ labelAr(lbl) }}: <span class="ms-1 font-mono">{{ cnt }}</span>
              </v-chip>
            </div>
            <div class="text-caption text-medium-emphasis">
              متوسط الثقة الخام: <strong class="font-mono text-on-surface">{{ yoloInfo.avg_conf_pct }}%</strong>
            </div>
          </v-card>
        </v-col>

        <!-- ResNet CNN v4 Raw Card -->
        <v-col cols="12" md="4">
          <v-card class="main-card pa-4 rounded-2xl border h-100" elevation="0">
            <div class="d-flex align-center justify-space-between mb-2">
              <div class="d-flex align-center gap-2">
                <v-icon color="primary" size="22">mdi-brain</v-icon>
                <span class="text-subtitle-2 font-weight-black">2. ResNet CNN v5 الخام</span>
              </div>
              <v-chip label size="x-small" color="secondary" variant="tonal" class="font-mono font-weight-regular">
                {{ cnnInfo.inference_ms }} ms ({{ cnnInfo.ms_per_crop }} ms/دائرة)
              </v-chip>
            </div>
            <div class="text-caption text-medium-emphasis font-mono mb-3">
              {{ cnnInfo.file }} • {{ cnnInfo.input_size }} • 5-Class Softmax • {{ cnnInfo.device }}
            </div>
            <div class="d-flex flex-wrap gap-1 mb-2">
              <v-chip
                v-for="(cnt, lbl) in cnnInfo.class_counts"
                :key="lbl"
                label
                size="x-small"
                :color="labelColor(lbl)"
                variant="tonal"
                class="font-weight-regular"
              >
                {{ labelAr(lbl) }}: <span class="ms-1 font-mono">{{ cnt }}</span>
              </v-chip>
            </div>
            <div class="text-caption text-medium-emphasis">
              متوسط الثقة الخام: <strong class="font-mono text-on-surface">{{ cnnInfo.avg_conf_pct }}%</strong>
            </div>
          </v-card>
        </v-col>

        <!-- Agreement vs Disagreement Card -->
        <v-col cols="12" md="4">
          <v-card class="main-card pa-4 rounded-2xl border h-100" elevation="0">
            <div class="d-flex align-center justify-space-between mb-2">
              <div class="d-flex align-center gap-2">
                <v-icon :color="summary.disagree_count > 0 ? 'error' : 'success'" size="22">
                  mdi-scale-balance
                </v-icon>
                <span class="text-subtitle-2 font-weight-black">تطابق واختلاف النموذجين</span>
              </div>
              <v-chip
                label
                size="small"
                :color="summary.agreement_rate_pct >= 95 ? 'success' : 'warning'"
                variant="tonal"
                class="font-mono font-weight-regular"
              >
                {{ summary.agreement_rate_pct }}% تطابق
              </v-chip>
            </div>

            <div class="d-flex align-center gap-3 my-2">
              <div>
                <div class="text-caption text-medium-emphasis">الدوائر المفحوصة</div>
                <div class="text-h6 font-weight-black font-mono">{{ summary.total_bubbles }}</div>
              </div>
              <v-divider vertical />
              <div>
                <div class="text-caption text-medium-emphasis">تطابق</div>
                <div class="text-h6 font-weight-black text-success font-mono">{{ summary.agree_count }}</div>
              </div>
              <v-divider vertical />
              <div>
                <div class="text-caption text-medium-emphasis">اختلافات خام</div>
                <div class="text-h6 font-weight-black text-error font-mono">{{ summary.disagree_count }}</div>
              </div>
            </div>

            <custom-btn
              type="show"
              :label="`اعرض الـ ${summary.disagree_count} اختلافات بين النموذجين فوراً`"
              icon="mdi-filter-outline"
              color="error"
              variant="tonal"
              v-if="summary.disagree_count > 0"
              block
              class="font-weight-bold mt-2"
              :click="jumpToDisagreements"
            />
          </v-card>
        </v-col>
      </v-row>

      <!-- Main Tabs: Full Sheet Visual View | Bubble Lab | Question Table -->
      <v-card class="main-card rounded-2xl border pa-4" elevation="0">
        <v-tabs v-model="activeTab" color="primary" class="mb-4 border-b">
          <v-tab v-if="hasSheetOverlays" value="sheets" class="font-weight-black">
            <v-icon start size="18">mdi-file-eye-outline</v-icon>
            الورقة كاملة وكل دوائرها برؤية كل نموذج
          </v-tab>
          <v-tab value="bubbles" class="font-weight-black">
            <v-icon start size="18">mdi-image-multiple-outline</v-icon>
            فحص القصاصات والصور التي رآها كل نموذج ({{ summary.total_bubbles }})
          </v-tab>
          <v-tab v-if="arenaResult.question_comparison?.length" value="questions" class="font-weight-black">
            <v-icon start size="18">mdi-table-split-cell</v-icon>
            مقارنة قرار الأسئلة الـ {{ summary.total_questions }} (خلافات: {{ summary.question_disagree_count }})
          </v-tab>
        </v-tabs>

        <!-- ── TAB 0: FULL SHEET OVERLAYS (DIFF / SIDE-BY-SIDE / YOLO / CNN) ── -->
        <div v-if="activeTab === 'sheets' && hasSheetOverlays">
          <div class="d-flex flex-wrap align-center justify-space-between gap-2 mb-4">
            <v-btn-toggle v-model="sheetViewMode" mandatory density="compact" rounded="lg" color="primary">
              <v-btn value="diff" size="small" prepend-icon="mdi-compare">ورقة الاختلافات المدمجة (Diff)</v-btn>
              <v-btn value="split" size="small" prepend-icon="mdi-view-split-vertical">جنباً إلى جنب (YOLO | CNN v5)</v-btn>
              <v-btn value="yolo" size="small" prepend-icon="mdi-target">ورقة YOLOv8 الخام</v-btn>
              <v-btn value="cnn" size="small" prepend-icon="mdi-brain">ورقة CNN v5 الخام</v-btn>
            </v-btn-toggle>

            <div class="d-flex flex-wrap align-center gap-3 text-caption font-weight-bold">
              <span class="text-success">● أخضر: مظلل (filled)</span>
              <span class="text-primary">● أزرق: فارغ (empty)</span>
              <span class="text-warning">● برتقالي: نصف مظلل/ممسوح</span>
              <span class="text-error">■ أحمر: اختلاف أو مشطوب</span>
            </div>
          </div>

          <!-- Split Side-by-Side Mode -->
          <v-row v-if="sheetViewMode === 'split'" dense>
            <v-col cols="12" lg="6">
              <div class="rounded-xl border pa-2 bg-surface">
                <div class="d-flex align-center justify-space-between px-2 pb-2 mb-2 border-b">
                  <span class="text-subtitle-2 font-weight-black text-primary">1. رؤية YOLOv8 الخام ({{ yoloInfo.inference_ms }} ms)</span>
                  <custom-btn
                    type="show"
                    label="تكبير"
                    icon="mdi-magnify-plus-outline"
                    color="primary"
                    variant="tonal"
                    :click="() => { openSheetZoom(sheetOverlays.yolo_sheet_b64, 'رؤية YOLOv8 الخام — الورقة كاملة') }"
                  />
                </div>
                <v-img
                  :src="sheetOverlays.yolo_sheet_b64"
                  max-height="560"
                  contain
                  class="rounded-lg bg-grey-lighten-4 cursor-pointer"
                  @click="openSheetZoom(sheetOverlays.yolo_sheet_b64, 'رؤية YOLOv8 الخام — الورقة كاملة')"
                />
              </div>
            </v-col>
            <v-col cols="12" lg="6">
              <div class="rounded-xl border pa-2 bg-surface">
                <div class="d-flex align-center justify-space-between px-2 pb-2 mb-2 border-b">
                  <span class="text-subtitle-2 font-weight-black text-primary">2. رؤية ResNet CNN v5 الخام ({{ cnnInfo.inference_ms }} ms)</span>
                  <custom-btn
                    type="show"
                    label="تكبير"
                    icon="mdi-magnify-plus-outline"
                    color="primary"
                    variant="tonal"
                    :click="() => { openSheetZoom(sheetOverlays.cnn_sheet_b64, 'رؤية ResNet CNN v5 الخام — الورقة كاملة') }"
                  />
                </div>
                <v-img
                  :src="sheetOverlays.cnn_sheet_b64"
                  max-height="560"
                  contain
                  class="rounded-lg bg-grey-lighten-4 cursor-pointer"
                  @click="openSheetZoom(sheetOverlays.cnn_sheet_b64, 'رؤية ResNet CNN v5 الخام — الورقة كاملة')"
                />
              </div>
            </v-col>
          </v-row>

          <!-- Single Interactive High-Res Full Sheet Mode + Live Arabic Inspector Panel -->
          <v-row v-else dense class="align-start">
            <v-col cols="12" lg="8">
              <div class="rounded-xl border pa-3 bg-surface h-100">
                <div class="d-flex flex-wrap align-center justify-space-between gap-2 mb-2">
                  <div class="text-caption font-weight-bold text-primary d-flex align-center gap-1">
                    <v-icon size="16">mdi-cursor-default-click-outline</v-icon>
                    مرّر الفأرة أو اضغط على أي دائرة من الـ 160 على الورقة لعرض تفاصيل التنبؤ والدقة والاحتمالات الخمس فوراً
                  </div>
                  <custom-btn
                    type="show"
                    label="تكبير"
                    icon="mdi-magnify-plus-outline"
                    color="primary"
                    variant="tonal"
                    :click="() => { openSheetZoom(activeSingleSheetSrc, activeSingleSheetTitle) }"
                  />
                </div>

                <!-- Pixel-Exact Interactive SVG Overlay on Full Sheet -->
                <div class="interactive-sheet-box rounded-lg border bg-grey-lighten-4">
                  <img :src="activeSingleSheetSrc" class="interactive-sheet-img" alt="OMR Full Sheet" />
                  <svg
                    v-if="sheetOverlays.aligned_width && sheetOverlays.aligned_height"
                    class="interactive-sheet-svg"
                    :viewBox="`0 0 ${sheetOverlays.aligned_width} ${sheetOverlays.aligned_height}`"
                    preserveAspectRatio="none"
                  >
                    <g
                      v-for="b in bubblesWithCoords"
                      :key="'hs_' + b.id"
                      class="hotspot-circle"
                      @mouseenter="hoveredBubble = b"
                      @mouseleave="hoveredBubble = null"
                      @click="selectedBubble = b"
                    >
                      <circle
                        :cx="b.center_px[0]"
                        :cy="b.center_px[1]"
                        :r="Math.max(24, (b.radius_px || 20) + 6)"
                        :fill="isActiveBubble(b) ? 'rgba(255, 193, 7, 0.28)' : 'rgba(0,0,0,0.001)'"
                        :stroke="isActiveBubble(b) ? '#ffab00' : 'transparent'"
                        stroke-width="6"
                      />
                    </g>
                  </svg>
                </div>
              </div>
            </v-col>

            <!-- Live Arabic Bubble Inspector Side Panel -->
            <v-col cols="12" lg="4">
              <v-card class="pa-4 rounded-xl border inspector-panel sticky-inspector" elevation="0">
                <!-- Inspector Top Bar -->
                <div class="d-flex align-center justify-space-between pb-3 mb-3 border-b gap-2">
                  <div class="d-flex align-center gap-2">
                    <v-avatar size="28" color="primary" variant="tonal" class="rounded-lg">
                      <v-icon size="16">mdi-microscope</v-icon>
                    </v-avatar>
                    <span class="text-subtitle-2 font-weight-black">مفحص الدائرة الحيّ</span>
                    <v-chip
                      v-if="selectedBubble"
                      label
                      size="x-small"
                      color="info"
                      variant="tonal"
                      closable
                      class="font-weight-regular"
                      @click:close="selectedBubble = null"
                    >
                      مثبّتة
                    </v-chip>
                  </div>
                  <custom-btn
                    type="show"
                    label="الخلاف التالي"
                    icon="mdi-skip-next"
                    color="error"
                    variant="tonal"
                    v-if="summary.disagree_count > 0"
                    class="font-weight-bold"
                    :click="selectNextDisagreement"
                  />
                </div>

                <div v-if="!inspectedBubble" class="py-12 text-center text-medium-emphasis">
                  <v-icon size="42" color="primary" class="mb-2">mdi-gesture-tap</v-icon>
                  <div class="text-subtitle-2 font-weight-bold mb-1">اختر أي دائرة على الورقة</div>
                  <div class="text-caption">
                    مرّر الفأرة للمعاينة السريعة، أو اضغط على الدائرة لتثبيتها وفحص قصاصاتها وتوزيع احتمالاتها.
                  </div>
                </div>

                <template v-else>
                  <!-- Active Bubble Header & Match Badge -->
                  <div class="d-flex align-center justify-space-between gap-2 mb-2">
                    <div class="d-flex align-center gap-2">
                      <v-chip label size="small" color="info" variant="tonal" class="font-mono font-weight-regular">
                        Q{{ inspectedBubble.question_id }}
                      </v-chip>
                      <span class="text-subtitle-2 font-weight-black">
                        الخيار {{ inspectedBubble.choice }}
                      </span>
                    </div>
                    <v-chip
                      label
                      size="small"
                      :color="inspectedBubble.disagrees ? 'error' : 'success'"
                      variant="tonal"
                      class="font-weight-regular"
                    >
                      <v-icon start size="14">
                        {{ inspectedBubble.disagrees ? 'mdi-alert-circle-outline' : 'mdi-check-circle-outline' }}
                      </v-icon>
                      {{ inspectedBubble.disagrees ? 'اختلاف' : 'متطابقان 100%' }}
                    </v-chip>
                  </div>

                  <!-- OpenCV Physical Darkness Strip -->
                  <div class="d-flex align-center justify-space-between px-3 py-2 rounded-lg border mb-3 bg-surface">
                    <span class="text-caption font-weight-bold text-medium-emphasis">
                      السواد الفيزيائي (OpenCV)
                    </span>
                    <div class="d-flex align-center gap-2">
                      <strong class="text-caption font-mono">{{ inspectedBubble.opencv.darkness_pct }}%</strong>
                      <v-chip
                        label
                        size="x-small"
                        :color="labelColor(inspectedBubble.opencv.raw_label)"
                        variant="tonal"
                        class="font-weight-regular"
                      >
                        {{ labelAr(inspectedBubble.opencv.raw_label) }}
                      </v-chip>
                    </div>
                  </div>

                  <!-- Balanced Visual Crops Grid (clickable to zoom) -->
                  <div
                    class="inspector-crops-grid pa-2 rounded-xl border bg-surface mb-3"
                    :class="inspectedBubble.images.gradcam_b64 ? 'cols-4' : 'cols-3'"
                  >
                    <div class="text-center">
                      <img
                        :src="inspectedBubble.images.raw_crop_b64"
                        class="mini-crop-img rounded-lg border cursor-pointer"
                        title="اضغط للتكبير"
                        @click="openZoom(inspectedBubble)"
                      />
                      <div class="crop-caption">القصاصة</div>
                    </div>
                    <div class="text-center">
                      <img
                        :src="inspectedBubble.images.yolo_input_b64"
                        class="mini-crop-img rounded-lg border cursor-pointer"
                        title="اضغط للتكبير"
                        @click="openZoom(inspectedBubble)"
                      />
                      <div class="crop-caption">مدخل YOLO</div>
                    </div>
                    <div class="text-center">
                      <img
                        :src="inspectedBubble.images.cnn_input_b64"
                        class="mini-crop-img rounded-lg border cursor-pointer"
                        title="اضغط للتكبير"
                        @click="openZoom(inspectedBubble)"
                      />
                      <div class="crop-caption">مدخل CNN</div>
                    </div>
                    <div v-if="inspectedBubble.images.gradcam_b64" class="text-center">
                      <img
                        :src="inspectedBubble.images.gradcam_b64"
                        class="mini-crop-img rounded-lg border cursor-pointer"
                        title="اضغط للتكبير"
                        @click="openZoom(inspectedBubble)"
                      />
                      <div class="crop-caption text-primary font-weight-bold">Grad-CAM</div>
                    </div>
                  </div>

                  <!-- 1. YOLOv8 Verdict -->
                  <v-sheet rounded="lg" class="pa-3 mb-3 border verdict-box-unified">
                    <div class="d-flex align-center justify-space-between mb-2">
                      <span class="text-caption font-weight-black text-primary">1. حكم YOLOv8 الخام</span>
                      <div class="d-flex align-center gap-2">
                        <strong class="text-caption font-mono">{{ inspectedBubble.yolo_raw.raw_conf_pct }}%</strong>
                        <v-chip label size="x-small" :color="labelColor(inspectedBubble.yolo_raw.raw_label)" variant="tonal" class="font-weight-regular">
                          {{ labelAr(inspectedBubble.yolo_raw.raw_label) }}
                        </v-chip>
                      </div>
                    </div>
                    <v-progress-linear
                      :model-value="inspectedBubble.yolo_raw.raw_conf_pct"
                      :color="labelColor(inspectedBubble.yolo_raw.raw_label)"
                      height="6"
                      rounded
                    />
                  </v-sheet>

                  <!-- 2. ResNet CNN Verdict + Clean 5-Class Probabilities -->
                  <v-sheet rounded="lg" class="pa-3 mb-3 border verdict-box-unified">
                    <div class="d-flex align-center justify-space-between mb-2">
                      <span class="text-caption font-weight-black text-primary">2. حكم ResNet CNN v5 الخام</span>
                      <div class="d-flex align-center gap-2">
                        <strong class="text-caption font-mono">{{ inspectedBubble.cnn_raw.raw_conf_pct }}%</strong>
                        <v-chip label size="x-small" :color="labelColor(inspectedBubble.cnn_raw.raw_label)" variant="tonal" class="font-weight-regular">
                          {{ labelAr(inspectedBubble.cnn_raw.raw_label) }}
                        </v-chip>
                      </div>
                    </div>

                    <div class="d-flex flex-column gap-1">
                      <div
                        v-for="clsKey in ['filled', 'empty', 'crossed', 'half_filled', 'erased']"
                        :key="clsKey"
                        class="d-flex align-center gap-2 prob-row"
                        :class="{ 'prob-row-muted': clsKey !== inspectedBubble.cnn_raw.raw_label && (inspectedBubble.cnn_raw.distribution?.[clsKey] || 0) < 5 }"
                      >
                        <span class="text-caption" :class="clsKey === inspectedBubble.cnn_raw.raw_label ? 'font-weight-black' : 'font-weight-medium'" style="width: 82px;">
                          {{ labelAr(clsKey) }}
                        </span>
                        <v-progress-linear
                          :model-value="inspectedBubble.cnn_raw.distribution?.[clsKey] || 0"
                          :color="labelColor(clsKey)"
                          height="6"
                          rounded
                          class="flex-grow-1"
                        />
                        <span class="text-caption font-mono text-left" :class="clsKey === inspectedBubble.cnn_raw.raw_label ? 'font-weight-black' : ''" style="width: 44px;">
                          {{ inspectedBubble.cnn_raw.distribution?.[clsKey] || 0 }}%
                        </span>
                      </div>
                    </div>

                    <div class="d-flex align-center justify-space-between mt-2 pt-2 border-t text-caption">
                      <span class="text-medium-emphasis">
                        مؤشر الحيرة (Entropy H): <strong class="font-mono text-on-surface">{{ inspectedBubble.cnn_raw.entropy }}</strong>
                      </span>
                      <v-chip
                        label
                        size="x-small"
                        :color="entropyMeta(inspectedBubble.cnn_raw.entropy).color"
                        variant="tonal"
                        class="font-weight-regular"
                      >
                        {{ entropyMeta(inspectedBubble.cnn_raw.entropy).label }}
                      </v-chip>
                    </div>
                  </v-sheet>

                  <!-- 3. Full Question Verdict Summary (Crisp 2-Column Strip) -->
                  <v-sheet v-if="inspectedQuestionRow" rounded="lg" class="pa-3 border bg-surface">
                    <div class="text-caption font-weight-black text-medium-emphasis mb-2">
                      قرار السؤال الكامل (Q{{ inspectedQuestionRow.question_id }})
                    </div>
                    <v-row dense>
                      <v-col cols="6">
                        <div class="pa-2 rounded-lg border text-center verdict-box-unified">
                          <div class="text-caption text-medium-emphasis mb-1">YOLOv8 وحده</div>
                          <v-chip label size="x-small" :color="qStatusColor(inspectedQuestionRow.yolo.status)" variant="tonal" class="font-mono font-weight-regular">
                            {{ inspectedQuestionRow.yolo.detail }}
                          </v-chip>
                        </div>
                      </v-col>
                      <v-col cols="6">
                        <div class="pa-2 rounded-lg border text-center verdict-box-unified">
                          <div class="text-caption text-medium-emphasis mb-1">CNN v5 وحده</div>
                          <v-chip label size="x-small" :color="qStatusColor(inspectedQuestionRow.cnn.status)" variant="tonal" class="font-mono font-weight-regular">
                            {{ inspectedQuestionRow.cnn.detail }}
                          </v-chip>
                        </div>
                      </v-col>
                    </v-row>
                  </v-sheet>
                </template>
              </v-card>
            </v-col>
          </v-row>
        </div>

        <!-- ── TAB 1: BUBBLE-BY-BUBBLE VISUAL INSPECTOR ──────────────── -->
        <div v-else-if="activeTab === 'bubbles'">
          <div class="d-flex flex-wrap align-center justify-space-between gap-2 mb-3">
            <div class="d-flex flex-wrap gap-2">
              <custom-btn
                type="show"
                :label="`الكل ( ${bubbles.length} )`"
                icon=""
                :color="bubbleFilter === 'all' ? 'primary' : 'grey'"
                :variant="bubbleFilter === 'all' ? 'flat' : 'tonal'"
                class="font-weight-bold"
                :click="() => { bubbleFilter = 'all' }"
              />
              <custom-btn
                type="show"
                :label="`الاختلافات ( ${summary.disagree_count} )`"
                icon=""
                :color="bubbleFilter === 'disagree' ? 'error' : 'grey'"
                :variant="bubbleFilter === 'disagree' ? 'flat' : 'tonal'"
                class="font-weight-bold"
                :click="() => { bubbleFilter = 'disagree' }"
              />
              <custom-btn
                type="show"
                :label="`YOLO مظللة ( ${bubbleFilterCounts.yoloFilled} )`"
                icon=""
                :color="bubbleFilter === 'yolo_filled' ? 'primary' : 'grey'"
                :variant="bubbleFilter === 'yolo_filled' ? 'flat' : 'tonal'"
                class="font-weight-bold"
                :click="() => { bubbleFilter = 'yolo_filled' }"
              />
              <custom-btn
                type="show"
                :label="`CNN مظللة ( ${bubbleFilterCounts.cnnFilled} )`"
                icon=""
                :color="bubbleFilter === 'cnn_filled' ? 'primary' : 'grey'"
                :variant="bubbleFilter === 'cnn_filled' ? 'flat' : 'tonal'"
                class="font-weight-bold"
                :click="() => { bubbleFilter = 'cnn_filled' }"
              />
              <custom-btn
                type="show"
                :label="`حالات خاصة ( ${bubbleFilterCounts.special} )`"
                icon=""
                :color="bubbleFilter === 'special' ? 'warning' : 'grey'"
                :variant="bubbleFilter === 'special' ? 'flat' : 'tonal'"
                class="font-weight-bold"
                :click="() => { bubbleFilter = 'special' }"
              />
            </div>

            <v-text-field
              v-model="searchQuery"
              placeholder="بحث: Q24 أو Q1_T..."
              variant="outlined"
              density="compact"
              rounded="lg"
              prepend-inner-icon="mdi-magnify"
              hide-details
              clearable
              style="max-width: 230px;"
            />
          </div>

          <div v-if="filteredBubbles.length === 0" class="py-10 text-center text-medium-emphasis">
            لا توجد دوائر مطابقة للفلتر المختار.
          </div>

          <template v-else>
            <div class="d-flex align-center justify-space-between text-caption text-medium-emphasis mb-3">
              <span>عرض <strong class="font-mono">{{ pagedBubbles.length }}</strong> من أصل <strong class="font-mono">{{ filteredBubbles.length }}</strong> دائرة</span>
              <span v-if="totalBubblePages > 1" class="font-mono">صفحة {{ bubblePage }} / {{ totalBubblePages }}</span>
            </div>

            <v-row dense>
              <v-col v-for="b in pagedBubbles" :key="b.id + '_' + b.index" cols="12" lg="6">
                <v-card
                  class="pa-3 rounded-xl border h-100 d-flex flex-column"
                  :class="b.disagrees ? 'disagree-card' : 'agree-card'"
                  elevation="0"
                >
                  <!-- Bubble Header -->
                  <div class="d-flex align-center justify-space-between mb-3 pb-2 border-b gap-2">
                    <div class="d-flex align-center flex-wrap gap-2">
                      <v-chip label size="small" color="info" variant="tonal" class="font-mono font-weight-regular">
                        {{ b.id }}
                      </v-chip>
                      <span class="text-caption text-medium-emphasis">
                        سواد OpenCV: <strong class="font-mono text-on-surface">{{ b.opencv.darkness_pct }}%</strong>
                      </span>
                      <v-chip
                        label
                        size="x-small"
                        :color="labelColor(b.opencv.raw_label)"
                        variant="tonal"
                        class="font-weight-regular"
                      >
                        {{ labelAr(b.opencv.raw_label) }}
                      </v-chip>
                    </div>
                    <div class="d-flex align-center gap-1">
                      <v-chip
                        label
                        size="x-small"
                        :color="b.disagrees ? 'error' : 'success'"
                        variant="tonal"
                        class="font-weight-regular"
                      >
                        {{ b.disagrees ? 'اختلاف' : 'متطابق' }}
                      </v-chip>
                      <custom-btn
                        type="show"
                        :isIcon="true"
                        label="فحص مكبّر"
                        icon="mdi-magnify-plus-outline"
                        color="primary"
                        variant="text"
                        title="فحص مكبّر"
                        :click="() => { openZoom(b) }"
                      />
                    </div>
                  </div>

                  <!-- Balanced Full-Width Visual Strip (Zero Dead Space) -->
                  <div
                    class="bubble-crops-grid pa-2 rounded-lg border mb-3"
                    :class="b.images.gradcam_b64 ? 'cols-4' : 'cols-3'"
                  >
                    <div class="text-center">
                      <img
                        v-if="b.images.raw_crop_b64"
                        :src="b.images.raw_crop_b64"
                        class="crop-img rounded-lg border cursor-pointer"
                        title="اضغط للتكبير"
                        @click="openZoom(b)"
                      />
                      <div class="crop-caption">القصاصة الأصلية</div>
                    </div>

                    <div class="text-center">
                      <img
                        v-if="b.images.yolo_input_b64"
                        :src="b.images.yolo_input_b64"
                        class="crop-img rounded-lg border cursor-pointer"
                        title="اضغط للتكبير"
                        @click="openZoom(b)"
                      />
                      <div class="crop-caption">ما رآه YOLOv8</div>
                    </div>

                    <div class="text-center">
                      <img
                        v-if="b.images.cnn_input_b64"
                        :src="b.images.cnn_input_b64"
                        class="crop-img rounded-lg border cursor-pointer"
                        title="اضغط للتكبير"
                        @click="openZoom(b)"
                      />
                      <div class="crop-caption">ما رآه CNN (48×48)</div>
                    </div>

                    <div v-if="b.images.gradcam_b64" class="text-center">
                      <img
                        :src="b.images.gradcam_b64"
                        class="crop-img rounded-lg border cursor-pointer"
                        title="اضغط للتكبير"
                        @click="openZoom(b)"
                      />
                      <div class="crop-caption text-primary font-weight-bold">Grad-CAM</div>
                    </div>
                  </div>

                  <!-- Symmetric Side-by-Side Raw Verdicts -->
                  <v-row dense class="flex-grow-1">
                    <v-col cols="12" sm="6">
                      <v-sheet rounded="lg" class="pa-3 border h-100 d-flex flex-column justify-space-between verdict-box-unified">
                        <div>
                          <div class="d-flex align-center justify-space-between mb-2">
                            <span class="text-caption font-weight-black text-primary">YOLOv8 الخام</span>
                            <v-chip label size="x-small" :color="labelColor(b.yolo_raw.raw_label)" variant="tonal" class="font-weight-regular">
                              {{ labelAr(b.yolo_raw.raw_label) }} ({{ b.yolo_raw.raw_conf_pct }}%)
                            </v-chip>
                          </div>
                          <div class="d-flex align-center justify-space-between text-caption text-medium-emphasis mb-1">
                            <span>نسبة الثقة</span>
                            <strong class="font-mono text-on-surface">{{ b.yolo_raw.raw_conf_pct }}%</strong>
                          </div>
                          <v-progress-linear
                            :model-value="b.yolo_raw.raw_conf_pct"
                            :color="labelColor(b.yolo_raw.raw_label)"
                            height="6"
                            rounded
                            class="mb-2"
                          />
                        </div>
                        <div>
                          <div class="text-caption text-medium-emphasis" style="font-size: 11px;">
                            {{ decisionReasonAr(b.yolo_raw.decision_reason) }}
                          </div>
                          <div v-if="b.yolo_raw.review_reasons?.length" class="text-caption text-warning mt-1" style="font-size: 10px;">
                            {{ b.yolo_raw.review_reasons.join(' • ') }}
                          </div>
                        </div>
                      </v-sheet>
                    </v-col>

                    <v-col cols="12" sm="6">
                      <v-sheet rounded="lg" class="pa-3 border h-100 d-flex flex-column justify-space-between verdict-box-unified">
                        <div>
                          <div class="d-flex align-center justify-space-between mb-2">
                            <span class="text-caption font-weight-black text-primary">CNN v5 الخام</span>
                            <v-chip label size="x-small" :color="labelColor(b.cnn_raw.raw_label)" variant="tonal" class="font-weight-regular">
                              {{ labelAr(b.cnn_raw.raw_label) }} ({{ b.cnn_raw.raw_conf_pct }}%)
                            </v-chip>
                          </div>
                          <div class="cnn-dist-grid">
                            <div
                              v-for="clsKey in ['filled', 'empty', 'crossed', 'half_filled', 'erased']"
                              :key="clsKey"
                              class="cnn-dist-cell d-flex align-center justify-space-between"
                              :class="{ 'cnn-dist-cell-top': clsKey === b.cnn_raw.raw_label }"
                            >
                              <span>{{ labelAr(clsKey) }}</span>
                              <span class="font-mono">{{ b.cnn_raw.distribution?.[clsKey] ?? 0 }}%</span>
                            </div>
                          </div>
                        </div>
                        <div class="d-flex align-center justify-space-between mt-2 pt-2 border-t text-caption" style="font-size: 11px;">
                          <span class="text-medium-emphasis">الحيرة H = <strong class="font-mono text-on-surface">{{ b.cnn_raw.entropy }}</strong></span>
                          <v-chip
                            label
                            size="x-small"
                            :color="entropyMeta(b.cnn_raw.entropy).color"
                            variant="tonal"
                            class="font-weight-regular"
                          >
                            {{ entropyMeta(b.cnn_raw.entropy).label }}
                          </v-chip>
                        </div>
                      </v-sheet>
                    </v-col>
                  </v-row>
                </v-card>
              </v-col>
            </v-row>

            <div v-if="totalBubblePages > 1" class="d-flex justify-center mt-5">
              <v-pagination
                v-model="bubblePage"
                :length="totalBubblePages"
                :total-visible="7"
                color="primary"
                rounded="lg"
                density="comfortable"
              />
            </div>
          </template>
        </div>

        <!-- ── TAB 2: 50-QUESTION RAW DECISION COMPARISON ────────────── -->
        <div v-else-if="activeTab === 'questions'">
          <div class="d-flex align-center justify-space-between mb-3">
            <div class="text-caption text-medium-emphasis">
              يعرض هذا الجدول ماذا سيقرر كل نموذج <strong>وحده بالكامل (بلا صمامات أمان)</strong> لكل سؤال من الـ 50.
            </div>
            <v-switch
              v-model="onlyQuestionDisagreements"
              color="error"
              density="compact"
              hide-details
              label="إظهار الأسئلة المختلفة فقط"
            />
          </div>

          <v-table density="compact" class="rounded-xl border">
            <thead>
              <tr>
                <th class="text-right font-weight-black">السؤال</th>
                <th class="text-center font-weight-black">OpenCV الفيزيائي وحده</th>
                <th class="text-center font-weight-black">YOLOv8 الخام وحده</th>
                <th class="text-center font-weight-black">ResNet CNN v5 الخام وحده</th>
                <th class="text-center font-weight-black">التوافق</th>
                <th class="text-center font-weight-black">معاينة الصور</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in filteredQuestions"
                :key="row.question_id"
                :class="row.disagrees ? 'row-disagree' : ''"
              >
                <td class="font-mono font-weight-black">Q{{ row.question_id }}</td>
                <td class="text-center font-mono text-caption">{{ row.opencv.detail }}</td>
                <td class="text-center">
                  <v-chip label size="x-small" :color="qStatusColor(row.yolo.status)" variant="tonal" class="font-mono font-weight-regular">
                    {{ row.yolo.detail }}
                  </v-chip>
                </td>
                <td class="text-center">
                  <v-chip label size="x-small" :color="qStatusColor(row.cnn.status)" variant="tonal" class="font-mono font-weight-regular">
                    {{ row.cnn.detail }}
                  </v-chip>
                </td>
                <td class="text-center">
                  <v-chip label size="x-small" :color="row.disagrees ? 'error' : 'success'" variant="tonal" class="font-weight-regular">
                    {{ row.disagrees ? 'اختلاف' : 'تطابق' }}
                  </v-chip>
                </td>
                <td class="text-center">
                  <custom-btn
                    type="show"
                    :label="`عرض قصاصات Q ${row.question_id}`"
                    icon=""
                    color="primary"
                    variant="tonal"
                    :click="() => { inspectQuestionBubbles(row.question_id) }"
                  />
                </td>
              </tr>
            </tbody>
          </v-table>
        </div>
      </v-card>
    </template>

    <!-- ── Zoom Inspection Dialog ──────────────────────────────────── -->
    <v-dialog v-model="zoomDialog" max-width="760">
      <v-card v-if="zoomBubble" rounded="xl" class="pa-4">
        <div class="d-flex align-center justify-space-between pb-2 mb-3 border-b">
          <div class="text-subtitle-1 font-weight-black font-mono">
            فحص مكبّر للدائرة {{ zoomBubble.id }}
          </div>
          <custom-btn
            type="show"
            :isIcon="true"
            icon="mdi-close"
            variant="text"
            :click="() => { zoomDialog = false }"
          />
        </div>
        <v-row dense class="text-center mb-3">
          <v-col cols="6" sm="3">
            <img :src="zoomBubble.images.raw_crop_b64" class="zoom-img rounded-lg border" />
            <div class="text-caption font-weight-bold mt-1">القصاصة الأصلية</div>
          </v-col>
          <v-col cols="6" sm="3">
            <img :src="zoomBubble.images.yolo_input_b64" class="zoom-img rounded-lg border" />
            <div class="text-caption font-weight-bold mt-1">مدخل YOLOv8</div>
          </v-col>
          <v-col cols="6" sm="3">
            <img :src="zoomBubble.images.cnn_input_b64" class="zoom-img rounded-lg border" />
            <div class="text-caption font-weight-bold mt-1">مدخل CNN (48×48)</div>
          </v-col>
          <v-col v-if="zoomBubble.images.gradcam_b64" cols="6" sm="3">
            <img :src="zoomBubble.images.gradcam_b64" class="zoom-img rounded-lg border" />
            <div class="text-caption font-weight-bold text-primary mt-1">Grad-CAM</div>
          </v-col>
        </v-row>
        <pre class="json-pre rounded-lg pa-3 font-mono text-caption" dir="ltr">{{ JSON.stringify({ opencv: zoomBubble.opencv, yolo_raw: zoomBubble.yolo_raw, cnn_raw: zoomBubble.cnn_raw }, null, 2) }}</pre>
      </v-card>
    </v-dialog>

    <!-- ── Full-Sheet HD Zoom Dialog ───────────────────────────────── -->
    <v-dialog v-model="sheetZoomDialog" max-width="1440">
      <v-card rounded="xl" class="pa-3">
        <div class="d-flex align-center justify-space-between px-2 pb-2 mb-2 border-b">
          <div class="text-subtitle-2 font-weight-black">{{ sheetZoomTitle }}</div>
          <custom-btn
            type="show"
            :isIcon="true"
            icon="mdi-close"
            variant="text"
            :click="() => { sheetZoomDialog = false }"
          />
        </div>
        <v-img
          v-if="sheetZoomSrc"
          :src="sheetZoomSrc"
          max-height="85vh"
          contain
          class="rounded-lg bg-grey-lighten-4"
        />
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { omrTelemetryAPI, omrTemplatesAPI } from '@/services/omr/endpoints'

const modeOptions = [
  { title: 'ورقة كاملة (صورة أو PDF)', value: 'sheet' },
  { title: 'قصاصات دوائر مباشرة (1..50)', value: 'crops' },
]

const baseTemplateOptions = [
  { title: 'تلقائي ذكي (Auto-Detect من QR/الباركود)', value: 'auto' },
  { title: 'قالب النظام العربي الرسمي — 50 سؤال (RTL A5)', value: 'yemen_ministry_50q_rtl' },
  { title: 'قالب الوزارة الخارجي — 50 سؤال إنجليزي (LTR A5)', value: 'yemen_ministry_50q_ltr' },
]
const savedTemplates = ref([])
const templateOptions = computed(() => [
  ...baseTemplateOptions,
  ...savedTemplates.value.map((t) => ({
    title: `قالب محفوظ #${t.id}: ${t.name}`,
    value: String(t.id),
  })),
])

const scopeOptions = [
  { title: 'كل الدوائر (حقيقة كاملة)', value: 'all' },
  { title: 'ذات الحبر فقط', value: 'ink_only' },
]

const gradcamOptions = [
  { title: 'للاختلافات فقط', value: 'disagreements' },
  { title: 'لكل الدوائر', value: 'all' },
  { title: 'بدون', value: 'none' },
]

const mode = ref('sheet')
const selectedTemplateId = ref('auto')
const scope = ref('all')
const includeGradcam = ref('disagreements')
const selectedFiles = ref(null)
const isRunning = ref(false)
const errorMsg = ref('')
const arenaResult = ref(null)

const activeTab = ref('sheets')
const sheetViewMode = ref('diff')
const bubbleFilter = ref('all')
const searchQuery = ref('')
const bubblePage = ref(1)
const BUBBLES_PER_PAGE = 24
const onlyQuestionDisagreements = ref(false)
const zoomDialog = ref(false)
const zoomBubble = ref(null)
const sheetZoomDialog = ref(false)
const sheetZoomSrc = ref('')
const sheetZoomTitle = ref('')
const selectedBubble = ref(null)
const hoveredBubble = ref(null)
const disagreeCursor = ref(0)

const fileList = computed(() => {
  if (!selectedFiles.value) return []
  return Array.isArray(selectedFiles.value) ? selectedFiles.value : [selectedFiles.value]
})

const hasFiles = computed(() => fileList.value.length > 0)
const summary = computed(() => arenaResult.value?.summary || {})
const yoloInfo = computed(() => arenaResult.value?.models_info?.yolo || {})
const cnnInfo = computed(() => arenaResult.value?.models_info?.cnn || {})
const bubbles = computed(() => arenaResult.value?.bubbles || [])
const bubblesWithCoords = computed(() => bubbles.value.filter((b) => Array.isArray(b.center_px) && b.center_px.length === 2))
const inspectedBubble = computed(() => selectedBubble.value || hoveredBubble.value || null)
const inspectedQuestionRow = computed(() => {
  if (!inspectedBubble.value) return null
  return (arenaResult.value?.question_comparison || []).find(
    (r) => Number(r.question_id) === Number(inspectedBubble.value.question_id)
  ) || null
})
const sheetOverlays = computed(() => arenaResult.value?.sheet_overlays || {})
const hasSheetOverlays = computed(() => Boolean(sheetOverlays.value?.diff_sheet_b64))

const activeSingleSheetSrc = computed(() => {
  if (sheetViewMode.value === 'yolo') return sheetOverlays.value.yolo_sheet_b64 || ''
  if (sheetViewMode.value === 'cnn') return sheetOverlays.value.cnn_sheet_b64 || ''
  return sheetOverlays.value.diff_sheet_b64 || ''
})

const activeSingleSheetTitle = computed(() => {
  if (sheetViewMode.value === 'yolo') return 'رؤية YOLOv8 الخام — الورقة كاملة'
  if (sheetViewMode.value === 'cnn') return 'رؤية ResNet CNN v5 الخام — الورقة كاملة'
  return 'ورقة الاختلافات والتطابق المدمجة (YOLOv8 vs ResNet CNN v5)'
})

const filteredBubbles = computed(() => {
  let list = bubbles.value
  if (bubbleFilter.value === 'disagree') {
    list = list.filter((b) => b.disagrees)
  } else if (bubbleFilter.value === 'yolo_filled') {
    list = list.filter((b) => b.yolo_raw.raw_label === 'filled')
  } else if (bubbleFilter.value === 'cnn_filled') {
    list = list.filter((b) => b.cnn_raw.raw_label === 'filled')
  } else if (bubbleFilter.value === 'special') {
    const special = new Set(['crossed', 'half_filled', 'erased', 'no_detection', 'unknown'])
    list = list.filter((b) => special.has(b.yolo_raw.raw_label) || special.has(b.cnn_raw.raw_label))
  }

  const q = (searchQuery.value || '').trim().toLowerCase()
  if (q) {
    list = list.filter(
      (b) =>
        b.id.toLowerCase().includes(q) ||
        String(b.question_id) === q ||
        b.yolo_raw.raw_label.toLowerCase().includes(q) ||
        b.cnn_raw.raw_label.toLowerCase().includes(q)
    )
  }
  return list
})

const bubbleFilterCounts = computed(() => {
  const specialSet = new Set(['crossed', 'half_filled', 'erased', 'no_detection', 'unknown'])
  let yoloFilled = 0
  let cnnFilled = 0
  let special = 0
  for (const b of bubbles.value) {
    if (b.yolo_raw?.raw_label === 'filled') yoloFilled += 1
    if (b.cnn_raw?.raw_label === 'filled') cnnFilled += 1
    if (specialSet.has(b.yolo_raw?.raw_label) || specialSet.has(b.cnn_raw?.raw_label)) special += 1
  }
  return { yoloFilled, cnnFilled, special }
})

const totalBubblePages = computed(() => Math.max(1, Math.ceil(filteredBubbles.value.length / BUBBLES_PER_PAGE)))
const pagedBubbles = computed(() => {
  const start = (bubblePage.value - 1) * BUBBLES_PER_PAGE
  return filteredBubbles.value.slice(start, start + BUBBLES_PER_PAGE)
})

watch([bubbleFilter, searchQuery, bubbles], () => {
  bubblePage.value = 1
})

const filteredQuestions = computed(() => {
  const list = arenaResult.value?.question_comparison || []
  return onlyQuestionDisagreements.value ? list.filter((r) => r.disagrees) : list
})

function labelAr(lbl) {
  const v = String(lbl || '').toLowerCase()
  const map = {
    filled: 'مظللة',
    empty: 'فارغة',
    crossed: 'مشطوبة',
    half_filled: 'نصف مظللة',
    erased: 'ممسوحة',
    no_detection: 'لم يُكتشف',
    ambiguous: 'غامضة',
    unavailable: 'غير متاح',
  }
  return map[v] || lbl
}

function entropyMeta(h) {
  const val = Number(h ?? 0)
  if (val < 0.45) return { label: 'يقين عالٍ', color: 'success' }
  if (val < 1.0) return { label: 'ثقة متوسطة', color: 'warning' }
  return { label: 'حيرة عالية', color: 'error' }
}

function decisionReasonAr(reason) {
  const r = String(reason || '').trim()
  const map = {
    YOLO_OBJECT_DETECTION: 'كشف مباشر عبر YOLOv8',
    YOLO_FOUND_ZERO_BOUNDING_BOXES: 'لم يكتشف YOLOv8 أي إطار دائرة',
    YOLO_MODEL_NOT_INITIALIZED_OR_UNAVAILABLE: 'نموذج YOLOv8 غير محمّل',
  }
  return map[r] || r || 'تنبؤ خام'
}

function labelColor(lbl) {
  const v = String(lbl || '').toLowerCase()
  if (v === 'filled') return 'success'
  if (v === 'empty') return 'grey'
  if (v === 'crossed') return 'error'
  if (v === 'half_filled' || v === 'erased') return 'warning'
  return 'secondary'
}

function isActiveBubble(b) {
  const cur = inspectedBubble.value
  return Boolean(cur && cur.id === b.id)
}

function selectNextDisagreement() {
  const dis = bubbles.value.filter((b) => b.disagrees)
  if (!dis.length) return
  selectedBubble.value = dis[disagreeCursor.value % dis.length]
  disagreeCursor.value = (disagreeCursor.value + 1) % dis.length
}

function qStatusColor(st) {
  if (st === 'single') return 'success'
  if (st === 'blank') return 'grey'
  if (st === 'multi' || st === 'crossed') return 'error'
  return 'warning'
}

function jumpToDisagreements() {
  activeTab.value = 'bubbles'
  bubbleFilter.value = 'disagree'
  searchQuery.value = ''
}

function inspectQuestionBubbles(qid) {
  activeTab.value = 'bubbles'
  bubbleFilter.value = 'all'
  searchQuery.value = `Q${qid}_`
}

function openZoom(b) {
  zoomBubble.value = b
  zoomDialog.value = true
}

function openSheetZoom(src, title) {
  sheetZoomSrc.value = src
  sheetZoomTitle.value = title
  sheetZoomDialog.value = true
}

async function runArena() {
  if (!hasFiles.value) return
  isRunning.value = true
  errorMsg.value = ''
  try {
    const fd = new FormData()
    fd.append('mode', mode.value)
    fd.append('scope', scope.value)
    fd.append('include_gradcam', includeGradcam.value)
    if (mode.value === 'sheet') {
      fd.append('template_id', selectedTemplateId.value || 'auto')
    }
    if (mode.value === 'crops') {
      for (const f of fileList.value) {
        fd.append('files', f)
      }
    } else {
      fd.append('file', fileList.value[0])
    }
    const res = await omrTelemetryAPI.runModelArena(fd)
    arenaResult.value = res?.data ?? res
    activeTab.value = arenaResult.value?.sheet_overlays?.diff_sheet_b64 ? 'sheets' : 'bubbles'
    sheetViewMode.value = 'diff'
    bubbleFilter.value = 'all'
    searchQuery.value = ''
    disagreeCursor.value = 0
    hoveredBubble.value = null
    // Pre-select the first disagreement (or first bubble) so inspector panel is immediately alive!
    const allB = arenaResult.value?.bubbles || []
    selectedBubble.value = allB.find((b) => b.disagrees) || allB[0] || null
  } catch (err) {
    errorMsg.value =
      err?.response?.data?.error ||
      err?.response?.data?.detail ||
      err?.message ||
      'تعذر تشغيل مختبر مقارنة النماذج'
  } finally {
    isRunning.value = false
  }
}

onMounted(async () => {
  try {
    const res = await omrTemplatesAPI.list({ page_size: 50 })
    const raw = res?.data?.results || res?.data || []
    if (Array.isArray(raw)) {
      savedTemplates.value = raw
    }
  } catch (_) {
    // Non-blocking: base presets still work
  }
})
</script>

<style scoped>
.omr-model-arena {
  direction: rtl;
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border-color: rgba(var(--v-border-color), 0.14) !important;
}

.disagree-card {
  border-color: rgba(var(--v-theme-error), 0.45) !important;
  background: rgba(var(--v-theme-error), 0.03) !important;
}

.agree-card {
  border-color: rgba(var(--v-border-color), 0.14) !important;
}

.crop-tile {
  width: 78px;
}

.crop-img {
  width: 72px;
  height: 72px;
  object-fit: contain;
  background: #f8fafc;
  image-rendering: pixelated;
}

.zoom-img {
  width: 140px;
  height: 140px;
  object-fit: contain;
  background: #f8fafc;
  image-rendering: pixelated;
}

.crop-caption {
  font-size: 10px;
  color: rgba(var(--v-theme-on-surface), 0.72);
  margin-top: 2px;
}

.prob-pill {
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(var(--v-theme-surface-variant), 0.25);
}

.prob-top {
  background: rgba(var(--v-theme-primary), 0.14);
  font-weight: 800;
}

.row-disagree {
  background: rgba(var(--v-theme-error), 0.06);
}

.json-pre {
  max-height: 260px;
  overflow: auto;
  background: rgba(15, 23, 42, 0.94);
  color: #e2e8f0;
  font-size: 11px;
}

.font-mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

.interactive-sheet-box {
  position: relative;
  width: 100%;
  overflow: hidden;
  line-height: 0;
}

.interactive-sheet-img {
  display: block;
  width: 100%;
  height: auto;
  user-select: none;
}

.interactive-sheet-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.hotspot-circle {
  cursor: pointer;
}

.inspector-panel {
  background: rgba(var(--v-theme-surface-variant), 0.05) !important;
  border-color: rgba(var(--v-border-color), 0.18) !important;
}

.sticky-inspector {
  position: sticky;
  top: 16px;
}

.inspector-crops-grid {
  display: grid;
  gap: 8px;
  align-items: center;
}

.inspector-crops-grid.cols-3 {
  grid-template-columns: repeat(3, 1fr);
}

.inspector-crops-grid.cols-4 {
  grid-template-columns: repeat(4, 1fr);
}

.bubble-crops-grid {
  display: grid;
  gap: 10px;
  align-items: center;
  background: rgba(var(--v-theme-surface-variant), 0.05);
}

.bubble-crops-grid.cols-3 {
  grid-template-columns: repeat(3, 1fr);
}

.bubble-crops-grid.cols-4 {
  grid-template-columns: repeat(4, 1fr);
}

.cnn-dist-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 4px;
}

.cnn-dist-cell {
  font-size: 11px;
  padding: 2px 6px;
  border-radius: 5px;
  background: rgba(var(--v-theme-surface), 0.8);
  border: 1px solid rgba(var(--v-border-color), 0.12);
  color: rgba(var(--v-theme-on-surface), 0.72);
}

.cnn-dist-cell-top {
  background: rgba(var(--v-theme-primary), 0.10);
  border-color: rgba(var(--v-theme-primary), 0.35);
  color: rgb(var(--v-theme-primary));
  font-weight: 800;
}

.verdict-box-unified {
  background: rgba(var(--v-theme-primary), 0.03);
}

:deep(.v-chip--label) {
  border-radius: 6px !important;
}

.prob-row-muted {
  opacity: 0.58;
}

.mini-crop-img {
  width: 64px;
  height: 64px;
  object-fit: contain;
  background: #f8fafc;
  image-rendering: pixelated;
  transition: transform 0.15s ease;
}

.mini-crop-img:hover {
  transform: scale(1.06);
}
</style>
