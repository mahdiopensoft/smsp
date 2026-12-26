<template>
  <div class="qb-national-control-console pa-3 pa-md-6">
    <!-- حقل اختيار ملفات المظروف العام -->
    <input
      ref="fileInput"
      type="file"
      multiple
      accept="image/*,application/pdf,.zip"
      class="d-none"
      @change="handleFileSelect"
    />

    <!-- ── 1. شريط اختيار الاختبار والمظروف الامتحاني الحقيقي (نظيف ومربوط بقاعدة المظاريف) ── -->
    <filter-fields
      label="اختيار الاختبار والمظروف الامتحاني"
      class="main-card border-0 pa-4 rounded-2xl mb-4 shadow-sm"
    >
      <v-row dense class="align-center">
        <!-- 1. الاختبار والمادة -->
        <v-col cols="12" md="6" lg="4">
          <auto-list
            v-model="selectedExamId"
            name="Exam"
            :param="examFilterParam"
            placeholder="اختر الاختبار والمادة *"
            label="الاختبار والمادة"
            cols="12"
            :add="false"
            @update:model-value="onExamChange"
          />
        </v-col>

        <!-- 2. المركز الامتحاني (لتضييق قائمة المظاريف) -->
        <v-col cols="12" md="6" lg="4">
          <auto-list
            v-model="selectedEnvelopeCenterId"
            name="LocalTextOption"
            :objects="envelopeCenterOptions"
            placeholder="الكل (جميع المراكز)"
            label="المركز الامتحاني"
            icon="domain"
            cols="12"
            :add="false"
            :clearable="true"
            :disabled="!selectedExamId || loadingEnvelopes || envelopeCenterOptions.length <= 1"
            @update:model-value="onEnvelopeCenterChange"
          />
        </v-col>

        <!-- 3. المظروف الامتحاني الحقيقي للاختبار -->
        <v-col cols="12" md="6" lg="4">
          <auto-list
            v-model="selectedRealEnvelopeId"
            name="LocalTextOption"
            :objects="realEnvelopeOptions"
            placeholder="اختر المظروف الامتحاني..."
            label="المظروف الامتحاني"
            icon="package-variant-closed"
            cols="12"
            :add="false"
            :disabled="!selectedExamId || loadingEnvelopes"
            @update:model-value="onRealEnvelopeSelect"
          />
        </v-col>

        <!-- 4. قراءة / بحث سريع بباركود المظروف -->
        <v-col cols="12" sm="6" md="4" lg="3">
          <custom-text-field
            v-model="envelopeBarcodeSearch"
            label="باركود المظروف"
            placeholder="ENV-..."
            icon="barcode-scan"
            cols="12"
            :clearable="true"
            @keyup.enter="matchEnvelopeByBarcode"
            @update:model-value="matchEnvelopeByBarcode"
          />
        </v-col>

        <!-- 5. عدد الغائبين (وفق الحافظة - اختياري) -->
        <v-col cols="12" sm="6" md="2" lg="2">
          <custom-text-field
            v-model.number="currentEnvelope.absentCount"
            type="number"
            min="0"
            :max="currentEnvelope.expectedCount || 1000"
            label="عدد الغائبين"
            icon="account-remove-outline"
            cols="12"
            :clearable="false"
          />
        </v-col>
      </v-row>

      <!-- شريط بيانات المظروف الحقيقي المختار + أزرار الرفع والتشغيل -->
      <div class="d-flex align-center justify-space-between flex-wrap ga-3 pa-3 mt-2 rounded-xl border bg-surface" style="gap: 12px;">
        <div class="d-flex align-center flex-wrap ga-2" style="gap: 8px;">
          <v-chip v-if="examDetails?.exam?.title" size="small" color="secondary" variant="tonal" label class="font-weight-regular">
            <v-icon start size="15">mdi-file-document-outline</v-icon>
            {{ examDetails.exam.title }}
          </v-chip>
          <v-chip
            v-if="selectedRealEnvelope"
            size="small"
            color="info"
            variant="tonal"
            label
            class="font-weight-regular font-mono"
          >
            <v-icon start size="15">mdi-package-variant-closed</v-icon>
            {{ selectedRealEnvelope.envelope_code }}
          </v-chip>
          <v-chip
            v-else-if="selectedExamId"
            size="small"
            color="secondary"
            variant="tonal"
            label
            class="font-weight-regular"
          >
            <v-icon start size="15">mdi-qrcode-scan</v-icon>
            {{ selectedEnvelopeCenterId !== 'all' ? `مركز: ${currentEnvelope.examCenter || 'محدد'}` : 'مسح حر (تحديد تلقائي من QR الورقة)' }}
          </v-chip>

          <div v-if="selectedRealEnvelope" class="audit-cell">
            <span class="cell-label">المركز:</span>
            <bdi class="cell-val text-high-emphasis ms-1">{{ selectedRealEnvelope.examCenterName || '—' }} ({{ selectedRealEnvelope.examCenterCode || '—' }})</bdi>
          </div>

          <div v-if="selectedRealEnvelope" class="audit-cell">
            <span class="cell-label">نطاق الجلوس:</span>
            <bdi class="cell-val font-mono text-primary ms-1">{{ selectedRealEnvelope.seat_from }} ← {{ selectedRealEnvelope.seat_to }}</bdi>
          </div>

          <div v-if="currentEnvelope.expectedCount > 0" class="audit-cell">
            <span class="cell-label">المقيدون:</span>
            <bdi class="cell-val font-mono text-high-emphasis ms-1">{{ currentEnvelope.expectedCount }}</bdi>
          </div>

          <div v-if="displaySheets.length > 0" class="audit-cell">
            <span class="cell-label text-success">الممسوح:</span>
            <bdi class="cell-val font-mono text-success ms-1">{{ actualScannedCount }} / {{ expectedPresentSheets }}</bdi>
          </div>

          <span v-if="realEnvelopes.length > 0" class="text-caption text-medium-emphasis font-mono">
            ({{ filteredRealEnvelopes.length }}<template v-if="selectedEnvelopeCenterId !== 'all'"> / {{ realEnvelopes.length }}</template> مظروف)
          </span>
        </div>

        <!-- أزرار العمل الرئيسية (نظيفة بدون تكرار) -->
        <div class="d-flex align-center flex-wrap gap-2">
          <custom-btn
            type="add"
            :label="displaySheets.length > 0 ? 'رفع أوراق إضافية' : 'رفع أوراق المظروف'"
            icon="mdi-cloud-upload-outline"
            color="primary"
            class="font-weight-bold px-5"
            :disabled="!selectedExamId"
            :click="openUploadModal"
          />

          <custom-btn
            v-if="filteredRealEnvelopes.length > 1"
            type="show"
            label="المظروف التالي"
            icon="mdi-arrow-left"
            color="primary"
            variant="outlined"
            class="font-weight-bold"
            :click="prepareNextEnvelope"
          />

          <custom-btn
            type="show"
            label="سياسات التصحيح"
            title="سياسات التصحيح واحتساب الدرجات"
            icon="mdi-scale-balance"
            color="secondary"
            variant="outlined"
            density="comfortable"
            class="font-weight-bold"
            :click="() => $router.push('/omr-scoring-policy')"
          />

          <custom-btn
            type="show"
            label="مراقبة الأداء"
            title="مراقبة الأداء والذكاء الاصطناعي"
            icon="mdi-speedometer"
            color="info"
            variant="outlined"
            density="comfortable"
            class="font-weight-bold"
            :click="() => (showTelemetryDialog = true)"
          />
        </div>
      </div>
    </filter-fields>

    <!-- ── 2. جدول نتائج التصحيح والمطابقة والإجراء التالي (نظيف ومباشر بدون أشرطة مكررة) ── -->
    <v-card class="main-card rounded-2xl border mb-5 overflow-hidden shadow-sm bg-surface">
      <!-- شريط واحد يجمع التبويبات + أزرار الخطوة التالية بعد التصحيح -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 px-4 border-b bg-surface">
        <v-tabs v-model="activeConsoleTab" color="primary" density="comfortable" class="bg-transparent">
          <v-tab value="scanned" class="font-weight-bold">
            <v-icon start size="18">mdi-file-document-check-outline</v-icon>
            الأوراق المصححة
            <v-chip size="x-small" color="primary" variant="tonal" class="ms-2 font-weight-black font-mono rounded-s">
              {{ displaySheets.length }}
            </v-chip>
          </v-tab>

          <v-tab value="roster" class="font-weight-bold">
            <v-icon start size="18">mdi-clipboard-list-outline</v-icon>
            حافظة طلاب المظروف
            <v-chip size="x-small" color="secondary" variant="tonal" class="ms-2 font-weight-black font-mono rounded-s">
              {{ registeredStudents.length }}
            </v-chip>
          </v-tab>

          <v-tab v-if="needsReviewSheets.length > 0" value="needs_review" class="font-weight-bold">
            <v-icon start size="18" color="error">mdi-alert-circle-outline</v-icon>
            تحتاج تدقيق
            <v-chip size="x-small" color="error" variant="tonal" class="ms-2 font-weight-black font-mono rounded-s">
              {{ needsReviewSheets.length }}
            </v-chip>
          </v-tab>
        </v-tabs>

        <!-- أزرار الخطوة التالية الصحيحة في مسار التصحيح (بدون ترحيل مبكر للكنترول) -->
        <div v-if="displaySheets.length > 0" class="d-flex align-center flex-wrap gap-2 py-2">
          <custom-btn
            v-if="needsReviewSheets.length > 0"
            type="show"
            :label="`التدقيق البشري (${needsReviewSheets.length})`"
            color="warning"
            variant="tonal"
            icon="mdi-eye-check-outline"
            density="comfortable"
            class="font-weight-bold"
            :click="() => $router.push(`/omr-human-review?exam=${selectedExamId}`)"
          />

          <custom-btn
            type="show"
            label="سجل الأوراق المصححة"
            icon="mdi-file-document-check-outline"
            color="primary"
            variant="tonal"
            density="comfortable"
            class="font-weight-bold"
            :click="() => $router.push(`/omr-submissions?exam=${selectedExamId}`)"
          />

          <custom-btn
            type="show"
            label="التحقق والمطابقة"
            icon="mdi-shield-check-outline"
            color="secondary"
            variant="outlined"
            density="comfortable"
            class="font-weight-bold"
            :click="() => $router.push(`/omr-verification?exam=${selectedExamId}`)"
          />
        </div>
      </div>

            <v-card-text class="pa-4 bg-surface">
              <!-- ═══════════ التبويب 1: الأوراق الممسوحة بالمظروف ═══════════ -->
              <div v-if="activeConsoleTab === 'scanned'">
                <!-- في حال لم يتم سحب أي ورقة بعد -->
                <div v-if="displaySheets.length === 0" class="pa-8 text-center">
                  <v-avatar size="60" color="primary" variant="tonal" class="mb-3 rounded-2xl">
                    <v-icon size="30" color="primary">mdi-cloud-upload-outline</v-icon>
                  </v-avatar>
                  <div class="text-subtitle-1 font-weight-bold mb-1">لا توجد أوراق ممسوحة في هذا المظروف حتى الآن</div>
                  <div class="text-caption text-medium-emphasis mb-4">
                    اضغط على «رفع أوراق المظروف» لاختيار صور أو ملف PDF لأوراق الإجابة وبدء التصحيح الآلي
                  </div>
                  <custom-btn
                    type="add"
                    label="رفع أوراق المظروف للمسح"
                    icon="mdi-cloud-upload-outline"
                    color="primary"
                    class="font-weight-bold px-5"
                    :disabled="!selectedExamId"
                    :click="openUploadModal"
                  />
                </div>

                <!-- في حال وجود أوراق ممسوحة -->
                <div v-else>
                  <!-- تنبيه أمني إذا تم رصد أوراق دخيلة لا تخص حافظة القاعة (تصميم هادئ رسمي) -->
                  <div
                    v-if="intruderSheets.length > 0"
                    class="official-notice-box mb-3 pa-3 rounded-lg border d-flex align-start gap-3"
                  >
                    <v-icon color="primary" size="20" class="mt-0.5 flex-shrink-0">mdi-shield-alert-outline</v-icon>
                    <div class="flex-grow-1">
                      <div class="text-caption font-weight-bold text-high-emphasis mb-1">
                        تنبيه تدقيق ومطابقة — رصد ورقة دخيلة:
                      </div>
                      <div class="text-caption text-medium-emphasis font-weight-regular" style="line-height: 1.6;">
                        تم رصد {{ intruderSheets.length }} ورقة تم مسحها ولا تتبع كشف الطلاب المقيدين في هذه القاعة (مثل رقم الجلوس: {{ intruderSheets.map(s => s.seat_number).join(', ') }}). تم عزلها تلقائياً للتدقيق البشري لحماية كنترول القاعة.
                      </div>
                    </div>
                  </div>

                  <!-- العرض الجدولي المعياري (Table View) -->
                  <div>
                    <custom-data-table
                      v-model="selectedScannedSheets"
                      :items="scannedSheetsTableItems"
                      :getData="getScannedSheetsData"
                      :headers="scannedSheetsHeaders"
                      :hasFilter="false"
                      :log="false"
                      :restore="false"
                      :search="true"
                      class="bg-transparent"
                    
        :actionList="(item) => ([ { label: 'معاينة الورقة الضوئية', icon: 'eye-outline', color: 'primary', onClick: () => openSheetPreview(item) }, ]).filter((a) => a && a.show !== false).map((a) => ({ title_ar: a.label, title_en: a.label, click: a.onClick }))">
                      <template v-slot:item-slot="{ item, key }">
                        <!-- رقم الجلوس -->
                        <template v-if="key === 'seat_number'">
                          <span class="seat-number-box font-mono">
                            {{ item.seat_number || '—' }}
                          </span>
                        </template>

                        <!-- اسم الطالب -->
                        <template v-else-if="key === 'student_name'">
                          <span class="font-weight-bold text-body-2 text-on-surface">{{ item.student_name || 'طالب غير محدد' }}</span>
                        </template>

                        <!-- نموذج الأسئلة -->
                        <template v-else-if="key === 'model_code'">
                          <span class="font-mono font-weight-bold text-body-2">{{ item.model_code || 'A' }}</span>
                        </template>

                        <!-- مطابقة الحافظة -->
                        <template v-else-if="key === 'roster_match'">
                          <span v-if="item.roster_match" class="text-success font-weight-bold text-body-2">مقيد بالقاعة</span>
                          <span v-else class="text-error font-weight-bold text-body-2">ورقة دخيلة</span>
                        </template>

                        <!-- الدرجة -->
                        <template v-else-if="key === 'score'">
                          <span class="font-weight-black font-mono text-body-2 text-on-surface">
                            {{ item.score != null ? item.score : 0 }} / {{ item.max_score || 40 }}
                          </span>
                        </template>

                        <!-- النسبة -->
                        <template v-else-if="key === 'percentage'">
                          <span class="font-weight-bold font-mono text-body-2 text-success">{{ item.percentage || 0 }}%</span>
                        </template>

                        <!-- حالة التصحيح -->
                        <template v-else-if="key === 'status'">
                          <v-tooltip v-if="item.status === 'duplicate_seat_conflict'" :text="item.error_message || 'ورقة مكررة لنفس رقم الجلوس داخل الدفعة'" location="top">
                            <template #activator="{ props: tipProps }">
                              <v-chip v-bind="tipProps" size="small" color="error" variant="flat" class="font-weight-bold">
                                تعارض: ورقة مكررة
                              </v-chip>
                            </template>
                          </v-tooltip>
                          <v-chip
                            v-else-if="item.status === 'locked_in_control'"
                            size="small"
                            color="deep-purple"
                            variant="flat"
                            class="font-weight-bold"
                          >
                            مقفل بالكنترول
                          </v-chip>
                          <v-tooltip v-else-if="String(item.status || '').toLowerCase() === 'failed' || item.processing_failed" :text="item.error_message || 'فشل في معالجة الورقة'" location="top">
                            <template #activator="{ props: tipProps }">
                              <v-chip v-bind="tipProps" size="small" color="error" variant="tonal" class="font-weight-bold">
                                خطأ معالجة
                              </v-chip>
                            </template>
                          </v-tooltip>
                          <v-chip
                            v-else-if="String(item.status || '').toLowerCase() === 'needs_review' || item.needs_review"
                            size="small"
                            color="warning"
                            variant="flat"
                            class="font-weight-bold"
                          >
                            تدقيق بشري
                          </v-chip>
                          <v-chip
                            v-else
                            size="small"
                            color="success"
                            variant="flat"
                            class="font-weight-bold"
                          >
                            معتمد وسليم
                          </v-chip>
                        </template>

                        <!-- المعاينة -->
                        
                      </template>
                    </custom-data-table>
                  </div>
                </div>
              </div>

              <!-- ═══════════ التبويب 2: حافظة كشف الطلاب والمطابقة اللحظية ═══════════ -->
              <div v-else-if="activeConsoleTab === 'roster'">
                <div v-if="registeredStudents.length > 0">
                  <custom-data-table
                    v-model="selectedRegisteredStudents"
                    :items="regStudentsTableItems"
                    :getData="getRegStudentsData"
                    :headers="regStudentsHeaders"
                    :customLoading="loadingExams"
                    :hasFilter="false"
                    :log="false"
                    :restore="false"
                    :search="true"
                    class="bg-transparent"
                  
        :actionList="(item) => ([ { label: 'معاينة الورقة الممسوحة', icon: 'eye-outline', color: 'primary', show: Boolean(item.matchedSheet), onClick: () => openSheetPreview(item.matchedSheet) }, ]).filter((a) => a && a.show !== false).map((a) => ({ title_ar: a.label, title_en: a.label, click: a.onClick }))">
                    <template v-slot:item-slot="{ item, key }">
                      <!-- رقم الجلوس -->
                      <template v-if="key === 'seat_number'">
                        <span class="seat-number-box font-mono">
                          {{ item.seat_number }}
                        </span>
                      </template>

                      <!-- اسم الطالب -->
                      <template v-else-if="key === 'student_name'">
                        <span class="font-weight-bold text-body-2 text-on-surface">{{ item.student_name || 'طالب مقيد' }}</span>
                      </template>

                      <!-- النموذج المخصص -->
                      <template v-else-if="key === 'model_code'">
                        <span class="font-mono font-weight-bold text-body-2">{{ item.model_code || 'A' }}</span>
                      </template>

                      <!-- المدرسة -->
                      <template v-else-if="key === 'school_name'">
                        <span class="text-body-2">{{ item.school_name || '-' }}</span>
                      </template>
                      <!-- المركز الامتحاني -->
                      <template v-else-if="key === 'center_name'">
                        <span class="text-body-2">{{ item.center_name ? (item.center_code ? `${item.center_name} (${item.center_code})` : item.center_name) : '-' }}</span>
                      </template>

                      <!-- حالة سحب الورقة بالماسح (ديناميكية لحظية) -->
                      <template v-else-if="key === 'scan_status'">
                        <v-chip v-if="item.scan_status === 'scanned'" size="small" color="success" variant="tonal" label class="font-weight-regular">
                          تم المسح والتصحيح
                        </v-chip>
                        <v-chip v-else-if="item.scan_status === 'needs_review'" size="small" color="warning" variant="tonal" label class="font-weight-regular">
                          تدقيق بشري
                        </v-chip>
                        <v-chip v-else-if="item.scan_status === 'missing'" size="small" color="error" variant="tonal" label class="font-weight-regular">
                          ورقة مفقودة (عجز)
                        </v-chip>
                        <v-chip v-else size="small" color="secondary" variant="tonal" label class="font-weight-regular">
                          بانتظار السحب
                        </v-chip>
                      </template>

                      <!-- النتيجة والدرجة المحسوبة -->
                      <template v-else-if="key === 'student_score'">
                        <span v-if="item.matchedSheet" class="font-weight-black font-mono text-body-2 text-primary">
                          {{ item.matchedSheet.score != null ? item.matchedSheet.score : 0 }} / {{ item.matchedSheet.max_score || 40 }}
                        </span>
                        <span v-else class="text-caption text-medium-emphasis">—</span>
                      </template>

                      <!-- إجراءات المعاينة -->
                      
                    </template>
                  </custom-data-table>
                </div>

                <div v-else class="pa-8 text-center">
                  <v-avatar size="64" color="primary" variant="tonal" class="mb-3 rounded-2xl">
                    <v-icon size="32" color="primary">mdi-account-group-outline</v-icon>
                  </v-avatar>
                  <div class="text-subtitle-1 font-weight-bold">لا توجد بيانات طلاب مقيدين مسجلة في هذا الاختبار</div>
                  <div class="text-caption text-medium-emphasis">يرجى التحقق من اختيار الاختبار والمركز الامتحاني من الفلاتر أعلاه</div>
                </div>
              </div>

              <!-- ═══════════ التبويب 3: أوراق تحتاج تدقيق بشري ═══════════ -->
              <div v-else-if="activeConsoleTab === 'needs_review'">
                <div class="pa-3 mb-3 rounded-xl border bg-surface d-flex align-center justify-space-between flex-wrap gap-2">
                  <div class="d-flex align-center gap-2">
                    <v-avatar color="warning" variant="tonal" size="32" class="rounded-lg">
                      <v-icon color="warning" size="18">mdi-alert-octagon-outline</v-icon>
                    </v-avatar>
                    <div>
                      <span class="text-subtitle-2 font-weight-black text-warning">
                        أوراق معزولة تتطلب تدقيقاً بشرياً ({{ needsReviewSheets.length }} ورقة)
                      </span>
                      <div class="text-caption text-medium-emphasis">
                        تم عزل هذه الأوراق لحماية درجات المظروف نظراً لوجود أوراق من اختبار آخر، أو باركود غير مقروء، أو تظليلات ملتبسة.
                      </div>
                    </div>
                  </div>

                  <custom-btn
                    type="show"
                    label="فتح شاشة التدقيق البشري الشاملة"
                    color="warning"
                    variant="tonal"
                    density="comfortable"
                    class="font-weight-bold"
                    :click="() => $router.push(`/omr-human-review?exam=${selectedExamId}`)"
                  />
                </div>

                <custom-data-table
                  v-model="selectedNeedsReviewSheets"
                  :items="needsReviewTableItems"
                  :getData="getNeedsReviewData"
                  :headers="needsReviewHeaders"
                  :hasFilter="false"
                  :log="false"
                  :restore="false"
                  :search="true"
                  class="bg-transparent"
                
        :actionList="(item) => ([ { label: 'معاينة وتدقيق', icon: 'eye-outline', color: 'primary', onClick: () => openSheetPreview(item) }, ]).filter((a) => a && a.show !== false).map((a) => ({ title_ar: a.label, title_en: a.label, click: a.onClick }))">
                  <template v-slot:item-slot="{ item, key }">
                    <template v-if="key === 'seat_number'">
                      <span class="seat-number-box font-mono">
                        {{ item.seat_number || '—' }}
                      </span>
                    </template>
                    <template v-else-if="key === 'student_name'">
                      <span class="font-weight-bold text-body-2 text-on-surface">{{ item.student_name || 'طالب غير محدد' }}</span>
                    </template>
                    <template v-else-if="key === 'model_code'">
                      <span class="font-mono font-weight-bold text-body-2">{{ item.model_code || 'A' }}</span>
                    </template>
                    <template v-else-if="key === 'error_message'">
                      <span class="text-caption font-weight-bold text-error" style="line-height: 1.5;">
                        {{ item.error_message || 'مطلوب تدقيق بشري للورقة' }}
                      </span>
                    </template>
                    
                  </template>
                </custom-data-table>
              </div>
            </v-card-text>
          </v-card>


    <!-- ── نافذة معاينة ورقة الطالب (Sheet Details Dialog) ── -->
    <custom-dialog
      v-model="previewDialog"
      :title="activePreviewSheet?.student_name || 'ورقة طالب بدون اسم'"
      width="1100"
      height="90vh"
    >
      <div v-if="activePreviewSheet">
        <p class="text-caption text-medium-emphasis mb-3">
          تفاصيل ورقة إجابة الطالب وتدقيق دوائر الماسح الضوئي (OMR)
        </p>

        <!-- ── شريط بيانات ورقة الطالب: مربعات رسمية متناسقة وهادئة ── -->
        <div class="d-flex align-center flex-wrap gap-2 pb-3 mb-3 border-b official-meta-strip">
          <!-- رقم الجلوس -->
          <div class="official-meta-box">
            <span class="meta-label">رقم الجلوس</span>
            <span class="meta-val font-mono">{{ activePreviewSheet.seat_number || '—' }}</span>
          </div>

          <!-- نموذج الأسئلة -->
          <div class="official-meta-box">
            <span class="meta-label">النموذج</span>
            <span class="meta-val font-mono">{{ activePreviewSheet.model_code || 'A' }}</span>
          </div>

          <!-- حالة التدقيق والاعتماد -->
          <div
            class="official-meta-box"
            :class="isNeedsReview(activePreviewSheet) ? 'status-box-warning' : 'status-box-success'"
          >
            <span class="meta-label">الحالة</span>
            <span class="meta-val d-flex align-center gap-1">
              <v-icon size="14">
                {{ isNeedsReview(activePreviewSheet) ? 'mdi-alert-circle-outline' : 'mdi-check-circle-outline' }}
              </v-icon>
              {{ isNeedsReview(activePreviewSheet) ? 'يحتاج تدقيق' : 'معتمد وسليم' }}
            </span>
          </div>

          <!-- الدرجة المحسوبة -->
          <div class="official-meta-box">
            <span class="meta-label">الدرجة المحسوبة</span>
            <span class="meta-val font-mono">
              {{ activePreviewSheet.score != null ? activePreviewSheet.score : 0 }} / {{ activePreviewSheet.max_score != null ? activePreviewSheet.max_score : ((activePreviewSheet.questions || []).length || 50) }}
              <span class="text-caption font-weight-medium text-medium-emphasis ms-1">({{ activePreviewSheet.percentage }}%)</span>
            </span>
          </div>

          <!-- تفصيل الأسئلة والإجابات كمربع مدمج ومتناسق -->
          <div class="official-meta-box official-meta-stats-box">
            <div class="d-flex align-center gap-3">
              <div>
                <span class="meta-label">الأسئلة</span>
                <span class="meta-val font-mono">{{ (activePreviewSheet.questions || []).length }}</span>
              </div>
              <v-divider vertical class="mx-1" style="height: 22px;" />
              <div>
                <span class="meta-label text-success">صحيحة</span>
                <span class="meta-val font-mono text-success">{{ previewCounts.correct }}</span>
              </div>
              <v-divider vertical class="mx-1" style="height: 22px;" />
              <div>
                <span class="meta-label text-error">خاطئة</span>
                <span class="meta-val font-mono text-error">{{ previewCounts.wrong }}</span>
              </div>
              <v-divider vertical class="mx-1" style="height: 22px;" />
              <div v-if="previewCounts.crossed > 0">
                <span class="meta-label text-purple">مشطوب</span>
                <span class="meta-val font-mono text-purple">{{ previewCounts.crossed }}</span>
              </div>
              <v-divider v-if="previewCounts.crossed > 0" vertical class="mx-1" style="height: 22px;" />
              <div v-if="previewCounts.halfFilled > 0">
                <span class="meta-label text-deep-orange">نصف مظلل</span>
                <span class="meta-val font-mono text-deep-orange">{{ previewCounts.halfFilled }}</span>
              </div>
              <v-divider v-if="previewCounts.halfFilled > 0" vertical class="mx-1" style="height: 22px;" />
              <div v-if="previewCounts.multiple > 0">
                <span class="meta-label text-warning">مزدوج</span>
                <span class="meta-val font-mono text-warning">{{ previewCounts.multiple }}</span>
              </div>
              <v-divider v-if="previewCounts.multiple > 0" vertical class="mx-1" style="height: 22px;" />
              <div>
                <span class="meta-label text-medium-emphasis">لم يُجب</span>
                <span class="meta-val font-mono text-medium-emphasis">{{ previewCounts.empty }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- تنبيه تفصيلي عند وجود خطأ في مطابقة الطالب أو الاختبار (تصميم هادئ رسمي) -->
        <div
          v-if="activePreviewSheet.error_message"
          class="official-notice-box mx-4 mt-3 mb-1 pa-3 rounded-lg border d-flex align-start gap-3"
        >
          <v-icon color="warning" size="20" class="mt-0.5 flex-shrink-0">mdi-alert-circle-outline</v-icon>
          <div class="flex-grow-1">
            <div class="text-caption font-weight-bold text-high-emphasis mb-1">
              تنبيه تدقيق ومطابقة الورقة:
            </div>
            <div class="text-caption text-medium-emphasis font-weight-regular" style="white-space: pre-wrap; line-height: 1.6;">
              {{ activePreviewSheet.error_message }}
            </div>
          </div>
        </div>

        <!-- تبويبات العرض الموحدة (v-tabs) -->
        <v-tabs v-model="previewMode" color="primary" density="comfortable" class="border-b px-4 bg-surface">
          <v-tab value="questions" class="font-weight-bold">
            <v-icon start size="18">mdi-format-list-numbered</v-icon>
            جدول تفصيل الأسئلة والدوائر ({{ (activePreviewSheet.questions || []).length }})
          </v-tab>
          <v-tab value="annotated" class="font-weight-bold">
            <v-icon start size="18">mdi-check-circle-outline</v-icon>
            ورقة فحص وتدقيق الذكاء الاصطناعي
          </v-tab>
          <v-tab value="original" class="font-weight-bold">
            <v-icon start size="18">mdi-image-outline</v-icon>
            الورقة الممسوحة الأصلية
          </v-tab>
        </v-tabs>

        <v-card-text class="pa-4 bg-surface" style="max-height: 72vh;">
          <!-- ── جدول تفصيل الأسئلة والدوائر بالجدول الموحد (custom-data-table) ── -->
          <div v-if="previewMode === 'questions'">
            <div class="main-card rounded-2xl overflow-hidden mb-2 border">
              <custom-data-table
                :items="previewQuestionsTableItems"
                :getData="getPreviewQuestionsData"
                :headers="previewQuestionsHeaders"
                :hasFilter="false"
                :log="false"
                :restore="false"
                :numbering="false"
                :showSelect="false"
                :actions="false"
                :search="true"
                class="bg-transparent"
              >
                <template v-slot:item-slot="{ item, key }">
                  <!-- رقم السؤال -->
                  <template v-if="key === 'question_number'">
                    <div class="text-center py-1">
                      <span class="font-weight-bold text-body-2 text-high-emphasis">
                        {{ item.question_number }}
                      </span>
                    </div>
                  </template>

                  <!-- الإجابة النموذجية المعتمدة -->
                  <template v-else-if="key === 'correct_choice'">
                    <div class="text-center font-weight-bold font-mono text-success">
                      {{ item.correct_choice && item.correct_choice !== '—' ? item.correct_choice : '—' }}
                    </div>
                  </template>

                  <!-- تظليل الطالب المكتشف -->
                  <template v-else-if="key === 'marked_choice'">
                    <div
                      class="text-center font-weight-bold font-mono"
                      :class="
                        item.is_crossed ? 'text-purple'
                        : (item.is_half_filled ? 'text-deep-orange'
                        : (item.is_multiple || item.is_ambiguous ? 'text-warning'
                        : (item.is_marked ? (item.is_correct ? 'text-primary' : 'text-error') : 'text-medium-emphasis')))
                      "
                    >
                      {{ item.detected_choices_label }}
                    </div>
                  </template>

                  <!-- حالة الدائرة -->
                  <template v-else-if="key === 'bubble_status'">
                    <div
                      class="text-center text-body-2"
                      :class="
                        item.is_crossed ? 'text-purple font-weight-bold'
                        : (item.is_half_filled ? 'text-deep-orange font-weight-bold'
                        : (item.is_multiple || item.is_ambiguous ? 'text-warning font-weight-bold'
                        : (item.is_marked ? 'text-success font-weight-medium' : 'text-medium-emphasis')))
                      "
                    >
                      {{ item.bubble_status_label }}
                    </div>
                  </template>

                  <!-- النتيجة -->
                  <template v-else-if="key === 'status'">
                    <div class="text-center">
                      <v-chip
                        v-if="item.is_crossed"
                        size="small"
                        color="purple"
                        variant="tonal"
                        class="font-weight-bold text-caption px-2"
                      >
                        مشطوب (تدقيق)
                      </v-chip>
                      <v-chip
                        v-else-if="item.is_half_filled"
                        size="small"
                        color="deep-orange"
                        variant="tonal"
                        class="font-weight-bold text-caption px-2"
                      >
                        نصف مظللة (تدقيق)
                      </v-chip>
                      <v-chip
                        v-else-if="item.is_multiple"
                        size="small"
                        color="warning"
                        variant="tonal"
                        class="font-weight-bold text-caption px-2"
                      >
                        تظليل مزدوج (تدقيق)
                      </v-chip>
                      <v-chip
                        v-else-if="item.is_ambiguous"
                        size="small"
                        color="warning"
                        variant="tonal"
                        class="font-weight-bold text-caption px-2"
                      >
                        غامض / تعارض (تدقيق)
                      </v-chip>
                      <v-chip
                        v-else-if="!item.is_marked"
                        size="small"
                        color="secondary"
                        variant="tonal"
                        class="font-weight-bold text-caption px-2"
                      >
                        لم يُجب
                      </v-chip>
                      <v-chip
                        v-else-if="item.is_correct"
                        size="small"
                        color="success"
                        variant="tonal"
                        class="font-weight-bold text-caption px-2"
                      >
                        {{ item.evaluation_status === 'DOMINANT_FILL_CORRECT' ? 'صحيحة (اعتماد الأغمق)' : (item.evaluation_status === 'MULTI_PARTIAL_50' ? 'نصف الدرجة (مزدوج)' : 'صحيحة') }}
                      </v-chip>
                      <v-chip
                        v-else
                        size="small"
                        color="error"
                        variant="tonal"
                        class="font-weight-bold text-caption px-2"
                      >
                        {{ item.evaluation_status === 'DOMINANT_FILL_WRONG' ? 'خاطئة (اعتماد الأغمق)' : 'خاطئة' }}
                      </v-chip>
                      <div
                        v-if="item.policy_note"
                        class="text-caption text-medium-emphasis mt-1"
                        style="font-size: 11px; line-height: 1.35;"
                      >
                        {{ item.policy_note }}
                      </div>
                    </div>
                  </template>

                  <!-- الدرجة -->
                  <template v-else-if="key === 'score'">
                    <div class="text-center font-weight-bold font-mono" :class="item.score > 0 ? 'text-success' : 'text-medium-emphasis'">
                      {{ item.score }}
                    </div>
                  </template>
                </template>
              </custom-data-table>
            </div>
          </div>

          <!-- عرض ورقة التدقيق والذكاء الاصطناعي -->
          <div v-else-if="previewMode === 'annotated'" class="text-center pa-4 border rounded-2xl mb-2 position-relative bg-surface">
            <div v-if="!activePreviewSheet.annotated_url && !activePreviewSheet.aligned_image && !activePreviewSheet.image_url && !activePreviewSheet.original_image" class="py-12 text-medium-emphasis">
              <v-icon size="48" color="medium-emphasis" class="mb-2">mdi-image-off-outline</v-icon>
              <div class="text-subtitle-1 font-weight-bold">لا توجد صورة متوفرة لورقة هذا الطالب</div>
              <div class="text-caption">تم تسجيل بيانات التصحيح الضوئي مباشرة بدون تخزين الصورة النقطية</div>
            </div>
            <template v-else>
              <v-img 
                :src="resolveImageUrl(activePreviewSheet.annotated_url || activePreviewSheet.aligned_image || activePreviewSheet.image_url || activePreviewSheet.original_image)" 
                max-height="600" 
                contain 
                class="rounded-xl border bg-grey-lighten-4" 
              >
                <template v-slot:placeholder>
                  <div class="d-flex align-center justify-center fill-height">
                    <v-progress-circular indeterminate color="primary" />
                  </div>
                </template>
                <template v-slot:error>
                  <div class="py-8 text-medium-emphasis">
                    <v-icon size="36" color="warning" class="mb-2">mdi-alert-circle-outline</v-icon>
                    <div class="text-caption">تعذر تحميل ملف الصورة من المسار:</div>
                    <div class="text-caption font-mono text-primary mt-1">{{ resolveImageUrl(activePreviewSheet.annotated_url || activePreviewSheet.aligned_image || activePreviewSheet.image_url || activePreviewSheet.original_image) }}</div>
                  </div>
                </template>
              </v-img>
              <div class="d-flex flex-wrap align-center justify-center gap-4 mt-3 pa-2 rounded-xl border text-caption font-weight-bold">
                <span class="d-inline-flex align-center gap-1 text-success">
                  <svg width="16" height="16" viewBox="0 0 18 18"><circle cx="9" cy="9" r="6.5" fill="none" stroke="#00d200" stroke-width="2.4" /></svg>
                  إجابة صحيحة
                </span>
                <span class="d-inline-flex align-center gap-1 text-error">
                  <svg width="16" height="16" viewBox="0 0 18 18"><circle cx="9" cy="9" r="7" fill="#dc0000" /><line x1="6" y1="6" x2="12" y2="12" stroke="#fff" stroke-width="1.8" /><line x1="12" y1="6" x2="6" y2="12" stroke="#fff" stroke-width="1.8" /></svg>
                  إجابة خاطئة
                </span>
                <span class="d-inline-flex align-center gap-1" style="color: #8c28be;">
                  <svg width="16" height="16" viewBox="0 0 18 18"><circle cx="9" cy="9" r="7" fill="none" stroke="#8c28be" stroke-width="2.4" /><circle cx="9" cy="9" r="4.2" fill="none" stroke="#ffa500" stroke-width="1.6" /></svg>
                  تظليل مزدوج / تعارض (تدقيق)
                </span>
                <span class="d-inline-flex align-center gap-1 text-deep-orange">
                  <svg width="16" height="16" viewBox="0 0 18 18"><circle cx="9" cy="9" r="7" fill="none" stroke="#ff8c00" stroke-width="2.4" /><circle cx="9" cy="9" r="4.2" fill="none" stroke="#ffcd00" stroke-width="1.5" /></svg>
                  نصف مظللة / جزئي
                </span>
                <span class="d-inline-flex align-center gap-1 text-purple">
                  <svg width="16" height="16" viewBox="0 0 18 18"><rect x="2" y="2" width="14" height="14" fill="none" stroke="#d700a5" stroke-width="2.2" /><line x1="5.5" y1="5.5" x2="12.5" y2="12.5" stroke="#d700a5" stroke-width="1.7" /><line x1="12.5" y1="5.5" x2="5.5" y2="12.5" stroke="#d700a5" stroke-width="1.7" /></svg>
                  مشطوب / علامة غير معتمدة (✗ / ✓ / —)
                </span>
                <span class="d-inline-flex align-center gap-1" style="color: #00afc8;">
                  <svg width="16" height="16" viewBox="0 0 18 18"><circle cx="9" cy="9" r="6.5" fill="none" stroke="#00afc8" stroke-width="2" /></svg>
                  أثر مسح بالممحاة
                </span>
                <span class="d-inline-flex align-center gap-1 text-medium-emphasis">
                  <svg width="16" height="16" viewBox="0 0 18 18"><circle cx="9" cy="9" r="6.5" fill="none" stroke="#28a0f0" stroke-width="1.2" /><circle cx="9" cy="9" r="1.4" fill="#505050" /></svg>
                  دائرة فارغة
                </span>
              </div>
            </template>
          </div>

          <!-- عرض الورقة الممسوحة الأصلية -->
          <div v-else-if="previewMode === 'original'" class="text-center pa-4 border rounded-2xl mb-2 bg-surface">
            <div v-if="!activePreviewSheet.image_url && !activePreviewSheet.original_image" class="py-12 text-medium-emphasis">
              <v-icon size="48" color="medium-emphasis" class="mb-2">mdi-image-off-outline</v-icon>
              <div class="text-subtitle-1 font-weight-bold">لا توجد صورة أصلية متوفرة</div>
            </div>
            <v-img 
              v-else 
              :src="resolveImageUrl(activePreviewSheet.image_url || activePreviewSheet.original_image)" 
              max-height="600" 
              contain 
              class="rounded-xl border bg-grey-lighten-4"
            >
              <template v-slot:placeholder>
                <div class="d-flex align-center justify-center fill-height">
                  <v-progress-circular indeterminate color="primary" />
                </div>
              </template>
              <template v-slot:error>
                <div class="py-8 text-medium-emphasis">
                  <v-icon size="36" color="warning" class="mb-2">mdi-alert-circle-outline</v-icon>
                  <div class="text-caption">تعذر تحميل الصورة الأصلية من المسار:</div>
                  <div class="text-caption font-mono text-primary mt-1">{{ resolveImageUrl(activePreviewSheet.image_url || activePreviewSheet.original_image) }}</div>
                </div>
              </template>
            </v-img>
          </div>
        </v-card-text>
      </div>

      <template #actions>
        <div v-if="activePreviewSheet" class="d-flex align-center justify-space-between w-100 flex-wrap gap-2">
          <div class="text-caption text-medium-emphasis">
            تم فحص وتحليل الورقة آلياً عبر محرك التصحيح الضوئي الذكي OMR
          </div>
          <div class="d-flex align-center gap-2">
            <custom-btn
              v-if="activePreviewSheet.status === 'NEEDS_REVIEW' || activePreviewSheet.needs_review"
              type="show"
              label="الانتقال للمراجعة البشرية"
              color="warning"
              variant="flat"
              class="font-weight-bold"
              :click="() => $router.push(`/omr-human-review?exam=${selectedExamId}`)"
            />
            <custom-btn
              type="cancel"
              label="إغلاق النافذة"
              class="font-weight-bold"
              :click="() => previewDialog = false"
            />
          </div>
        </div>
      </template>
    </custom-dialog>

    <!-- ── نافذة رفع ومعالجة أوراق المظروف الاحترافية (مطابقة لنمط ImportExcel في الكور) ── -->
    <v-dialog v-model="showUploadDialog" max-width="820" :persistent="isGrading">
      <v-card class="omr-import-card d-flex flex-column rounded-2xl overflow-hidden" elevation="0" dir="rtl">
        <!-- Header matching Core ImportExcel -->
        <div class="omr-import-header">
          <div class="omr-import-header__brand">
            <div class="omr-import-header__icon">
              <v-icon size="22" color="info">mdi-file-document-multiple-outline</v-icon>
            </div>
            <div style="min-width: 0;">
              <div class="omr-import-header__title">رفع ومعالجة أوراق الإجابة (OMR)</div>
              <div class="omr-import-header__subtitle text-truncate">
                <bdi v-if="selectedRealEnvelope" class="font-mono">{{ selectedRealEnvelope.envelope_code }}</bdi>
                <span v-if="selectedRealEnvelope"> — {{ selectedRealEnvelope.examCenterName }} (<bdi dir="ltr">{{ selectedRealEnvelope.seat_from }}–{{ selectedRealEnvelope.seat_to }}</bdi>)</span>
                <span v-else>مسح حر — سيتم التعرف تلقائياً على الطالب والنموذج من QR الورقة</span>
              </div>
            </div>
          </div>

          <div class="omr-steps-track flex-shrink-0">
            <template v-for="(s, i) in [
              { label: 'اختيار الأوراق', icon: 'mdi-cloud-upload-outline' },
              { label: 'معالجة AI', icon: 'mdi-robot-outline' },
              { label: 'النتائج', icon: 'mdi-check-decagram-outline' }
            ]" :key="i">
              <div v-if="i > 0" class="omr-steps-track__line" :class="{ 'is-done': uploadModalStep > i }" />
              <div class="omr-steps-track__step">
                <div class="omr-steps-track__bubble" :class="{ 'is-active': uploadModalStep === i + 1, 'is-done': uploadModalStep > i + 1, 'is-pending': uploadModalStep < i + 1 }">
                  <v-icon v-if="uploadModalStep > i + 1" size="14" color="white">mdi-check</v-icon>
                  <v-icon v-else size="14" :color="uploadModalStep === i + 1 ? 'white' : 'grey-lighten-1'">{{ s.icon }}</v-icon>
                </div>
                <div class="omr-steps-track__label" :class="{ 'is-active': uploadModalStep === i + 1, 'is-done': uploadModalStep > i + 1 }">{{ s.label }}</div>
              </div>
            </template>
          </div>
        </div>

        <v-divider />

        <!-- Content -->
        <div class="pa-5">
          <!-- Step 1: Dropzone & File Picker -->
          <div v-if="!isGrading && !gradingFailed">
            <div
              class="omr-dropzone"
              :class="{ 'is-dragover': isDragging, 'is-active': batchFiles.length > 0 }"
              @dragover.prevent="isDragging = true"
              @dragleave.prevent="isDragging = false"
              @drop.prevent="handleDrop"
            >
              <div class="omr-dropzone__icon" :class="{ 'is-ok': batchFiles.length > 0 }">
                <v-icon size="38" :color="batchFiles.length > 0 ? 'success' : 'primary'">
                  {{ batchFiles.length > 0 ? 'mdi-check-circle-outline' : 'mdi-cloud-upload-outline' }}
                </v-icon>
              </div>
              <div class="text-subtitle-1 font-weight-bold text-high-emphasis">
                {{ batchFiles.length > 0 ? `تم اختيار ${batchFiles.length} ملف (${totalBatchSizeFormatted})` : 'اسحب أوراق المظروف هنا أو اضغط للاختيار' }}
              </div>
              <div class="text-caption text-medium-emphasis mb-3">
                يدعم صور JPG / PNG، ملفات PDF متعددة الصفحات، أو أرشيف ZIP مباشرة من الماسح الضوئي
              </div>

              <div class="d-flex align-center justify-center flex-wrap gap-2">
                <custom-btn
                  type="imports"
                  :label="batchFiles.length > 0 ? 'إضافة ملفات أخرى' : 'استعراض واختيار الملفات'"
                  icon="mdi-folder-open-outline"
                  color="primary"
                  variant="outlined"
                  class="font-weight-bold"
                  :click="() => $refs.fileInput.click()"
                />
                <custom-btn
                  :color="hotFolderActive ? 'success' : 'secondary'"
                  :variant="hotFolderActive ? 'flat' : 'tonal'"
                  :label="hotFolderActive ? 'مجلد الماسح متصل' : 'ربط مجلد الماسح (Hot-Folder)'"
                  icon="mdi-folder-sync-outline"
                  class="font-weight-bold"
                  :click="toggleHotFolder"
                />
                <custom-btn
                  v-if="batchFiles.length > 0"
                  type="cancel_filter"
                  label="تفريغ القائمة"
                  icon="mdi-delete-outline"
                  color="error"
                  variant="tonal"
                  class="font-weight-bold"
                  :click="clearFiles"
                />
              </div>

              <!-- Preview of selected filenames (max 6 chips) -->
              <div v-if="batchFiles.length > 0" class="d-flex align-center justify-center flex-wrap gap-1 mt-4">
                <v-chip
                  v-for="(f, idx) in batchFiles.slice(0, 6)"
                  :key="idx"
                  size="x-small"
                  color="primary"
                  variant="tonal"
                  class="font-mono"
                >
                  {{ f.name }}
                </v-chip>
                <v-chip v-if="batchFiles.length > 6" size="x-small" color="secondary" variant="tonal">
                  +{{ batchFiles.length - 6 }} ملف آخر
                </v-chip>
              </div>
            </div>
          </div>

          <!-- Step 2: Live AI Processing (4-Stage Executive Pipeline) -->
          <div v-else class="omr-live-box pa-4 rounded-xl border" :class="{ 'is-partial': gradingFailed && processedSheetsCount > 0, 'is-total-fail': gradingFailed && processedSheetsCount === 0 }">
            <div class="d-flex align-start justify-space-between flex-nowrap gap-3 mb-3">
              <div class="d-flex align-center gap-3" style="min-width: 0;">
                <div class="omr-live-ring">
                  <v-icon v-if="gradingFailed && processedSheetsCount > 0" size="34" color="warning">mdi-alert-circle-outline</v-icon>
                  <v-icon v-else-if="gradingFailed" size="34" color="error">mdi-alert-octagon-outline</v-icon>
                  <template v-else>
                    <v-progress-circular indeterminate color="info" size="42" width="3.5" />
                    <v-icon size="18" color="info" class="omr-live-ring__icon">mdi-robot-outline</v-icon>
                  </template>
                </div>
                <div style="min-width: 0;">
                  <div class="d-flex align-center gap-2 flex-wrap">
                    <span class="text-subtitle-2 font-weight-bold" :class="gradingFailed ? (processedSheetsCount > 0 ? 'text-warning' : 'text-error') : 'text-high-emphasis'">{{ gradingStatus }}</span>
                    <span v-if="gradingFailed && processedSheetsCount > 0" class="text-caption text-warning font-weight-medium">(مكتمل جزئياً)</span>
                    <span v-else-if="gradingFailed" class="text-caption text-error font-weight-medium">(توقف بسبب خطأ)</span>
                    <span v-else class="text-caption text-info font-weight-medium d-inline-flex align-center gap-1"><span class="omr-live-dot"></span>يعمل الآن</span>
                  </div>
                  <div class="omr-meta-line d-flex align-center flex-wrap mt-1 text-caption text-medium-emphasis">
                    <span>المظروف: <bdi class="font-mono text-high-emphasis">{{ currentEnvelope.envelopeCode || 'مسح حر' }}</bdi></span>
                    <span class="omr-meta-sep">•</span>
                    <span>الأوراق: <bdi dir="ltr" class="font-mono" :class="processedSheetsCount > 0 ? 'text-success' : 'text-high-emphasis'">{{ processedSheetsCount }} / {{ totalSheetsCount }}</bdi></span>
                    <template v-if="liveThroughput > 0">
                      <span class="omr-meta-sep">•</span>
                      <span>السرعة: <bdi dir="ltr" class="font-mono text-info">{{ liveThroughput }}</bdi> ورقة/ث</span>
                    </template>
                    <span class="omr-meta-sep">•</span>
                    <span>المحرك: <bdi dir="ltr" class="font-mono text-high-emphasis">{{ lastAiRuntime ? `YOLO ${lastAiRuntime.yolo_device || '—'} · CNN ${lastAiRuntime.cnn_device || '—'}` : 'OpenCV · YOLO · CNN' }}</bdi></span>
                  </div>
                </div>
              </div>

              <div class="text-center flex-shrink-0 px-2">
                <div class="text-h5 font-weight-black font-mono leading-none" :class="gradingFailed ? (processedSheetsCount > 0 ? 'text-warning' : 'text-error') : 'text-info'">{{ gradingProgress }}%</div>
                <div class="text-caption text-medium-emphasis mt-1">{{ gradingFailed ? (processedSheetsCount > 0 ? 'انتهت مع ملاحظات' : 'توقف المعالجة') : 'التقدم الكلي' }}</div>
              </div>
            </div>

            <v-progress-linear
              :model-value="gradingProgress"
              :color="gradingFailed ? (processedSheetsCount > 0 ? 'warning' : 'error') : 'info'"
              bg-opacity="0.16"
              height="8"
              rounded="pill"
              :striped="!gradingFailed"
              class="mb-4"
            />

            <!-- 4-Stage Live Pipeline Checklist -->
            <div class="omr-pipeline-grid">
              <div
                v-for="(st, sIdx) in scanningPipelineSteps"
                :key="st.id || sIdx"
                class="omr-pipeline-item"
                :class="{
                  'is-failed': gradingFailed && failedStageIndex === sIdx,
                  'is-done': (!gradingFailed && currentProcessingStepIndex > sIdx) || (gradingFailed && failedStageIndex !== null && sIdx < failedStageIndex),
                  'is-active': !gradingFailed && currentProcessingStepIndex === sIdx && gradingProgress < 100,
                  'is-pending': (!gradingFailed && currentProcessingStepIndex < sIdx) || (gradingFailed && failedStageIndex !== null && sIdx > failedStageIndex)
                }"
              >
                <div class="omr-pipeline-item__icon">
                  <v-icon v-if="gradingFailed && failedStageIndex === sIdx" size="15" color="white">mdi-close</v-icon>
                  <v-icon v-else-if="(!gradingFailed && currentProcessingStepIndex > sIdx) || (gradingFailed && failedStageIndex !== null && sIdx < failedStageIndex)" size="15" color="white">mdi-check</v-icon>
                  <v-progress-circular
                    v-else-if="!gradingFailed && currentProcessingStepIndex === sIdx && gradingProgress < 100"
                    indeterminate
                    size="14"
                    width="2"
                    color="white"
                  />
                  <v-icon v-else size="15" color="grey-darken-1">{{ st.icon }}</v-icon>
                </div>
                <div class="omr-pipeline-item__body">
                  <div class="omr-pipeline-item__title">{{ st.label }}</div>
                  <div class="omr-pipeline-item__state">
                    <span v-if="gradingFailed && failedStageIndex === sIdx" class="text-error">فشل التنفيذ</span>
                    <span v-else-if="(!gradingFailed && currentProcessingStepIndex > sIdx) || (gradingFailed && failedStageIndex !== null && sIdx < failedStageIndex)" class="text-success">مكتمل</span>
                    <span v-else-if="!gradingFailed && currentProcessingStepIndex === sIdx && gradingProgress < 100" class="text-primary">جاري التنفيذ...</span>
                    <span v-else class="text-medium-emphasis">لم يكتمل</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div v-if="gradingError" class="omr-issue-card mt-3 rounded-xl border pa-3" :class="processedSheetsCount > 0 ? 'is-warning' : 'is-error'">
            <div class="d-flex align-center justify-space-between gap-2 mb-2">
              <div class="d-flex align-center gap-2 text-subtitle-2 font-weight-bold" :class="processedSheetsCount > 0 ? 'text-warning' : 'text-error'">
                <v-icon size="18">{{ processedSheetsCount > 0 ? 'mdi-file-alert-outline' : 'mdi-alert-circle-outline' }}</v-icon>
                <span>{{ gradingFailureDetails.length ? `الأوراق المرفوضة أو المتعثرة (${gradingFailureDetails.length})` : 'سبب التعثر' }}</span>
              </div>
              <v-btn icon="mdi-close" size="x-small" variant="text" @click="gradingError = null" />
            </div>
            <div v-if="gradingFailureDetails.length === 0" class="text-caption" style="line-height: 1.65;">{{ gradingError }}</div>
            <div v-else class="d-flex flex-column gap-2">
              <div v-for="(fd, fIdx) in gradingFailureDetails.slice(0, 6)" :key="fIdx" class="omr-issue-row rounded-lg pa-2">
                <div class="d-flex align-center flex-wrap gap-2 mb-1">
                  <v-chip size="x-small" color="error" variant="tonal" class="font-weight-medium">{{ formatFailureLabel(fd.error_code) }}</v-chip>
                  <bdi dir="ltr" class="text-caption font-mono font-weight-bold text-high-emphasis">{{ fd.filename || `page_${fd.source_page_number || fIdx + 1}` }}</bdi>
                </div>
                <div class="text-caption text-medium-emphasis" style="word-break: break-word; line-height: 1.55;">{{ fd.error_message }}</div>
              </div>
              <div v-if="gradingFailureDetails.length > 6" class="text-caption text-medium-emphasis">... و {{ gradingFailureDetails.length - 6 }} أخطاء أخرى</div>
            </div>
          </div>
        </div>

        <v-divider />

        <!-- Footer Actions -->
        <div class="pa-4 d-flex align-center justify-space-between bg-surface gap-2 flex-wrap">
          <div class="d-flex align-center gap-2">
            <custom-btn label="إغلاق" variant="outlined" color="secondary" :disabled="isGrading" :click="() => { gradingFailed = false; showUploadDialog = false }" />
            <v-btn v-if="gradingFailed && !isGrading" variant="tonal" color="secondary" rounded="lg" prepend-icon="mdi-upload" class="font-weight-bold" @click="() => { gradingFailed = false; gradingError = null; gradingFailureDetails = []; clearFiles() }">رفع دفعة جديدة</v-btn>
          </div>
          <div v-if="isGrading" class="d-flex align-center gap-2 px-4 py-2 rounded-lg" style="background: rgba(var(--v-theme-info), 0.1);">
            <v-progress-circular indeterminate size="16" width="2" color="info" />
            <span class="text-caption font-weight-bold text-info">جاري التصحيح بالذكاء الاصطناعي — يرجى الانتظار...</span>
          </div>
          <v-btn v-else-if="gradingFailed && processedSheetsCount > 0" color="info" variant="flat" rounded="lg" prepend-icon="mdi-table-eye" class="font-weight-bold px-5 omr-cta-btn" @click="() => { gradingFailed = false; activeConsoleTab = 'scanned'; showUploadDialog = false }">عرض النتائج في الجدول ({{ processedSheetsCount }})</v-btn>
          <v-btn v-else color="info" variant="flat" rounded="lg" prepend-icon="mdi-play-circle-outline" class="font-weight-bold px-6 omr-cta-btn" :disabled="batchFiles.length === 0 || !selectedExamId" @click="startBatchGrading">بدء المسح والتصحيح بالذكاء الاصطناعي</v-btn>
        </div>
      </v-card>
    </v-dialog>

    <!-- ── نافذة المراقبة الزمنية الحية والعتاد ونماذج الذكاء الاصطناعي ── -->
    <v-dialog v-model="showTelemetryDialog" max-width="1240" scrollable>
      <v-card rounded="xl" class="pa-3 pa-md-5">
        <div class="d-flex align-center justify-space-between pb-3 mb-3 border-b">
          <div class="d-flex align-center gap-2">
            <v-icon color="indigo" size="24">mdi-speedometer</v-icon>
            <span class="text-subtitle-1 font-weight-black">
              لوحة المراقبة الحية للأداء والعتاد ونماذج الذكاء الاصطناعي
            </span>
          </div>
          <custom-btn
            type="show"
            :isIcon="true"
            icon="mdi-close"
            variant="text"
            :click="() => { showTelemetryDialog = false }"
          />
        </div>
        <v-card-text class="pa-0">
          <OMRTelemetryMonitor v-if="showTelemetryDialog" />
        </v-card-text>
      </v-card>
    </v-dialog>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onUnmounted, reactive, getCurrentInstance } from 'vue'
import { useRoute } from 'vue-router'
import settings from '../../../settings'
import api from '@/services/omr/client.js'
import { submissionsAPI, gradebookAPI } from '@/services/omr/endpoints'
import { examsService } from '@/services/examsService'
import OMRTelemetryMonitor from './components/OMRTelemetryMonitor.vue'
import { SCAN_STATUS_LABELS, mapSubmissionToSheet, getEnvelopeCenterKey, buildEnvelopeCenterOptions, filterStudentsByCenter, filterStudentsByEnvelope, filterSubmissionsByCenterSeats, filterSubmissionsByEnvelope, mergeDisplaySheets, formatFailureLabel } from './utils/omrScanningHydration'

export default {
  name: 'OMRScanningView',
  components: {
    OMRTelemetryMonitor,
  },

  setup() {
    const route = useRoute()
    const instance = getCurrentInstance()
    const coreAlert = (type, payload = {}) => {
      try {
        const fn = instance?.appContext?.config?.globalProperties?.$alert
        if (typeof fn === 'function') {
          fn(type, payload)
        }
      } catch {
        // non-blocking
      }
    }
    const stationNumber = ref('04')
    const showTelemetryDialog = ref(false)
    const showUploadDialog = ref(false)

    // Real Exam Envelopes (PrintEnvelope linkage)
    const loadingEnvelopes = ref(false)
    const realEnvelopes = ref([])
    const selectedEnvelopeCenterId = ref('all')
    const selectedRealEnvelopeId = ref('__free__')
    const envelopeBarcodeSearch = ref('')
    const allExamRegisteredStudents = ref([])
    const envelopeCenterOptions = computed(() => buildEnvelopeCenterOptions(realEnvelopes.value))
    const filteredRealEnvelopes = computed(() => {
      if (!selectedEnvelopeCenterId.value || selectedEnvelopeCenterId.value === 'all') return realEnvelopes.value
      return realEnvelopes.value.filter((env) => getEnvelopeCenterKey(env) === String(selectedEnvelopeCenterId.value))
    })
    const selectedRealEnvelope = computed(() => {
      if (!selectedRealEnvelopeId.value || selectedRealEnvelopeId.value === '__free__') return null
      return realEnvelopes.value.find((e) => String(e.id) === String(selectedRealEnvelopeId.value)) || null
    })
    const realEnvelopeOptions = computed(() => [
      { value: '__free__', text: 'مسح حر (تلقائي من QR)' },
      ...filteredRealEnvelopes.value.map((env, idx) => ({
        value: env.id,
        text: `مظروف ${env.global_sequence || (idx + 1)} — ${env.examCenterName || env.exam_center_name || 'مركز'}${env.envelope_code ? ` [${env.envelope_code}]` : ''} (${env.students_count} طالب)`,
      })),
    ])

    const uploadModalStep = computed(() => {
      if (isGrading.value) return 2
      if (batchResult.value && !isGrading.value) return 3
      return 1
    })

    const openUploadModal = () => {
      gradingError.value = null
      showUploadDialog.value = true
    }

    // Exams
    const loadingExams = ref(false)
    const availableExams = ref([])
    const selectedExamId = ref(route.query.exam ? Number(route.query.exam) : null)

    // Standard Filter State (Matching system database) - Unified Tripartite Hierarchy
    const filterInstitutionType = ref('all')
    const institutionTypeOptions = [
      { text: 'الكل (مدارس وجامعات ومعاهد)', value: 'all' },
      { text: 'تعليم مدرسي', value: 'school' },
      { text: 'تعليم جامعي', value: 'university' },
      { text: 'معاهد وتدريب مهني', value: 'institute' },
    ]

    // School Filters
    const filterStage = ref(null)
    const filterClassTrack = ref(null)
    const filterSubject = ref(null)

    // University Filters
    const filterCollege = ref(null)
    const filterDepartment = ref(null)
    const filterSpecialization = ref(null)
    const filterSemesterSubject = ref(null)

    // Institute Filters
    const filterInstituteField = ref(null)
    const filterInstituteEducationSystem = ref(null)
    const filterInstituteSpecialization = ref(null)
    const filterInstituteSubject = ref(null)

    // Geographic & Institutional
    const filterGovernorate = ref(null)
    const filterDirectorate = ref(null)
    const filterOrganization = ref(null)

    // Cascade Param Helpers
    const subjectFilterParam = computed(() => {
      if (filterClassTrack.value) return { class_track: filterClassTrack.value }
      if (filterStage.value) return { stage: filterStage.value }
      return null
    })

    const instituteSpecParam = computed(() => {
      const p = {}
      if (filterInstituteField.value) p.field = filterInstituteField.value
      if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
      return Object.keys(p).length > 0 ? p : undefined
    })

    const isSchoolFilter = computed(() => {
      return !filterInstitutionType.value || filterInstitutionType.value === 'all' || filterInstitutionType.value === 'school'
    })

    const isOrgDisabled = computed(() => {
      if (isSchoolFilter.value) {
        return !filterGovernorate.value || !filterDirectorate.value
      }
      return !filterGovernorate.value
    })

    const orgPlaceholder = computed(() => {
      const typeLabel = filterInstitutionType.value === 'university'
        ? 'الكلية / الجامعة'
        : (filterInstitutionType.value === 'institute' ? 'المعهد / المركز' : 'المدرسة')
      if (isSchoolFilter.value) {
        if (!filterGovernorate.value) return 'اختر المحافظة أولاً...'
        if (!filterDirectorate.value) return 'اختر المديرية أولاً...'
        return `${typeLabel} (التابعة للمديرية)`
      }
      if (!filterGovernorate.value) return 'اختر المحافظة أولاً...'
      return `${typeLabel} (التابعة للمحافظة)`
    })

    const orgFieldLabel = computed(() => {
      if (filterInstitutionType.value === 'university') return 'الجامعة / الكلية'
      if (filterInstitutionType.value === 'institute') return 'المعهد / المركز التدريبي'
      return 'المدرسة / المركز الامتحاني'
    })

    const onInstitutionTypeChange = () => {
      filterStage.value = null
      filterClassTrack.value = null
      filterSubject.value = null
      filterCollege.value = null
      filterDepartment.value = null
      filterSpecialization.value = null
      filterSemesterSubject.value = null
      filterInstituteField.value = null
      filterInstituteEducationSystem.value = null
      filterInstituteSpecialization.value = null
      filterInstituteSubject.value = null
      filterGovernorate.value = null
      filterDirectorate.value = null
      filterOrganization.value = null
      selectedExamId.value = null
      generateEnvelopeBarcode()
    }

    const resetAllFilters = () => {
      filterInstitutionType.value = 'all'
      filterGovernorate.value = null
      filterDirectorate.value = null
      filterOrganization.value = null
      filterStage.value = null
      filterClassTrack.value = null
      filterSubject.value = null
      filterCollege.value = null
      filterDepartment.value = null
      filterSpecialization.value = null
      filterSemesterSubject.value = null
      filterInstituteField.value = null
      filterInstituteEducationSystem.value = null
      filterInstituteSpecialization.value = null
      filterInstituteSubject.value = null
      selectedExamId.value = null
      batchFiles.value = []
      batchResult.value = null
      gradingError.value = null
      isCommitted.value = false
      currentEnvelope.expectedCount = 0
      currentEnvelope.absentCount = 0
      currentEnvelope.envelopeCode = ''
      registeredStudents.value = []
      activeConsoleTab.value = 'roster'
    }

    const onStageChange = () => {
      filterClassTrack.value = null
      filterSubject.value = null
      selectedExamId.value = null
    }

    const onClassTrackChange = () => {
      filterSubject.value = null
      selectedExamId.value = null
    }

    const onSubjectChange = () => {
      selectedExamId.value = null
    }

    const onCollegeChange = () => {
      filterDepartment.value = null
      filterSpecialization.value = null
      filterSemesterSubject.value = null
      selectedExamId.value = null
    }

    const onDepartmentChange = () => {
      filterSpecialization.value = null
      filterSemesterSubject.value = null
      selectedExamId.value = null
    }

    const onSpecializationChange = () => {
      filterSemesterSubject.value = null
      selectedExamId.value = null
    }

    const onInstituteFieldChange = () => {
      filterInstituteEducationSystem.value = null
      filterInstituteSpecialization.value = null
      filterInstituteSubject.value = null
      selectedExamId.value = null
    }

    const onInstituteEducationSystemChange = () => {
      filterInstituteSpecialization.value = null
      filterInstituteSubject.value = null
      selectedExamId.value = null
    }

    const onInstituteSpecializationChange = () => {
      filterInstituteSubject.value = null
      selectedExamId.value = null
    }

    // Real Registered Students Manifest from Database
    const registeredStudents = ref([])
    const examDetails = ref(null)

    // Dynamic Filter Parameters for Cascading
    const orgParam = computed(() => {
      const p = {}
      if (filterInstitutionType.value && filterInstitutionType.value !== 'all') {
        p.institution_type = filterInstitutionType.value
      } else {
        p.institution_type = 'school'
      }
      if (filterGovernorate.value) p.governorate = filterGovernorate.value
      if (isSchoolFilter.value && filterDirectorate.value) p.directorate = filterDirectorate.value
      return Object.keys(p).length > 0 ? p : undefined
    })

    const examFilterParam = computed(() => {
      const p = { is_approved: true }
      if (filterInstitutionType.value && filterInstitutionType.value !== 'all') {
        p.institution_type = filterInstitutionType.value
      }
      if (filterInstitutionType.value === 'school') {
        if (filterStage.value) p.stage = filterStage.value
        if (filterClassTrack.value) p.class_track = filterClassTrack.value
        if (filterSubject.value) p.subject = filterSubject.value
      } else if (filterInstitutionType.value === 'university') {
        if (filterCollege.value) p.college = filterCollege.value
        if (filterDepartment.value) p.department = filterDepartment.value
        if (filterSpecialization.value) p.specialization = filterSpecialization.value
        if (filterSemesterSubject.value) p.semester_subject = filterSemesterSubject.value
      } else if (filterInstitutionType.value === 'institute') {
        if (filterInstituteField.value) p.field = filterInstituteField.value
        if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
        if (filterInstituteSpecialization.value) p.specialization = filterInstituteSpecialization.value
        if (filterInstituteSubject.value) p.subject = filterInstituteSubject.value
      } else {
        if (filterSubject.value) p.subject = filterSubject.value
      }
      if (filterOrganization.value) p.organization = filterOrganization.value
      return Object.keys(p).length > 0 ? p : undefined
    })

    // Current Envelope State
    const currentEnvelope = reactive({
      governorate: '',
      directorate: '',
      examCenter: '',
      hallNumber: 'قاعة 01',
      envelopeCode: '',
      expectedCount: 0, // Loaded directly from real student registrations
      absentCount: 0, // Real absent count
    })

    // Batch Files & Scanning
    const batchFiles = ref([])
    const isDragging = ref(false)
    const isGrading = ref(false)
    const gradingProgress = ref(0)
    const gradingStatus = ref('')
    const batchResult = ref(null)
    const gradingError = ref(null)
    const gradingFailed = ref(false)
    const failedStageIndex = ref(null)
    const gradingFailureDetails = ref([])
    const lastAiRuntime = ref(null)
    const isCommitted = ref(false)

    const scanningPipelineSteps = [
      { id: 'prep', label: 'تغذية وسحب الأوراق', icon: 'mdi-tray-arrow-down' },
      { id: 'align', label: 'محاذاة الزوايا والباركود', icon: 'mdi-crop-free' },
      { id: 'ai', label: 'الذكاء الاصطناعي OMR', icon: 'mdi-brain' },
      { id: 'audit', label: 'المطابقة وحفظ النتائج', icon: 'mdi-shield-check-outline' },
    ]

    const currentProcessingStepIndex = ref(0)
    const serverDoneSheets = ref(0)
    const serverTotalSheets = ref(0)
    const liveThroughput = ref(0)

    const totalSheetsCount = computed(() => {
      return serverTotalSheets.value > 0 ? serverTotalSheets.value : (batchFiles.value.length || 0)
    })

    const processedSheetsCount = computed(() => {
      return serverDoneSheets.value
    })

    // Hot-Folder
    const hotFolderActive = ref(false)
    let hotFolderHandle = null
    let hotFolderInterval = null
    const seenHotFolderFiles = new Set()

    // Preview Dialog
    const previewDialog = ref(false)
    const activePreviewSheet = ref(null)
    const previewMode = ref('questions')

    const previewQuestionsHeaders = ref([
      { title: 'رقم السؤال', key: 'question_number', sortable: true, width: '100px', align: 'center' },
      { title: 'الإجابة النموذجية', key: 'correct_choice', sortable: true, width: '140px', align: 'center' },
      { title: 'تظليل الطالب المكتشف', key: 'marked_choice', sortable: true, width: '160px', align: 'center' },
      { title: 'حالة الدائرة', key: 'bubble_status', sortable: true, width: '130px', align: 'center' },
      { title: 'النتيجة', key: 'status', sortable: true, width: '120px', align: 'center' },
      { title: 'الدرجة', key: 'score', sortable: true, width: '100px', align: 'center' },
    ])

    const previewQuestionsPage = ref(1)
    const previewQuestionsPageSize = ref(10)
    const previewQuestionsTableItems = ref({
      results: [],
      count: 0,
      pagination: {
        count: 0,
        total: 0,
        num_pages: 1,
        current_page: 1,
        page_size: 10,
      },
    })

    const previewCounts = computed(() => {
      const qs = activePreviewSheet.value?.questions || activePreviewSheet.value?.omr_result || []
      let correct = 0
      let wrong = 0
      let crossed = 0
      let halfFilled = 0
      let multiple = 0
      let empty = 0
      qs.forEach((q) => {
        const allMarked = Array.isArray(q.all_marked_choices) ? q.all_marked_choices : []
        const aiRes = q.ai_results && typeof q.ai_results === 'object' ? q.ai_results : {}
        const aiStates = Object.values(aiRes).map((v) => String(v || '').toLowerCase())
        const bState = String(q.bubble_state || '').toLowerCase()
        const marked = q.final_marked_choice || q.marked_choice || q.marked
        const isMarked = Boolean(marked && marked !== 'لم يُجب (فارغ)' && marked !== 'فارغ')
        const hasCrossed = bState === 'crossed' || (aiStates.includes('crossed') && !aiStates.includes('filled'))
        const hasHalf = bState === 'half_filled' || (aiStates.includes('half_filled') && !aiStates.includes('filled'))
        const isMultiple = bState === 'multiple' || allMarked.length > 1 || (bState === 'ambiguous' && !isMarked)

        if (!isMarked && hasCrossed && !aiStates.includes('filled')) {
          crossed++
        } else if (!isMarked && hasHalf && !aiStates.includes('filled')) {
          halfFilled++
        } else if (!isMarked && (isMultiple || q.needs_review)) {
          multiple++
        } else if (!isMarked) {
          empty++
        } else {
          const correctChoice = q.correct_choice || '—'
          const isCorr = q.is_correct ?? (correctChoice !== '—' && String(marked).trim().toUpperCase() === String(correctChoice).trim().toUpperCase())
          if (isCorr) correct++
          else wrong++
        }
      })
      return { total: qs.length, correct, wrong, crossed, halfFilled, multiple, empty }
    })

    const getPreviewQuestionsData = async (params = {}) => {
      const p = params?.params || params || {}
      const page = Number(p.page) || previewQuestionsPage.value || 1
      const pageSize = Number(p.page_size || p.perPage) || previewQuestionsPageSize.value || 10
      previewQuestionsPage.value = page
      previewQuestionsPageSize.value = pageSize

      const rawQuestions = activePreviewSheet.value?.questions || activePreviewSheet.value?.omr_result || []
      const all = rawQuestions.map((q, idx) => {
        const qNum = q.question_number || q.question_id || q.q || (idx + 1)
        const allMarked = Array.isArray(q.all_marked_choices) ? q.all_marked_choices : []
        const aiRes = q.ai_results && typeof q.ai_results === 'object' ? q.ai_results : {}
        const bState = String(q.bubble_state || '').toLowerCase()
        const finalMarked = q.final_marked_choice || q.marked_choice || q.marked || null
        const isMarked = Boolean(finalMarked && finalMarked !== 'لم يُجب (فارغ)' && finalMarked !== 'فارغ')

        const crossedChoices = Object.entries(aiRes).filter(([, st]) => st === 'crossed').map(([k]) => k)
        const halfChoices = Object.entries(aiRes).filter(([, st]) => st === 'half_filled').map(([k]) => k)
        const filledChoices = Object.entries(aiRes).filter(([, st]) => st === 'filled').map(([k]) => k)

        const isCrossed = !isMarked && (bState === 'crossed' || (crossedChoices.length > 0 && filledChoices.length === 0))
        const isHalfFilled = !isMarked && !isCrossed && (bState === 'half_filled' || (halfChoices.length > 0 && filledChoices.length === 0))
        const isMultiple = !isMarked && !isCrossed && !isHalfFilled && (bState === 'multiple' || filledChoices.length > 1 || allMarked.length > 1)
        const isAmbiguous = !isMarked && !isCrossed && !isHalfFilled && !isMultiple && (bState === 'ambiguous' || Boolean(q.needs_review))

        let correct = q.correct_choice || q.expected_choice || q.expected || '—'
        const choicesArr = Array.isArray(q.choices) ? q.choices : []
        if (correct === 'A' && choicesArr.includes('صح')) correct = 'صح'
        else if (correct === 'B' && choicesArr.includes('خطأ')) correct = 'خطأ'
        else if (choicesArr.includes('1') && ['A', 'B', 'C', 'D', 'E'].includes(String(correct).toUpperCase())) {
          const letterMap = { A: '1', B: '2', C: '3', D: '4', E: '5' }
          correct = letterMap[String(correct).toUpperCase()] || correct
        }
        const isCorrect = q.is_correct ?? (isMarked && correct !== '—' && String(finalMarked).trim().toUpperCase() === String(correct).trim().toUpperCase())
        const score = q.score_awarded ?? q.marks_awarded ?? (isCorrect ? (q.assigned_weight || q.max_mark || 1) : 0)

        const evalStatus = String(q.evaluation_status || '')
        const isPolicyIntervention = Boolean(
          evalStatus && !['CORRECT', 'WRONG', 'BLANK'].includes(evalStatus)
        )
        const policyNote = isPolicyIntervention ? (q.evaluation_explanation || '') : ''

        // Human-readable Arabic summary of every detected choice & state
        const detailParts = []
        if (isMarked) {
          detailParts.push(String(finalMarked))
          if (evalStatus.startsWith('DOMINANT_FILL_')) {
            const others = allMarked.filter((c) => String(c) !== String(finalMarked))
            if (others.length) detailParts.push(`${others.join('، ')} (أخف/نصفي)`)
          }
        } else {
          if (filledChoices.length) detailParts.push(`${filledChoices.join('، ')} (مظللة)`)
          if (halfChoices.length) detailParts.push(`${halfChoices.join('، ')} (نصف مظللة)`)
          if (crossedChoices.length) detailParts.push(`${crossedChoices.join('، ')} (مشطوب)`)
        }
        const detectedChoicesLabel = detailParts.length
          ? detailParts.join(' + ')
          : (allMarked.length ? allMarked.join(' ، ') : 'فارغ')

        let bubbleStatusLabel = 'دائرة فارغة'
        if (isCrossed) bubbleStatusLabel = 'مشطوب / علامة غير معتمدة'
        else if (isHalfFilled) bubbleStatusLabel = 'نصف مظللة / جزئي'
        else if (isMultiple) bubbleStatusLabel = 'تظليل مزدوج'
        else if (isAmbiguous) bubbleStatusLabel = 'تعارض / يحتاج تدقيق'
        else if (isMarked) bubbleStatusLabel = 'مظللة'

        return {
          ...q,
          question_number: qNum,
          marked_choice: finalMarked,
          all_marked_label: allMarked.length > 0 ? allMarked.join(' ، ') : 'مزدوج',
          detected_choices_label: detectedChoicesLabel,
          bubble_status_label: bubbleStatusLabel,
          is_crossed: isCrossed,
          is_half_filled: isHalfFilled,
          is_multiple: isMultiple,
          is_ambiguous: isAmbiguous,
          correct_choice: correct,
          is_marked: isMarked,
          is_correct: isCorrect,
          evaluation_status: evalStatus,
          policy_note: policyNote,
          score: score,
        }
      })

      const total = all.length
      const numPages = Math.ceil(total / pageSize) || 1
      const validPage = Math.min(Math.max(1, page), numPages)
      const start = (validPage - 1) * pageSize

      previewQuestionsTableItems.value = {
        results: all.slice(start, start + pageSize),
        count: total,
        pagination: {
          count: total,
          total: total,
          num_pages: numPages,
          current_page: validPage,
          page_size: pageSize,
        },
      }
      return previewQuestionsTableItems.value
    }

    watch(previewMode, (mode) => {
      if (mode === 'questions') {
        getPreviewQuestionsData({ page: previewQuestionsPage.value, page_size: previewQuestionsPageSize.value })
      }
    })

    const resolveImageUrl = (path) => {
      if (!path) return ''
      if (typeof path !== 'string') return ''
      if (path.startsWith('data:') || path.startsWith('blob:')) {
        return path
      }
      let finalUrl = path
      if (path.startsWith('http://') || path.startsWith('https://')) {
        try {
          const u = new URL(path)
          finalUrl = `${u.pathname}${u.search || ''}`
        } catch (e) {
          console.warn('Invalid image URL passed to resolveImageUrl:', e)
        }
      }
      if (finalUrl.startsWith('/api/')) {
        const token = localStorage.getItem('token') || sessionStorage.getItem('token') || localStorage.getItem('access_token')
        if (token && !finalUrl.includes('token=')) {
          const sep = finalUrl.includes('?') ? '&' : '?'
          return `${finalUrl}${sep}token=${encodeURIComponent(token)}`
        }
        return finalUrl
      }
      if (!finalUrl.startsWith('/media/')) {
        if (finalUrl.startsWith('media/')) {
          finalUrl = `/${finalUrl}`
        } else {
          finalUrl = finalUrl.startsWith('/') ? `/media${finalUrl}` : `/media/${finalUrl}`
        }
      }

      const token = localStorage.getItem('token') || sessionStorage.getItem('token') || localStorage.getItem('access_token')
      if (token && finalUrl.startsWith('/media/')) {
        const sep = finalUrl.includes('?') ? '&' : '?'
        return `${finalUrl}${sep}token=${encodeURIComponent(token)}`
      }
      return finalUrl
    }

    // Expected Present Sheets (Real count)
    const expectedPresentSheets = computed(() => {
      const exp = Number(currentEnvelope.expectedCount) || 0
      const abs = Number(currentEnvelope.absentCount) || 0
      return Math.max(0, exp - abs)
    })

    const generateEnvelopeBarcode = () => {
      const exCode = examDetails.value?.exam?.uniqueCode || (selectedExamId.value ? `EXAM${String(selectedExamId.value).padStart(3, '0')}` : '001')
      const hNum = currentEnvelope.hallNumber ? String(currentEnvelope.hallNumber).replace(/\D/g, '') || '01' : '01'
      currentEnvelope.envelopeCode = `ENV-${exCode}-H${hNum}`
      isCommitted.value = false
    }

    const onGovernorateChange = (val) => {
      filterGovernorate.value = val
      filterDirectorate.value = null
      filterOrganization.value = null
      currentEnvelope.governorate = val ? String(val) : ''
      generateEnvelopeBarcode()
    }

    const onDirectorateChange = (val) => {
      filterDirectorate.value = val
      filterOrganization.value = null
      currentEnvelope.directorate = val ? String(val) : ''
      generateEnvelopeBarcode()
    }

    const onOrganizationChange = (val) => {
      filterOrganization.value = val
      currentEnvelope.examCenter = val ? String(val) : ''
      generateEnvelopeBarcode()
    }

    // Persisted DB submissions merged with live batch results
    const savedSubmissions = ref([])
    const fetchSavedSubmissions = async () => {
      if (!selectedExamId.value) { savedSubmissions.value = []; return }
      try {
        const resp = await submissionsAPI.list({ exam: selectedExamId.value, page_size: 500 })
        const rows = resp.data?.results || (Array.isArray(resp.data) ? resp.data : [])
        savedSubmissions.value = rows.map(mapSubmissionToSheet)
      } catch (err) {
        console.warn('Failed to load saved submissions:', err)
        savedSubmissions.value = []
      }
    }
    const scopedSavedSubmissions = computed(() => {
      if (selectedRealEnvelope.value) return filterSubmissionsByEnvelope(savedSubmissions.value, selectedRealEnvelope.value, registeredStudents.value)
      if (selectedEnvelopeCenterId.value && selectedEnvelopeCenterId.value !== 'all') {
        return filterSubmissionsByCenterSeats(savedSubmissions.value, registeredStudents.value)
      }
      return savedSubmissions.value
    })
    const displaySheets = computed(() => mergeDisplaySheets(batchResult.value?.sheets, scopedSavedSubmissions.value))
    const actualScannedCount = computed(() => displaySheets.value.length)
    const reconciliationCalculated = computed(() => actualScannedCount.value > 0)
    const discrepancyAmount = computed(() => (Number(currentEnvelope.expectedCount) || 0) - (actualScannedCount.value + (Number(currentEnvelope.absentCount) || 0)))
    const reconciliationStatus = computed(() => !reconciliationCalculated.value ? 'IDLE' : (discrepancyAmount.value === 0 ? 'BALANCED' : (discrepancyAmount.value > 0 ? 'DEFICIT' : 'SURPLUS')))

    const isNeedsReview = (s) => {
      const st = String(s?.status || '').toLowerCase()
      return st === 'needs_review' || Boolean(s?.needs_review) || Boolean(s?.error_message)
    }

    const successfulSheets = computed(() => {
      return displaySheets.value.filter((s) => !isNeedsReview(s))
    })

    const needsReviewSheets = computed(() => {
      return displaySheets.value.filter((s) => isNeedsReview(s))
    })

    const currentEnvelopeAvgScore = computed(() => {
      if (!displaySheets.value.length) return 0
      const total = displaySheets.value.reduce((acc, s) => acc + (s.percentage || 0), 0)
      return Math.round(total / displaySheets.value.length)
    })

    // ── Unified Envelope Console: Tab Navigation ──
    const activeConsoleTab = ref('roster')

    const isSheetInRoster = (sheet) => {
      if (!sheet || !sheet.seat_number) return false
      const sStr = String(sheet.seat_number).trim()
      return (registeredStudents.value || []).some(
        (r) => String(r.seat_number || '').trim() === sStr
      )
    }

    const rosterMatchedCount = computed(() => {
      if (!registeredStudents.value.length || !displaySheets.value.length) return 0
      const scannedSeats = new Set(displaySheets.value.map((s) => String(s.seat_number || '').trim()))
      return registeredStudents.value.filter((r) => scannedSeats.has(String(r.seat_number || '').trim())).length
    })

    const intruderSheets = computed(() => {
      if (!displaySheets.value.length) return []
      const regSeats = new Set((registeredStudents.value || []).map((s) => String(s.seat_number || '').trim()))
      return displaySheets.value.filter((s) => s.seat_number && !regSeats.has(String(s.seat_number).trim()))
    })

    // Selection arrays for CustomDataTable (matching review-queue)
    const selectedScannedSheets = ref([])
    const selectedRegisteredStudents = ref([])
    const selectedNeedsReviewSheets = ref([])

    // ── Table 1: Registered Students Manifest (الحافظة الرسمية) ──
    const regStudentsHeaders = ref([
      { title: 'رقم الجلوس', key: 'seat_number', sortable: true, width: '130px' },
      { title: 'اسم الطالب المقيد بالحافظة', key: 'student_name', sortable: true },
      { title: 'النموذج المخصص', key: 'model_code', sortable: false, width: '120px', align: 'center' },
      { title: 'المركز الامتحاني', key: 'center_name', sortable: true },
      { title: 'المدرسة', key: 'school_name', sortable: true },
      { title: 'حالة سحب الورقة بالماسح', key: 'scan_status', sortable: false, width: '200px', align: 'center' },
      { title: 'النتيجة', key: 'student_score', sortable: false, width: '110px', align: 'center' },
    ])

    const regStudentsPage = ref(1)
    const regStudentsPageSize = ref(10)
    const regStudentsTableItems = ref({
      results: [],
      count: 0,
      pagination: {
        count: 0,
        total: 0,
        num_pages: 1,
        current_page: 1,
        page_size: 10,
      },
    })

    const getRegStudentsData = async (params = {}) => {
      const p = params?.params || params || {}
      const page = Number(p.page) || regStudentsPage.value || 1
      const pageSize = Number(p.page_size || p.perPage) || regStudentsPageSize.value || 10
      regStudentsPage.value = page
      regStudentsPageSize.value = pageSize

      const raw = registeredStudents.value || []
      const sheets = displaySheets.value || []

      const isMismatched = (s) => String(s?.error_message || '').includes('MISMATCHED_EXAM') || String(s?.student_name || '').includes('ورقة تابعة لاختبار آخر')
      const all = raw.map((student, idx) => {
        const sSeat = String(student.seat_number || '').trim()
        const matched = sheets.find((s) => !isMismatched(s) && String(s.seat_number || '').trim() === sSeat)
        let status = 'waiting'
        if (matched) {
          if (String(matched.status || '').toLowerCase() === 'needs_review' || matched.needs_review || matched.error_message) {
            status = 'needs_review'
          } else {
            status = 'scanned'
          }
        } else if (sheets.length > 0) {
          status = 'missing'
        }
        return {
          id: student.id || student.seat_number || `reg_${idx}`,
          ...student,
          matchedSheet: matched || null,
          scan_status: status,
          scan_status_label: SCAN_STATUS_LABELS[status] || status,
          student_score: matched ? `${matched.score != null ? matched.score : 0} / ${matched.max_score || 40}` : '—',
        }
      })

      const total = all.length
      const numPages = Math.ceil(total / pageSize) || 1
      const validPage = Math.min(Math.max(1, page), numPages)
      const start = (validPage - 1) * pageSize

      regStudentsTableItems.value = {
        results: all.slice(start, start + pageSize),
        count: total,
        pagination: {
          count: total,
          total: total,
          num_pages: numPages,
          current_page: validPage,
          page_size: pageSize,
        },
      }
      return regStudentsTableItems.value
    }

    // ── Table 2: Scanned Sheets (الأوراق الممسوحة بالمظروف) ──
    const scannedSheetsHeaders = ref([
      { title: 'رقم الجلوس', key: 'seat_number', sortable: true, width: '120px' },
      { title: 'اسم الطالب', key: 'student_name', sortable: true },
      { title: 'نموذج الأسئلة', key: 'model_code', sortable: false, width: '110px', align: 'center' },
      { title: 'المطابقة مع الحافظة', key: 'roster_match', sortable: false, width: '150px', align: 'center' },
      { title: 'الدرجة المحسوبة', key: 'score', sortable: true, width: '120px', align: 'center' },
      { title: 'النسبة المئوية', key: 'percentage', sortable: true, width: '110px', align: 'center' },
      { title: 'حالة التصحيح', key: 'status', sortable: true, width: '130px', align: 'center' },
    ])

    const scannedSheetsPage = ref(1)
    const scannedSheetsPageSize = ref(10)
    const scannedSheetsTableItems = ref({
      results: [],
      count: 0,
      pagination: {
        count: 0,
        total: 0,
        num_pages: 1,
        current_page: 1,
        page_size: 10,
      },
    })

    const getScannedSheetsData = async (params = {}) => {
      const p = params?.params || params || {}
      const page = Number(p.page) || scannedSheetsPage.value || 1
      const pageSize = Number(p.page_size || p.perPage) || scannedSheetsPageSize.value || 10
      scannedSheetsPage.value = page
      scannedSheetsPageSize.value = pageSize

      const q = String(p.search || '').trim().toLowerCase()
      const regSeats = new Set((registeredStudents.value || []).map((s) => String(s.seat_number || '').trim()))
      let all = (displaySheets.value || []).map((s, idx) => ({
        id: s.id || s.seat_number || s.filename || `scan_${idx}`,
        ...s,
        roster_match: !String(s.error_message || '').includes('MISMATCHED_EXAM') && !String(s.student_name || '').includes('ورقة تابعة لاختبار آخر') && Boolean(s.seat_number && regSeats.has(String(s.seat_number).trim())),
      }))
      if (q) {
        all = all.filter((s) =>
          String(s.seat_number || '').toLowerCase().includes(q)
          || String(s.student_name || '').toLowerCase().includes(q)
          || String(s.model_code || '').toLowerCase().includes(q)
          || String(s.error_message || '').toLowerCase().includes(q)
        )
      }

      const total = all.length
      const numPages = Math.ceil(total / pageSize) || 1
      const validPage = Math.min(Math.max(1, page), numPages)
      const start = (validPage - 1) * pageSize

      scannedSheetsTableItems.value = {
        results: all.slice(start, start + pageSize),
        count: total,
        pagination: {
          count: total,
          total: total,
          num_pages: numPages,
          current_page: validPage,
          page_size: pageSize,
        },
      }
      return scannedSheetsTableItems.value
    }

    // ── Table 3: Needs Review Sheets (الأوراق المعزولة للتدقيق البشري) ──
    const needsReviewHeaders = ref([
      { title: 'رقم الجلوس', key: 'seat_number', sortable: true, width: '130px' },
      { title: 'اسم الطالب', key: 'student_name', sortable: true },
      { title: 'النموذج', key: 'model_code', sortable: false, width: '100px', align: 'center' },
      { title: 'سبب العزل والتدقيق', key: 'error_message', sortable: false },
    ])

    const needsReviewPage = ref(1)
    const needsReviewPageSize = ref(10)
    const needsReviewTableItems = ref({
      results: [],
      count: 0,
      pagination: {
        count: 0,
        total: 0,
        num_pages: 1,
        current_page: 1,
        page_size: 10,
      },
    })

    const getNeedsReviewData = async (params = {}) => {
      const p = params?.params || params || {}
      const page = Number(p.page) || needsReviewPage.value || 1
      const pageSize = Number(p.page_size || p.perPage) || needsReviewPageSize.value || 10
      needsReviewPage.value = page
      needsReviewPageSize.value = pageSize

      const all = (needsReviewSheets.value || []).map((s, idx) => ({
        id: s.id || s.seat_number || s.filename || `rev_${idx}`,
        ...s,
      }))
      const total = all.length
      const numPages = Math.ceil(total / pageSize) || 1
      const validPage = Math.min(Math.max(1, page), numPages)
      const start = (validPage - 1) * pageSize

      needsReviewTableItems.value = {
        results: all.slice(start, start + pageSize),
        count: total,
        pagination: {
          count: total,
          total: total,
          num_pages: numPages,
          current_page: validPage,
          page_size: pageSize,
        },
      }
      return needsReviewTableItems.value
    }

    watch([displaySheets, registeredStudents], () => {
      scannedSheetsPage.value = 1
      regStudentsPage.value = 1
      needsReviewPage.value = 1
      getScannedSheetsData({ page: 1, page_size: scannedSheetsPageSize.value })
      getRegStudentsData({ page: 1, page_size: regStudentsPageSize.value })
      getNeedsReviewData({ page: 1, page_size: needsReviewPageSize.value })
    }, { immediate: true })

    const applySelectedRealEnvelope = () => {
      const env = selectedRealEnvelope.value
      if (env) {
        currentEnvelope.envelopeCode = env.envelope_code || `ENV-${selectedExamId.value}-${env.envelope_number}`
        currentEnvelope.examCenter = env.examCenterName || env.exam_center_name || ''
        currentEnvelope.governorate = env.governorateName || env.governorate_name || ''
        currentEnvelope.directorate = env.directorateName || env.directorate_name || ''
        currentEnvelope.hallNumber = `مظروف ${env.envelope_number}`
        currentEnvelope.expectedCount = Number(env.students_count || 0)
        currentEnvelope.absentCount = 0

        // Filter registered students strictly by real envelope membership (FK), not overlapping seat range
        registeredStudents.value = filterStudentsByEnvelope(allExamRegisteredStudents.value, env)
      } else if (selectedEnvelopeCenterId.value && selectedEnvelopeCenterId.value !== 'all') {
        const envs = filteredRealEnvelopes.value
        registeredStudents.value = filterStudentsByCenter(allExamRegisteredStudents.value, selectedEnvelopeCenterId.value, envs)
        const e0 = envs[0] || {}
        Object.assign(currentEnvelope, { examCenter: e0.examCenterName || e0.exam_center_name || '', governorate: e0.governorateName || e0.governorate_name || currentEnvelope.governorate, directorate: e0.directorateName || e0.directorate_name || currentEnvelope.directorate, expectedCount: registeredStudents.value.length, absentCount: 0, hallNumber: `جميع مظاريف المركز (${envs.length})` })
        generateEnvelopeBarcode()
      } else {
        registeredStudents.value = [...allExamRegisteredStudents.value]
        Object.assign(currentEnvelope, { expectedCount: registeredStudents.value.length, absentCount: 0, hallNumber: 'مسح حر' })
        generateEnvelopeBarcode()
      }
    }

    const onEnvelopeCenterChange = (val) => {
      selectedEnvelopeCenterId.value = val || 'all'
      batchResult.value = null
      if (selectedRealEnvelopeId.value !== '__free__' && !filteredRealEnvelopes.value.some((e) => String(e.id) === String(selectedRealEnvelopeId.value))) {
        selectedRealEnvelopeId.value = '__free__'
      }
      applySelectedRealEnvelope()
    }

    const onRealEnvelopeSelect = (val) => {
      selectedRealEnvelopeId.value = val || '__free__'
      batchResult.value = null
      batchFiles.value = []
      gradingError.value = null
      isCommitted.value = false
      applySelectedRealEnvelope()
    }

    const matchEnvelopeByBarcode = () => {
      const q = String(envelopeBarcodeSearch.value || '').trim().toLowerCase()
      if (!q || realEnvelopes.value.length === 0) return
      const found = realEnvelopes.value.find(
        (e) =>
          String(e.envelope_code || '').toLowerCase() === q ||
          String(e.envelope_code || '').toLowerCase().includes(q) ||
          String(e.examCenterCode || '').toLowerCase() === q
      )
      if (found) {
        const cKey = getEnvelopeCenterKey(found)
        if (selectedEnvelopeCenterId.value !== 'all' && cKey && cKey !== String(selectedEnvelopeCenterId.value)) selectedEnvelopeCenterId.value = cKey
        if (String(selectedRealEnvelopeId.value) !== String(found.id)) onRealEnvelopeSelect(found.id)
      }
    }

    // Fetch Real Exam Details, Real Print Envelopes, and Real Registered Students from Database
    const fetchExamDetails = async () => {
      if (!selectedExamId.value) {
        examDetails.value = null
        allExamRegisteredStudents.value = []
        registeredStudents.value = []
        realEnvelopes.value = []
        selectedEnvelopeCenterId.value = 'all'
        selectedRealEnvelopeId.value = '__free__'
        currentEnvelope.expectedCount = 0
        currentEnvelope.absentCount = 0
        currentEnvelope.envelopeCode = ''
        return
      }
      loadingEnvelopes.value = true
      try {
        let linkingErrMsg = ''
        const [resp, envRes] = await Promise.all([
          api.get(`/api/omr/exam-linking/${selectedExamId.value}/`).catch((err) => {
            linkingErrMsg = err?.response?.data?.message || err?.response?.data?.detail || ''
            return null
          }),
          examsService.getExamEnvelopes(selectedExamId.value, { page: 1, page_size: 500, hasPagination: true }).catch(() => ({ results: [] })),
          fetchSavedSubmissions(),
        ])
        const data = resp?.data || {}
        examDetails.value = resp ? data : null
        allExamRegisteredStudents.value = data.registered_students || []
        realEnvelopes.value = envRes?.results || []
        selectedEnvelopeCenterId.value = 'all'
        if (linkingErrMsg) {
          coreAlert('warning', { message: linkingErrMsg })
        }

        if (data.exam) {
          if (data.exam.governorate) currentEnvelope.governorate = data.exam.governorate
          if (data.exam.directorate) currentEnvelope.directorate = data.exam.directorate
        }
        if (allExamRegisteredStudents.value.length > 0) {
          const first = allExamRegisteredStudents.value[0]
          if (first.school_name) currentEnvelope.examCenter = first.school_name
          if (first.governorate && !currentEnvelope.governorate) currentEnvelope.governorate = first.governorate
          if (first.directorate && !currentEnvelope.directorate) currentEnvelope.directorate = first.directorate
        }

        // Default to showing all sheets for the exam instead of hiding sheets outside env[0]
        selectedRealEnvelopeId.value = '__free__'
        applySelectedRealEnvelope()
        activeConsoleTab.value = displaySheets.value.length > 0 ? 'scanned' : 'roster'
      } catch (err) {
        coreAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحميل بيانات الاختبار والأوراق المصححة' })
      } finally {
        loadingEnvelopes.value = false
      }
    }

    // Load Exams
    const fetchExams = async () => {
      loadingExams.value = true
      try {
        const resp = await api.get('/api/omr/exam-linking/')
        const data = resp.data?.results || resp.data || []
        availableExams.value = Array.isArray(data) ? data : []

        const targetExam = route.query.exam || route.query.exam_id
        if (targetExam) {
          selectedExamId.value = Number(targetExam)
        }
      } catch (err) {
        console.error('Failed to load exams:', err)
      } finally {
        loadingExams.value = false
      }
    }

    const onExamChange = async (val) => {
      if (val !== undefined && val !== null) {
        selectedExamId.value = val
      }
      batchResult.value = null
      batchFiles.value = []
      gradingError.value = null
      isCommitted.value = false
      selectedEnvelopeCenterId.value = 'all'
      activeConsoleTab.value = 'roster'
      await fetchExamDetails()
    }

    // File Handling
    const handleFileSelect = (e) => {
      if (e.target.files && e.target.files.length > 0) {
        batchFiles.value = [...batchFiles.value, ...Array.from(e.target.files)]
        batchResult.value = null
        gradingError.value = null
        e.target.value = ''
      }
    }

    const handleDrop = (e) => {
      isDragging.value = false
      if (e.dataTransfer?.files && e.dataTransfer.files.length > 0) {
        batchFiles.value = [...batchFiles.value, ...Array.from(e.dataTransfer.files)]
        batchResult.value = null
        gradingError.value = null
      }
    }

    const clearFiles = () => {
      batchFiles.value = []
      batchResult.value = null
      gradingError.value = null
      isCommitted.value = false
      activeConsoleTab.value = 'roster'
    }

    const totalBatchSizeFormatted = computed(() => {
      const bytes = batchFiles.value.reduce((acc, f) => acc + (f.size || 0), 0)
      if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
      return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
    })

    const formatTotalSize = () => totalBatchSizeFormatted.value

    // Real Event-Driven Batch Grading via Backend (ZERO fake client timers)

    const startBatchGrading = async () => {
      if (batchFiles.value.length === 0 || !selectedExamId.value) return
      isGrading.value = true
      gradingError.value = null
      gradingFailed.value = false
      failedStageIndex.value = null
      gradingFailureDetails.value = []
      lastAiRuntime.value = null
      gradingProgress.value = 0
      currentProcessingStepIndex.value = 0
      serverDoneSheets.value = 0
      serverTotalSheets.value = batchFiles.value.length
      liveThroughput.value = 0
      gradingStatus.value = `رفع الملفات إلى الخادم (${batchFiles.value.length} ملف)...`

      const progressToken = `omr_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`
      let pollInFlight = false
      let uploadDone = false

      const applyServerProgress = (st) => {
        if (!st || !st.found) return
        if (typeof st.stage_index === 'number') {
          currentProcessingStepIndex.value = st.stage_index
        }
        if (typeof st.total_sheets === 'number' && st.total_sheets > 0) {
          serverTotalSheets.value = st.total_sheets
        }
        if (typeof st.done_sheets === 'number') {
          serverDoneSheets.value = st.done_sheets
        }
        if (typeof st.sheets_per_sec === 'number') {
          liveThroughput.value = Number(st.sheets_per_sec.toFixed(2))
        }
        const total = Math.max(1, serverTotalSheets.value || batchFiles.value.length || 1)
        const done = Math.min(total, serverDoneSheets.value || 0)
        const intraSheet = st.status === 'running' && done < total
          ? Math.min(0.92, ((st.stage_index || 0) * 0.25))
          : 0
        const realPct = st.status === 'running'
          ? Math.min(99, Math.round(10 + ((done + intraSheet) / total) * 90))
          : 100
        if (realPct >= gradingProgress.value) {
          gradingProgress.value = realPct
        }
        const fname = st.current_filename ? ` (${st.current_filename})` : ''
        if (st.stage_label) {
          gradingStatus.value = `${st.stage_label}${fname}`
        }
      }

      const pollTimer = setInterval(async () => {
        if (!uploadDone || pollInFlight) return
        pollInFlight = true
        try {
          const { data } = await submissionsAPI.getBatchProgress(progressToken)
          applyServerProgress(data)
        } catch {
          // ignore transient poll hiccup while batch request is active
        } finally {
          pollInFlight = false
        }
      }, 180)

      try {
        if (selectedExamId.value && registeredStudents.value.length === 0) {
          await fetchExamDetails()
        }
        const formData = new FormData()
        batchFiles.value.forEach((f) => {
          formData.append('files', f)
        })
        formData.append('exam_id', String(selectedExamId.value))
        formData.append('template_id', 'AUTO')
        formData.append('progress_token', progressToken)
        formData.append('title', `مظروف ${currentEnvelope.envelopeCode} - ${currentEnvelope.examCenter} - ${currentEnvelope.hallNumber}`)

        const resp = await submissionsAPI.bulkUpload(formData, {
          onUploadProgress: (evt) => {
            if (evt.total && evt.total > 0) {
              const upRatio = Math.min(1, evt.loaded / evt.total)
              gradingProgress.value = Math.max(gradingProgress.value, Math.round(upRatio * 10))
              if (upRatio >= 1) {
                uploadDone = true
                gradingStatus.value = 'تغذية وسحب الأوراق على الخادم...'
              } else {
                gradingStatus.value = `رفع الملفات إلى الخادم... ${Math.round(upRatio * 100)}%`
              }
            } else {
              uploadDone = true
            }
          },
        })
        uploadDone = true
        clearInterval(pollTimer)
        try {
          const { data: finalProg } = await submissionsAPI.getBatchProgress(progressToken)
          applyServerProgress(finalProg)
        } catch {
          // non-blocking
        }
        const respData = resp?.data || {}
        const batchStatus = String(respData.batch_status || '').toLowerCase()
        const failedCount = Number(respData.failed_count || 0) + (Array.isArray(respData.rejected_files) ? respData.rejected_files.length : 0)
        const processedCount = Number(respData.completed_count || 0) + Number(respData.needs_review_count || 0)
        const failureList = Array.isArray(respData.failure_details) ? respData.failure_details : []
        const aiRt = respData.ai_runtime || null
        lastAiRuntime.value = aiRt
        gradingFailureDetails.value = failureList

        const runtimeSummary = aiRt
          ? `العتاد: ${aiRt.active_device || 'unknown'} | YOLO: ${aiRt.yolo_device || '—'} | CNN: ${aiRt.cnn_device || '—'}${aiRt.init_error ? ` (${aiRt.init_error})` : ''}`
          : ''

        const isTotalFailure =
          respData.success === false ||
          batchStatus === 'failed' ||
          (failedCount > 0 && processedCount === 0)
        const isPartialFailure = !isTotalFailure && (batchStatus === 'partially_completed' || failedCount > 0)

        batchResult.value = respData
        serverTotalSheets.value = respData.total_papers ?? serverTotalSheets.value
        serverDoneSheets.value = processedCount

        const firstFailText = failureList[0]
          ? `${failureList[0].filename ? failureList[0].filename + ' — ' : ''}${failureList[0].error_message || formatFailureLabel(failureList[0].error_code)}`
          : ''

        if (isTotalFailure) {
          const primaryErr =
            respData.error ||
            failureList[0]?.error_message ||
            respData.message ||
            'تعذر قراءة أو تصحيح أوراق المظروف. تأكد من وضوح الصور ومطابقتها للاختبار المحدد.'
          gradingFailed.value = true
          failedStageIndex.value = Math.min(3, Math.max(0, currentProcessingStepIndex.value || 2))
          gradingStatus.value = 'تعذر إتمام التصحيح — يرجى مراجعة سبب الفشل أدناه'
          gradingError.value = primaryErr
          coreAlert('errorData', {
            title: 'تعذر تصحيح أوراق المظروف',
            message: primaryErr,
            sub_message: failureList[0]?.filename ? `الملف: ${failureList[0].filename}` : '',
          })
        } else if (isPartialFailure) {
          await fetchSavedSubmissions()
          const primaryErr =
            respData.message ||
            `اكتمل التصحيح جزئياً مع تعذر قراءة ${failedCount} ورقة`
          gradingFailed.value = true
          failedStageIndex.value = Math.min(3, Math.max(0, currentProcessingStepIndex.value || 2))
          gradingStatus.value = `اكتمل جزئياً: نجحت ${processedCount} وتعذر قراءة ${failedCount} ورقة`
          gradingError.value = primaryErr
          activeConsoleTab.value = 'scanned'
          coreAlert('errorData', {
            title: 'اكتمل التصحيح جزئياً — توجد أوراق تعذر قراءتها',
            message: primaryErr,
            sub_message: firstFailText,
          })
        } else {
          await fetchSavedSubmissions()
          currentProcessingStepIndex.value = 4
          serverDoneSheets.value = respData.total_papers ?? serverDoneSheets.value
          gradingProgress.value = 100
          gradingStatus.value = 'اكتملت المعالجة وتصحيح المظروف بنجاح!'
          activeConsoleTab.value = 'scanned'
          coreAlert('success', {
            title: 'اكتمل تصحيح المظروف',
            message: respData.message || `تم تصحيح ${processedCount} ورقة بنجاح`,
            sub_message: runtimeSummary,
          })
          await new Promise((r) => setTimeout(r, 350))
          showUploadDialog.value = false
        }
      } catch (err) {
        clearInterval(pollTimer)
        console.error('Failed to grade batch:', err)
        const errMsg =
          err.response?.data?.error ||
          err.response?.data?.message ||
          err.message ||
          'تعذر استكمال المعالجة، يرجى فحص ملفات المظروف'
        gradingFailed.value = true
        failedStageIndex.value = Math.min(3, Math.max(0, currentProcessingStepIndex.value || 0))
        gradingStatus.value = 'توقفت المعالجة بسبب خطأ في الخادم'
        gradingError.value = errMsg
        coreAlert('errorData', {
          title: 'خطأ في معالجة المظروف',
          message: errMsg,
          sub_message: err.response?.status ? `HTTP ${err.response.status}` : '',
        })
      } finally {
        isGrading.value = false
      }
    }

    // Commit & Clearance
    const commitEnvelopeToControl = async () => {
      try {
        if (selectedExamId.value) {
          await gradebookAPI.dispatchToControl(selectedExamId.value, {
            envelope_code: currentEnvelope.envelopeCode,
            hall: currentEnvelope.hallNumber,
            governorate: currentEnvelope.governorate,
            notes: `تم اعتماد المظروف بمطابقة كاملة: ${actualScannedCount.value} ممسوح + ${currentEnvelope.absentCount} غياب.`,
          })
        }
        isCommitted.value = true
      } catch (err) {
        console.error('Dispatch API call failed:', err)
        isCommitted.value = false
        const msg = err.response?.data?.message || err.message || 'حدث خطأ أثناء ترحيل المظروف لنظام الكنترول'
        coreAlert('errorData', {
          title: 'فشل اعتماد المظروف وترحيله للكنترول',
          message: msg,
        })
      }
    }

    // Next Envelope Transition (advances to next REAL PrintEnvelope in the exam!)
    const prepareNextEnvelope = () => {
      if (filteredRealEnvelopes.value.length > 0) {
        const idx = filteredRealEnvelopes.value.findIndex((e) => String(e.id) === String(selectedRealEnvelopeId.value))
        const nextIdx = idx >= 0 && idx + 1 < filteredRealEnvelopes.value.length ? idx + 1 : 0
        onRealEnvelopeSelect(filteredRealEnvelopes.value[nextIdx].id)
        return
      }
      const match = currentEnvelope.hallNumber.match(/\d+/)
      const nextHall = match ? Number(match[0]) + 1 : 2
      currentEnvelope.hallNumber = `قاعة ${String(nextHall).padStart(2, '0')}`
      currentEnvelope.absentCount = 0
      generateEnvelopeBarcode()
      clearFiles()
    }

    const openDiscrepancyReport = async () => {
      if (!selectedExamId.value) {
        coreAlert('errorData', {
          title: 'تعذر تحرير المحضر',
          message: 'يرجى تحديد الاختبار أولاً قبل توثيق محضر العجز/الفائض.',
        })
        return
      }
      try {
        const { data } = await submissionsAPI.createDiscrepancyReport({
          exam_id: selectedExamId.value,
          envelope_id: selectedRealEnvelopeId.value || null,
          envelope_code: currentEnvelope.envelopeCode || '',
          exam_center: currentEnvelope.examCenter || '',
          hall_number: currentEnvelope.hallNumber || '',
          governorate: currentEnvelope.governorate || '',
          expected_count: Number(currentEnvelope.expectedCount) || 0,
          scanned_count: Number(actualScannedCount.value) || 0,
          absent_count: Number(currentEnvelope.absentCount) || 0,
          notes: `رُصد فارق (${discrepancyAmount.value} ورقة) أثناء مطابقة المظروف في شاشة المسح الضوئي.`,
        })
        const refCode = data?.report?.reference_code || ''
        coreAlert('success', {
          title: 'تم توثيق محضر عجز/فائض المظروف رسمياً',
          message: `الرقم المرجعي: ${refCode} | المقيدون: ${currentEnvelope.expectedCount} | الممسوح: ${actualScannedCount.value} | الغياب: ${currentEnvelope.absentCount} | الفارق: ${discrepancyAmount.value}`,
          sub_message: `${currentEnvelope.envelopeCode} — ${currentEnvelope.examCenter}`,
        })
      } catch (err) {
        const msg = err.response?.data?.message || err.message || 'تعذر حفظ محضر العجز/الفائض في قاعدة البيانات.'
        coreAlert('errorData', {
          title: 'فشل توثيق محضر العجز/الفائض',
          message: msg,
        })
      }
    }

    // Hot-Folder Directory Watcher
    const toggleHotFolder = async () => {
      if (hotFolderActive.value) {
        if (hotFolderInterval) clearInterval(hotFolderInterval)
        hotFolderActive.value = false
        return
      }

      if (!window.showDirectoryPicker) {
        coreAlert('info', {
          title: 'المراقبة التلقائية للمجلد غير مدعومة في هذا المتصفح',
          message: 'تتطلب ميزة Hot-Folder متصفحاً حديثاً يدعم File System Access API (مثل Chrome أو Edge). يمكنك سحب الملفات مباشرة إلى الصندوق.',
        })
        return
      }

      try {
        hotFolderHandle = await window.showDirectoryPicker({ mode: 'read' })
        hotFolderActive.value = true
        seenHotFolderFiles.clear()

        hotFolderInterval = setInterval(async () => {
          if (!hotFolderHandle || !hotFolderActive.value || isGrading.value) return
          try {
            const newFiles = []
            for await (const entry of hotFolderHandle.values()) {
              if (entry.kind === 'file') {
                const lower = entry.name.toLowerCase()
                if (lower.endsWith('.png') || lower.endsWith('.jpg') || lower.endsWith('.jpeg') || lower.endsWith('.pdf') || lower.endsWith('.tif')) {
                  if (!seenHotFolderFiles.has(entry.name)) {
                    seenHotFolderFiles.add(entry.name)
                    const file = await entry.getFile()
                    newFiles.push(file)
                  }
                }
              }
            }

            if (newFiles.length > 0) {
              batchFiles.value = [...batchFiles.value, ...newFiles]
              if (selectedExamId.value) {
                startBatchGrading()
              }
            }
          } catch (scanErr) {
            console.error('Error reading hot folder:', scanErr)
          }
        }, 2500)
      } catch (err) {
        if (err.name !== 'AbortError') {
          console.error('Failed to open directory:', err)
        }
      }
    }

    const openSheetPreview = async (sheet) => {
      let targetSheet = { ...sheet }

      // إذا كانت قائمة الأسئلة فارغة وكان هناك معرف تسليم أو رقم جلوس، جلب البيانات كاملة من السيرفر
      if (!targetSheet.questions || targetSheet.questions.length === 0) {
        try {
          let data = null
          const numId = Number(targetSheet.id)
          if (!isNaN(numId) && numId > 0 && numId < 10000) {
            try {
              const resp = await submissionsAPI.get(numId)
              data = resp.data?.data || resp.data
            } catch (fetchErr) {
              console.warn('Could not fetch submission by id:', fetchErr)
            }
          }
          if ((!data || !data.id) && targetSheet.seat_number && selectedExamId.value) {
            const resp = await submissionsAPI.list({
              exam: selectedExamId.value,
              search: targetSheet.seat_number,
            })
            const results = resp.data?.results || (Array.isArray(resp.data) ? resp.data : [])
            if (results.length > 0) {
              const matched = results.find(s => String(s.seat_number).trim() === String(targetSheet.seat_number).trim()) || results[0]
              const subDetail = await submissionsAPI.get(matched.id)
              data = subDetail.data?.data || subDetail.data
            }
          }
          if (data) {
            targetSheet.id = data.id || targetSheet.id
            targetSheet.questions = data.omr_result || data.questions || []
            targetSheet.image_url = data.original_image || targetSheet.image_url || ''
            targetSheet.annotated_url = data.aligned_image || targetSheet.annotated_url || targetSheet.image_url
            targetSheet.student_name = data.student_name || targetSheet.student_name
            targetSheet.seat_number = data.seat_number || targetSheet.seat_number
            targetSheet.model_code = data.exam_version_code || data.layout_result?.version_code || targetSheet.model_code || 'A'
            targetSheet.score = data.total_score != null ? data.total_score : (targetSheet.score != null ? targetSheet.score : 0)
            targetSheet.max_score = data.layout_result?.max_score || targetSheet.max_score || 50
            targetSheet.percentage = data.layout_result?.score_percent != null ? data.layout_result?.score_percent : (targetSheet.percentage || 0)
          }
        } catch (e) {
          console.warn('Could not load detailed submission for preview:', e)
        }
      }

      const img = targetSheet?.image_url || targetSheet?.original_image || ''
      const ann = targetSheet?.annotated_url || targetSheet?.aligned_image || img
      activePreviewSheet.value = {
        ...targetSheet,
        image_url: img,
        annotated_url: ann,
        questions: targetSheet?.questions || targetSheet?.omr_result || [],
      }
      previewMode.value = 'questions'
      previewQuestionsPage.value = 1
      getPreviewQuestionsData({ page: 1, page_size: previewQuestionsPageSize.value })
      previewDialog.value = true
    }

    onMounted(async () => {
      await fetchExams()
      await fetchExamDetails()
    })

    onUnmounted(() => {
      if (hotFolderInterval) clearInterval(hotFolderInterval)
    })

    return {
      stationNumber,
      loadingExams,
      availableExams,
      selectedExamId,
      onExamChange,
      // Standard Filters & Hierarchy
      filterInstitutionType,
      institutionTypeOptions,
      filterStage,
      filterClassTrack,
      filterSubject,
      filterCollege,
      filterDepartment,
      filterSpecialization,
      filterSemesterSubject,
      filterInstituteField,
      filterInstituteEducationSystem,
      filterInstituteSpecialization,
      filterInstituteSubject,
      subjectFilterParam,
      instituteSpecParam,
      isSchoolFilter,
      isOrgDisabled,
      orgPlaceholder,
      orgFieldLabel,
      onInstitutionTypeChange,
      onStageChange,
      onClassTrackChange,
      onSubjectChange,
      onCollegeChange,
      onDepartmentChange,
      onSpecializationChange,
      onInstituteFieldChange,
      onInstituteEducationSystemChange,
      onInstituteSpecializationChange,
      filterGovernorate,
      filterDirectorate,
      filterOrganization,
      orgParam,
      examFilterParam,
      onGovernorateChange,
      onDirectorateChange,
      onOrganizationChange,
      currentEnvelope,
      generateEnvelopeBarcode,
      expectedPresentSheets,
      registeredStudents,
      examDetails,
      fetchExamDetails,
      resetAllFilters,
      // Files & Processing
      batchFiles,
      isDragging,
      isGrading,
      gradingProgress,
      gradingStatus,
      gradingError,
      gradingFailed,
      failedStageIndex,
      gradingFailureDetails,
      lastAiRuntime,
      batchResult,
      scanningPipelineSteps,
      currentProcessingStepIndex,
      processedSheetsCount,
      totalSheetsCount,
      liveThroughput,
      handleFileSelect,
      handleDrop,
      clearFiles,
      formatTotalSize,
      totalBatchSizeFormatted,
      formatFailureLabel,
      startBatchGrading,
      // Reconciliation
      actualScannedCount,
      reconciliationCalculated,
      discrepancyAmount,
      reconciliationStatus,
      isCommitted,
      commitEnvelopeToControl,
      prepareNextEnvelope,
      openDiscrepancyReport,
      // Unified Console & Views
      activeConsoleTab,
      rosterMatchedCount,
      intruderSheets,
      isSheetInRoster,
      isNeedsReview,
      // Tables & KPIs
      displaySheets,
      successfulSheets,
      needsReviewSheets,
      currentEnvelopeAvgScore,
      selectedScannedSheets,
      selectedRegisteredStudents,
      selectedNeedsReviewSheets,
      regStudentsHeaders,
      regStudentsTableItems,
      getRegStudentsData,
      scannedSheetsHeaders,
      scannedSheetsTableItems,
      getScannedSheetsData,
      needsReviewHeaders,
      needsReviewTableItems,
      getNeedsReviewData,
      // Hot-Folder & Telemetry & Core Import Dialog & Real Envelopes
      hotFolderActive,
      toggleHotFolder,
      showTelemetryDialog,
      showUploadDialog,
      openUploadModal,
      uploadModalStep,
      loadingEnvelopes,
      realEnvelopes,
      selectedEnvelopeCenterId,
      envelopeCenterOptions,
      filteredRealEnvelopes,
      onEnvelopeCenterChange,
      selectedRealEnvelopeId,
      selectedRealEnvelope,
      realEnvelopeOptions,
      envelopeBarcodeSearch,
      onRealEnvelopeSelect,
      matchEnvelopeByBarcode,
      // Preview Dialog
      previewDialog,
      activePreviewSheet,
      previewMode,
      openSheetPreview,
      previewCounts,
      previewQuestionsHeaders,
      previewQuestionsTableItems,
      getPreviewQuestionsData,
      resolveImageUrl,
    }
  },
}
</script>

<style scoped>
.qb-national-control-console {
  direction: rtl;
}

/* ── Glassmorphic Summary Boxes ────────────────────────────── */
.summary-glass-box {
  background: rgba(var(--v-theme-surface-variant), 0.16);
  backdrop-filter: blur(8px);
  border: 1px solid rgba(var(--v-border-color), 0.28) !important;
  transition: all 0.2s ease;
}
.summary-glass-box:hover {
  background: rgba(var(--v-theme-surface-variant), 0.26);
  border-color: rgba(var(--v-theme-primary), 0.35) !important;
}

/* ── KPI Cards ─────────────────────────────────────────────── */
.kpi-card {
  border: 1px solid #e2e8f0;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.kpi-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.06);
}

.omr-import-card {
  background: rgb(var(--v-theme-surface)) !important;
  color: rgb(var(--v-theme-on-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.22);
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.35) !important;
}
.omr-import-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  padding: 16px 20px;
  background: rgba(var(--v-theme-primary), 0.04);
}
.omr-import-header__brand {
  display: flex;
  align-items: center;
  gap: 12px;
}
.omr-import-header__icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  background: rgba(var(--v-theme-primary), 0.12);
  display: flex;
  align-items: center;
  justify-content: center;
}
.omr-import-header__title {
  font-size: 1rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}
.omr-import-header__subtitle {
  font-size: 0.78rem;
  color: rgba(var(--v-theme-on-surface), 0.65);
}
.omr-steps-track {
  display: flex;
  align-items: center;
  gap: 6px;
}
.omr-steps-track__step {
  display: flex;
  align-items: center;
  gap: 6px;
}
.omr-steps-track__bubble {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(var(--v-border-color), 0.25);
}
.omr-steps-track__bubble.is-active { background: #2563eb; }
.omr-steps-track__bubble.is-done { background: #16a34a; }
.omr-steps-track__label { font-size: 0.75rem; font-weight: 600; color: rgba(var(--v-theme-on-surface), 0.6); white-space: nowrap; }
.omr-steps-track__label.is-active { color: #60a5fa; font-weight: 800; }
.omr-steps-track__label.is-done { color: #22c55e; }
.omr-steps-track__line { width: 18px; height: 2px; background: rgba(var(--v-border-color), 0.28); flex-shrink: 0; }
.omr-steps-track__line.is-done { background: #16a34a; }
.omr-issue-card.is-warning { background: rgba(245, 158, 11, 0.08); border-color: rgba(245, 158, 11, 0.35) !important; }
.omr-issue-card.is-error { background: rgba(239, 68, 68, 0.08); border-color: rgba(239, 68, 68, 0.35) !important; }
.omr-issue-row { background: rgba(var(--v-theme-on-surface), 0.04); border: 1px solid rgba(var(--v-border-color), 0.14); }
.omr-live-box.is-partial { border-color: rgba(245, 158, 11, 0.35) !important; }
.omr-live-box.is-total-fail { border-color: rgba(239, 68, 68, 0.4) !important; }
.omr-cta-btn { background: #2563eb !important; color: #ffffff !important; }
.omr-meta-line { gap: 4px 10px; line-height: 1.7; }
.omr-meta-sep { opacity: 0.45; }
.omr-dropzone {
  border: 2px dashed rgba(var(--v-theme-primary), 0.35);
  border-radius: 14px;
  padding: 28px 20px;
  text-align: center;
  background: rgba(var(--v-theme-primary), 0.02);
  transition: all 0.2s ease;
}
.omr-dropzone.is-dragover,
.omr-dropzone.is-active {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.05);
}
.omr-dropzone__icon {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  margin: 0 auto 10px auto;
  background: rgba(var(--v-theme-primary), 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
}
.omr-dropzone__icon.is-ok {
  background: rgba(var(--v-theme-success), 0.12);
}
.omr-live-box {
  background: rgba(var(--v-theme-primary), 0.025);
  border-color: rgba(var(--v-theme-primary), 0.18) !important;
}
.omr-live-ring {
  position: relative;
  width: 42px;
  height: 42px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.omr-live-ring__icon {
  position: absolute;
}
.omr-live-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: rgb(var(--v-theme-primary));
  animation: omrPulseDot 1.2s ease-in-out infinite;
}
@keyframes omrPulseDot {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.35; transform: scale(0.75); }
}
.omr-pipeline-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
@media (max-width: 600px) {
  .omr-pipeline-grid {
    grid-template-columns: 1fr;
  }
}
.omr-pipeline-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid rgba(var(--v-border-color), 0.16);
  background: rgb(var(--v-theme-surface));
  transition: all 0.2s ease;
}
.omr-pipeline-item.is-active {
  border-color: rgba(var(--v-theme-primary), 0.55);
  background: rgba(var(--v-theme-primary), 0.05);
}
.omr-pipeline-item.is-done {
  border-color: rgba(var(--v-theme-success), 0.35);
  background: rgba(var(--v-theme-success), 0.04);
}
.omr-pipeline-item.is-failed {
  border-color: rgba(var(--v-theme-error), 0.55);
  background: rgba(var(--v-theme-error), 0.07);
}
.omr-pipeline-item__icon {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: rgba(var(--v-border-color), 0.25);
}
.omr-pipeline-item.is-active .omr-pipeline-item__icon {
  background: rgb(var(--v-theme-primary));
}
.omr-pipeline-item.is-done .omr-pipeline-item__icon {
  background: rgb(var(--v-theme-success));
}
.omr-pipeline-item.is-failed .omr-pipeline-item__icon {
  background: rgb(var(--v-theme-error));
}
.omr-pipeline-item__title {
  font-size: 0.8rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.3;
}
.omr-pipeline-item__state {
  font-size: 0.72rem;
  font-weight: 700;
}

/* ── Formula Box ───────────────────────────────────────────── */
.formula-box {
  background: rgba(var(--v-theme-surface-variant), 0.25);
  border-color: rgba(var(--v-theme-outline), 0.2) !important;
  white-space: nowrap;
}

/* ── Upload Dropzone (Compact, Centered & Proportioned) ─────── */
.upload-dropzone {
  max-width: 680px;
  margin: 0 auto;
  background: rgba(var(--v-theme-surface-variant), 0.12);
  border: 2px dashed rgba(var(--v-border-color), 0.3);
  cursor: pointer;
  min-height: 180px;
  transition: all 0.25s ease;
  position: relative;
}

.upload-dropzone:hover, .upload-dropzone.is-dragover {
  border-color: rgba(var(--v-theme-primary), 0.7);
  background: rgba(var(--v-theme-primary), 0.05);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(var(--v-theme-primary), 0.1);
}

.upload-dropzone-ready {
  border: 1.5px solid rgba(var(--v-theme-primary), 0.35);
  background: linear-gradient(180deg, rgba(var(--v-theme-surface), 0.96), rgba(var(--v-theme-primary), 0.03));
  box-shadow: 0 4px 18px rgba(var(--v-theme-primary), 0.06);
  cursor: default;
}

/* ── Metadata Badges (Soft, Modern, RTL Aligned) ───────────── */
.metadata-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  background: rgba(var(--v-theme-surface-variant), 0.16);
  border: 1px solid rgba(var(--v-border-color), 0.12);
  border-radius: 8px;
  line-height: 1.2;
  white-space: nowrap;
  transition: all 0.2s ease;
}

.metadata-badge:hover {
  background: rgba(var(--v-theme-surface-variant), 0.28);
}

.metadata-badge .meta-icon {
  flex-shrink: 0;
  margin-inline-end: 4px;
}

.metadata-badge .meta-label {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), 0.6);
  font-weight: 400;
  white-space: nowrap;
  margin-inline-end: 5px;
}

.metadata-badge .meta-value {
  font-size: 0.78rem;
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
  white-space: nowrap;
}

/* ── Governorate Cards (Video Wall) ────────────────────────── */
.governorate-card {
  transition: all 0.2s ease;
}

.governorate-card:hover {
  border-color: #0284c7;
  box-shadow: 0 4px 12px rgba(2, 132, 199, 0.1);
}

/* ── Natural Seat Number Box (Official Standard) ───────────── */
.seat-number-box {
  display: inline-block;
  padding: 2px 8px;
  font-weight: 700;
  font-size: 0.88rem;
  color: rgb(var(--v-theme-on-surface));
  background: rgba(var(--v-theme-surface-variant), 0.12);
  border: 1px solid rgba(var(--v-border-color), 0.35);
  border-radius: 4px;
  letter-spacing: 0.5px;
  min-width: 64px;
  text-align: center;
}

/* ── Reconciliation Audit Panel ────────────────────────────── */
.reconciliation-audit-card {
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.03);
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-theme-primary), 0.15) !important;
}

.audit-equation-strip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: rgba(var(--v-theme-surface-variant), 0.12);
  padding: 5px 12px;
  border-radius: 8px;
  border: 1px solid rgba(var(--v-border-color), 0.15);
  white-space: nowrap;
}

.audit-cell {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 6px;
  font-size: 0.82rem;
  white-space: nowrap;
}

.audit-cell .cell-label {
  color: rgba(var(--v-theme-on-surface), 0.7);
  font-weight: 600;
  margin-inline-end: 4px;
}

.audit-cell .cell-val {
  font-weight: 700;
}

.stat-pill-badge {
  background: rgba(var(--v-theme-surface-variant), 0.15);
  border-color: rgba(var(--v-border-color), 0.12) !important;
  white-space: nowrap;
}

.audit-note {
  background: rgba(var(--v-theme-surface-variant), 0.05);
}

/* ── Official Meta Strip & Boxes for Details Dialog ────────── */
.official-meta-strip {
  background: rgba(var(--v-theme-surface-variant), 0.04);
}

.official-meta-box {
  display: inline-flex;
  flex-direction: column;
  justify-content: center;
  min-width: 85px;
  padding: 5px 12px;
  background: rgba(var(--v-theme-surface-variant), 0.08);
  border: 1px solid rgba(var(--v-border-color), 0.28);
  border-radius: 6px;
  transition: all 0.2s ease;
}

.official-meta-box .meta-label {
  font-size: 0.72rem;
  color: rgba(var(--v-theme-on-surface), 0.6);
  font-weight: 600;
  line-height: 1.2;
  margin-bottom: 2px;
}

.official-meta-box .meta-val {
  font-size: 0.9rem;
  color: rgb(var(--v-theme-on-surface));
  font-weight: 700;
  line-height: 1.3;
}

.status-box-warning {
  border-color: rgba(var(--v-theme-warning), 0.5) !important;
  background: rgba(var(--v-theme-warning), 0.06) !important;
}

.status-box-success {
  border-color: rgba(var(--v-theme-success), 0.5) !important;
  background: rgba(var(--v-theme-success), 0.06) !important;
}

.official-meta-stats-box {
  flex-direction: row !important;
  align-items: center;
  padding: 4px 12px;
}

/* ── Calm Official Notice Box (Toned Down Official Notice) ──── */
.official-notice-box {
  background: rgba(var(--v-theme-primary), 0.03);
  border: 1px solid rgba(var(--v-theme-primary), 0.18) !important;
  border-right: 4px solid rgb(var(--v-theme-primary)) !important;
}

/* ── High-Performance OMR Scanner Live Console ────────────── */
.scanning-live-console {
  background: linear-gradient(135deg, rgba(var(--v-theme-primary), 0.04) 0%, rgba(var(--v-theme-surface), 0.98) 100%) !important;
  border: 1px solid rgba(var(--v-theme-primary), 0.22) !important;
  box-shadow: 0 4px 18px rgba(var(--v-theme-primary), 0.06), 0 1px 3px rgba(0, 0, 0, 0.04);
  position: relative;
  overflow: hidden;
}

.scanner-sheet-counter-pill {
  display: inline-flex;
  align-items: center;
  padding: 5px 12px;
  background: rgba(var(--v-theme-surface-variant), 0.08);
  border: 1px solid rgba(var(--v-border-color), 0.2);
  border-radius: 6px;
  font-size: 0.82rem;
  color: rgb(var(--v-theme-on-surface));
}

.scanner-percentage-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 58px;
  padding: 4px 10px;
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
  border-radius: 6px;
  font-size: 0.92rem;
  box-shadow: 0 2px 6px rgba(var(--v-theme-primary), 0.25);
}

/* ── Circular Stepper Pipeline ───────────────────────────── */
.stepper-pipeline-container {
  padding: 4px 6px 0 6px;
}

.stepper-track-wrapper {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  position: relative;
}

.stepper-node-wrapper {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  z-index: 2;
}

/* Connecting bar between nodes (RTL support, doesn't cut across circles) */
.stepper-node-wrapper:not(:first-child)::before {
  content: '';
  position: absolute;
  top: 18px;
  right: calc(-50% + 25px);
  width: calc(100% - 50px);
  height: 4px;
  background: rgba(var(--v-theme-surface-variant), 0.4);
  border-radius: 999px;
  z-index: 1;
  transition: all 0.35s ease;
}

.stepper-node-wrapper.node-completed:not(:first-child)::before {
  background: #10b981 !important;
  box-shadow: 0 0 8px rgba(16, 185, 129, 0.4);
}

.stepper-node-wrapper.node-active:not(:first-child)::before {
  background: linear-gradient(to left, rgb(var(--v-theme-primary)), #10b981) !important;
}

.stepper-circle-anchor {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 3;
}

.stepper-circle {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgb(var(--v-theme-surface)) !important;
  border: 2px solid rgba(var(--v-border-color), 0.35);
  color: rgba(var(--v-theme-on-surface), 0.45);
  transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
  box-shadow: 0 0 0 5px rgb(var(--v-theme-surface)), 0 2px 6px rgba(0, 0, 0, 0.04);
}

/* 1. Pending Node */
.node-pending .stepper-circle {
  background: rgb(var(--v-theme-surface)) !important;
  border-color: rgba(var(--v-border-color), 0.3);
  color: rgba(var(--v-theme-on-surface), 0.4);
  box-shadow: 0 0 0 5px rgb(var(--v-theme-surface)), 0 1px 4px rgba(0, 0, 0, 0.03);
}

/* 2. Active Node */
.node-active .stepper-circle {
  background: rgb(var(--v-theme-primary)) !important;
  border-color: rgb(var(--v-theme-primary)) !important;
  color: #ffffff !important;
  transform: scale(1.1);
  box-shadow: 0 0 0 5px rgb(var(--v-theme-surface)), 0 0 0 8px rgba(var(--v-theme-primary), 0.22), 0 4px 12px rgba(var(--v-theme-primary), 0.4);
}

/* Active Pulsing Wave Ring */
.stepper-pulse-ring {
  position: absolute;
  top: -6px;
  left: -6px;
  right: -6px;
  bottom: -6px;
  border-radius: 50%;
  border: 2px solid rgb(var(--v-theme-primary));
  opacity: 0.8;
  animation: stepper-ring-expand 1.6s cubic-bezier(0.24, 0, 0.38, 1) infinite;
  pointer-events: none;
}

@keyframes stepper-ring-expand {
  0% { transform: scale(0.9); opacity: 0.8; }
  50% { transform: scale(1.25); opacity: 0.3; }
  100% { transform: scale(1.45); opacity: 0; }
}

.icon-active-breath {
  animation: icon-breath 1.4s ease-in-out infinite alternate;
}

@keyframes icon-breath {
  from { transform: scale(0.95); opacity: 0.9; }
  to { transform: scale(1.08); opacity: 1; }
}

/* 3. Completed Node (علامة الصح خضراء والحدود خضراء زمردية) */
.node-completed .stepper-circle {
  background: rgb(var(--v-theme-surface)) !important;
  border-color: #10b981 !important;
  color: #10b981 !important;
  box-shadow: 0 0 0 5px rgb(var(--v-theme-surface)), 0 0 0 6px rgba(16, 185, 129, 0.25), 0 2px 8px rgba(16, 185, 129, 0.2);
}

.checkmark-pop {
  animation: pop-in 0.35s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
}

@keyframes pop-in {
  0% { transform: scale(0.4); opacity: 0; }
  70% { transform: scale(1.25); }
  100% { transform: scale(1); opacity: 1; }
}

/* Stepper Node Typography */
.stepper-node-text {
  max-width: 140px;
}

.node-title {
  font-size: 0.78rem;
  line-height: 1.25;
  transition: color 0.2s ease;
}

.node-active .node-title {
  color: rgb(var(--v-theme-primary));
  font-weight: 800;
}

.node-completed .node-title {
  color: rgb(var(--v-theme-on-surface));
}

.node-pending .node-title {
  color: rgba(var(--v-theme-on-surface), 0.5);
  font-weight: 600;
}

.node-subtitle {
  font-size: 0.7rem;
  margin-top: 2px;
}

.status-completed-text {
  color: #10b981 !important;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
}

.status-active-text {
  color: rgb(var(--v-theme-primary));
  font-weight: 700;
  animation: pulse-text 1.2s ease-in-out infinite alternate;
}

@keyframes pulse-text {
  from { opacity: 0.7; }
  to { opacity: 1; }
}

.status-pending-text {
  color: rgba(var(--v-theme-on-surface), 0.4);
}

@media (max-width: 600px) {
  .stepper-circle {
    width: 32px;
    height: 32px;
    box-shadow: 0 0 0 4px rgb(var(--v-theme-surface)), 0 2px 5px rgba(0, 0, 0, 0.04);
  }
  .stepper-node-wrapper:not(:first-child)::before {
    top: 14px;
    right: calc(-50% + 20px);
    width: calc(100% - 40px);
  }
  .node-title {
    font-size: 0.7rem;
  }
  .node-subtitle {
    display: none;
  }
}
</style>
