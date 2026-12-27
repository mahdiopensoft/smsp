<template>
  <div>
            <!-- Integrated Flush Tabs inside a single card -->
            <div class="section-group-card rounded-2xl overflow-hidden mb-6 border-subtle">
              <div class="matrix-tabs-bar border-b-subtle d-flex" style="overflow-x: auto;">
                <button v-for="(tab, tIdx) in matrixTabItems" :key="tIdx"
                  class="matrix-tab-btn flex-1-1-100 pa-4 text-center cursor-pointer font-weight-bold d-flex align-center justify-center gap-2"
                  :class="{ 'is-active': activeTab === tIdx }"
                  @click="$emit('update:activeTab', tIdx)">
                  <v-icon size="20">{{ tab.icon }}</v-icon>
                  <span>{{ tab.label }}</span>
                </button>
              </div>

              <div class="pa-6 bg-transparent" style="overflow: hidden;">
                <!-- Live Multi-Dimensional Intersection Conflict Banner (Immediate feedback while editing!) -->
                <div v-if="liveFeasibilityConflicts.length" class="conflict-explain-box mb-4">
                  <div class="conflict-explain-title d-flex align-center ga-2 mb-1">
                    <v-icon size="18" color="warning">mdi-alert-circle-outline</v-icon>
                    <span>تنبيه مباشر: تعارض في تقاطع الشروط الحالية</span>
                  </div>
                  <ul class="ps-5 mb-2 conflict-explain-list">
                    <li v-for="(msg, cIdx) in liveFeasibilityConflicts" :key="cIdx">{{ msg }}</li>
                  </ul>
                  <div class="conflict-explain-hint">
                    <strong>الحل السريع:</strong> عدّل توزيع الوحدات/الصعوبة/النوع، أو استخدم الضبط التلقائي أو فعّل مرونة الصعوبة.
                  </div>
                  <div class="d-flex align-center justify-space-between flex-wrap ga-3 mt-2 pt-2" style="border-top: 1px dashed rgba(180, 83, 9, 0.3);">
                    <v-switch
                      :model-value="relaxDifficulty"
                      density="compact"
                      hide-details
                      color="primary"
                      label="مرونة مستوى الصعوبة عند التعارض"
                      @update:model-value="$emit('update:relaxDifficulty', $event)"
                    />
                    <custom-btn
                      type="show"
                      label="ضبط التوزيع تلقائياً"
                      icon="mdi-auto-fix"
                      color="primary"
                      variant="flat"
                      size="small"
                      class="font-weight-bold px-4"
                      :loading="adjustingBlueprint"
                      :click="() => $emit('autoAdjust')"
                    />
                  </div>
                </div>
                <v-alert
                  v-else-if="relaxedDifficultyNotice"
                  type="info"
                  variant="tonal"
                  density="compact"
                  class="mb-4"
                  icon="mdi-information-outline"
                >
                  {{ relaxedDifficultyNotice }}
                </v-alert>

                <!-- Units Distribution -->
                <div v-show="activeTab === 0">
                  <!-- Unified Flat Official Header (No Card) -->
                  <div class="matrix-subtab-header">
                    <div>
                      <div class="d-flex align-center gap-2 flex-wrap">
                        <h4 class="text-subtitle-1 font-weight-black mb-0 text-high-emphasis">
                          {{ exam.institution_type === 'university' ? 'توزيع الأسئلة على المفردات والموضوعات' : 'توزيع الأسئلة على الوحدات الدراسية' }}
                        </h4>
                        <v-chip v-if="modelsMode === 'advanced'" size="x-small" color="primary" variant="tonal" label class="font-weight-medium">
                          تخصيص حسب المجموعات
                        </v-chip>
                      </div>
                      <span class="text-caption text-medium-emphasis d-block mt-0.5">
                        {{ modelsMode === 'advanced' ? 'تحديد وتخصيص الأوزان النسبية للوحدات لكل مجموعة نماذج بشكل مستقل بحيث يعادل مجموع كل مجموعة 100%' : 'تحديد الأوزان النسبية للوحدات بحيث يكون مجموع نسب الأسئلة 100% تماماً' }}
                      </span>
                    </div>

                    <div v-if="modelsMode === 'advanced'" class="d-flex align-center gap-2 flex-wrap">
                      <custom-btn
                        type="show"
                        label="توزيع متساوٍ للكل"
                        icon="mdi-equal-box"
                        color="primary"
                        variant="tonal"
                        class="font-weight-bold rounded-xl text-none px-4"
                        :click="autoDistributeAllGroupsUnits"
                      />
                      <custom-btn
                        v-if="modelGroups.length > 1"
                        type="show"
                        label="نسخ هذا التوزيع للباقي"
                        icon="mdi-content-copy"
                        color="primary"
                        variant="tonal"
                        class="font-weight-bold rounded-xl text-none px-4"
                        :click="copyCurrentGroupUnitsToAll"
                      />
                    </div>
                    <custom-btn
                      v-else
                      type="show"
                      label="توزيع متساوٍ"
                      icon="mdi-scale-balance"
                      color="primary"
                      variant="tonal"
                      class="font-weight-bold rounded-xl text-none px-4"
                      :click="() => autoDistribute('units')"
                    />
                  </div>

                  <!-- Advanced Mode: Modern Model Groups Selector Hub (Zero Gray) -->
                  <div v-if="modelsMode === 'advanced'" class="model-groups-selector-hub mb-5">
                    <div class="d-flex align-center justify-space-between mb-3 flex-wrap gap-2">
                      <div class="d-flex align-center gap-2">
                        <div class="hub-bullet-dot"></div>
                        <span class="font-weight-black text-subtitle-2 text-high-emphasis">اختر مجموعة النماذج لتخصيص وحداتها:</span>
                        <v-chip size="x-small" color="primary" variant="tonal" label class="font-weight-medium">
                          {{ modelGroups.length }} مجموعات
                        </v-chip>
                      </div>
                      <span class="text-caption text-medium-emphasis d-flex align-center gap-1">
                        <v-icon size="14" color="primary">mdi-gesture-tap</v-icon>
                        انقر على أي مجموعة للانتقال لتخصيص وحداتها الدراسية
                      </span>
                    </div>

                    <div class="group-pills-grid">
                      <div
                        v-for="(grp, gIdx) in modelGroups"
                        :key="gIdx"
                        class="group-switch-pill"
                        :class="{ 'is-active': activeUnitGroupIndex === gIdx }"
                        @click="selectUnitGroup(gIdx)"
                      >
                        <div class="d-flex align-center justify-space-between gap-2 mb-1.5">
                          <div class="d-flex align-center gap-2">
                            <v-icon size="20" :color="activeUnitGroupIndex === gIdx ? 'primary' : 'medium-emphasis'">
                              {{ activeUnitGroupIndex === gIdx ? 'mdi-folder-open' : 'mdi-folder-outline' }}
                            </v-icon>
                            <span class="group-pill-title font-weight-black">
                              {{ grp.name || ('المجموعة ' + (gIdx + 1)) }}
                            </span>
                          </div>
                          <v-chip
                            size="x-small"
                            :color="difficultyColor(grp.difficulty_profile)"
                            variant="tonal"
                            label
                            class="font-weight-medium"
                          >
                            {{ difficultyLabel(grp.difficulty_profile) }}
                          </v-chip>
                        </div>

                        <div class="d-flex align-center justify-space-between mt-2 pt-2 border-t-subtle text-caption">
                          <span class="text-medium-emphasis">
                            النماذج: <strong class="text-high-emphasis">{{ getGroupVersionCodes(gIdx) }}</strong>
                            ({{ grp.count || 1 }})
                          </span>
                          <span
                            class="font-weight-black font-mono pill-percentage-badge"
                            :class="getGroupUnitsTotal(grp) === 100 ? 'is-complete' : 'is-pending'"
                          >
                            <v-icon size="12" start>{{ getGroupUnitsTotal(grp) === 100 ? 'mdi-check' : 'mdi-clock-outline' }}</v-icon>
                            {{ getGroupUnitsTotal(grp) }}%
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>

                  <!-- Advanced Mode: Prominent Active Group Hero Command Banner -->
                  <div v-if="modelsMode === 'advanced'" class="active-group-hero-banner mb-5">
                    <div class="d-flex align-center justify-space-between flex-wrap gap-4">
                      <div class="d-flex align-center gap-3">
                        <div class="active-group-hero-avatar">
                          <v-icon size="28" color="white">mdi-tune-vertical-variant</v-icon>
                        </div>
                        <div>
                          <div class="d-flex align-center gap-2 flex-wrap mb-1">
                            <h4 class="text-subtitle-1 font-weight-black mb-0 text-primary">
                              أوزان: {{ currentUnitGroup ? (currentUnitGroup.name || ('المجموعة ' + (activeUnitGroupIndex + 1))) : '' }}
                            </h4>
                            <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium">
                              {{ getGroupVersionCodes(activeUnitGroupIndex) }} ({{ currentUnitGroup ? currentUnitGroup.count : 1 }} نماذج)
                            </v-chip>
                            <v-chip size="small" :color="difficultyColor(currentUnitGroup?.difficulty_profile)" variant="tonal" label class="font-weight-medium">
                              {{ difficultyLabel(currentUnitGroup?.difficulty_profile) }}
                            </v-chip>
                          </div>
                          <span class="text-caption text-medium-emphasis d-block">
                            النسب المحددة بالأسفل تنطبق حصرياً على نماذج هذه المجموعة وتحدد نسبة الأسئلة المستخرجة من كل وحدة
                          </span>
                        </div>
                      </div>

                      <div class="d-flex align-center gap-3 flex-wrap">
                        <div class="hero-total-badge d-flex align-center gap-2 px-3 py-2 rounded-lg"
                          :class="currentGroupUnitsTotal === 100 ? 'badge-success' : 'badge-warning'">
                          <div>
                            <div class="text-caption font-weight-bold opacity-80">إجمالي النسبة</div>
                            <div class="font-weight-black text-h6 font-mono leading-none">
                              {{ currentGroupUnitsTotal }}%
                            </div>
                          </div>
                          <v-icon size="24">{{ currentGroupUnitsTotal === 100 ? 'mdi-check-decagram' : 'mdi-alert-circle-outline' }}</v-icon>
                        </div>

                        <custom-btn
                          type="show"
                          label="توزيع متساوٍ لهذه المجموعة"
                          icon="mdi-scale-balance"
                          color="primary"
                          variant="tonal"
                          class="font-weight-bold rounded-xl px-4"
                          :click="autoDistributeCurrentGroupUnits"
                        />
                      </div>
                    </div>
                  </div>

                  <!-- Empty State when no units loaded (Zero Gray, clean dotted border) -->
                  <div v-if="!currentActiveUnitsList || currentActiveUnitsList.length === 0" class="modern-empty-state mb-5">
                    <div class="empty-state-icon-box mx-auto mb-3">
                      <v-icon size="36" color="primary">mdi-book-open-blank-variant</v-icon>
                    </div>
                    <h4 class="font-weight-black text-subtitle-1 mb-1 text-high-emphasis">
                      لا توجد وحدات أو مفردات دراسية مسجلة لهذه المادة حالياً
                    </h4>
                    <p class="text-caption text-medium-emphasis mb-4 mx-auto" style="max-width: 480px;">
                      تأكد من اختيار المادة والصف الدراسي في الخطوة 1، أو انقر على الزر أدناه لإعادة فحص وتحميل الوحدات من قاعدة البيانات.
                    </p>
                    <custom-btn
                      type="show"
                      label="إعادة تحميل وفحص الوحدات"
                      icon="mdi-refresh"
                      color="primary"
                      variant="tonal"
                      class="font-weight-bold rounded-xl px-5"
                      :click="loadBlueprintUnits"
                    />
                  </div>

                  <!-- Units Cards Rendering -->
                  <template v-else-if="hasTermSeparation">
                    <template v-for="termId in [1, 2, 3]" :key="'term-' + termId">
                      <div v-if="currentActiveUnitsList.some(u => isUnitInTerm(u, termId))" class="mb-5">
                        <div class="term-header-banner mb-3 d-flex align-center gap-2">
                          <v-icon size="20" color="primary">mdi-book-open-page-variant</v-icon>
                          <span class="font-weight-black text-subtitle-2 text-primary" v-if="termId === 1">الفصل الدراسي الأول</span>
                          <span class="font-weight-black text-subtitle-2 text-primary" v-else-if="termId === 2">الفصل الدراسي الثاني</span>
                          <span class="font-weight-black text-subtitle-2 text-primary" v-else>{{ exam.institution_type === 'university' ? 'موضوعات عامة' : 'وحدات عامة' }}</span>
                        </div>
                        <v-row dense>
                          <v-col
                            v-for="unit in currentActiveUnitsList.filter(u => isUnitInTerm(u, termId))"
                            :key="'grp-' + activeUnitGroupIndex + '-u-' + unit.id"
                            cols="12"
                            md="6"
                          >
                            <div class="modern-unit-card mb-3" :class="{ 'is-excluded': unit.isExcluded }">
                              <div class="d-flex justify-space-between align-start mb-2 gap-2">
                                <div class="flex-grow-1">
                                  <div class="d-flex align-center gap-2 flex-wrap mb-1">
                                    <span class="unit-title font-weight-black text-subtitle-2">{{ unit.name }}</span>
                                    <v-chip v-if="unit.isExcluded" size="x-small" color="error" variant="tonal" label class="font-weight-medium">
                                      <v-icon start size="12">mdi-cancel</v-icon>
                                      مستبعد من الاختبار
                                    </v-chip>
                                  </div>
                                  
                                  <div class="d-flex align-center gap-2 flex-wrap">
                                    <v-chip size="x-small" variant="tonal" label color="primary" class="font-weight-medium">
                                      {{ unit.lessonsCount ?? getUnitLessonsCount(unit.id) }} {{ exam.institution_type === 'university' ? 'محاضرة' : 'درس' }}
                                    </v-chip>
                                    <v-chip
                                      size="x-small"
                                      variant="tonal"
                                      label
                                      :color="getUnitAvailable(unit) > 0 ? 'success' : 'secondary'"
                                      class="font-weight-medium font-mono"
                                    >
                                      المتاح: {{ getUnitAvailable(unit) }} سؤال
                                    </v-chip>
                                    <custom-btn
                                      type="show"
                                      :label="exam.institution_type === 'university' ? 'محتوى المفردة' : 'محتوى الوحدة'"
                                      icon="mdi-eye-outline"
                                      color="primary"
                                      variant="text"
                                      class="px-1 text-none"
                                      :click="() => { openUnitDetails(unit.id, unit.name) }"
                                    />
                                  </div>
                                  <div v-if="Number(exam.questionsCount) > 0" class="d-flex align-center gap-2 flex-wrap text-caption mt-1 text-medium-emphasis">
                                    <span>المحدد: <strong class="text-primary font-mono">{{ unit.count ?? getUnitRequiredQuestions(unit) }}</strong> سؤال</span>
                                    <span>({{ unit.percentage || 0 }}%)</span>
                                    <span>•</span>
                                    <span>المتبقي: <strong class="font-mono">{{ Math.max(0, getUnitAvailable(unit) - (unit.count ?? getUnitRequiredQuestions(unit))) }}</strong></span>
                                  </div>
                                </div>

                                <!-- Exact Count Stepper (capped by real available balance) -->
                                <div class="d-flex align-center gap-1 unit-stepper-box">
                                  <v-btn
                                    :icon="unit.locked ? 'mdi-lock' : 'mdi-lock-open-variant-outline'"
                                    size="x-small"
                                    :color="unit.locked ? 'warning' : 'secondary'"
                                    variant="text"
                                    :title="unit.locked ? 'إلغاء تثبيت العدد' : 'تثبيت هذا العدد عند التوزيع المتساوي'"
                                    :disabled="unit.isExcluded || getUnitAvailable(unit) <= 0"
                                    @click="unit.locked = !unit.locked"
                                  />
                                  <v-btn
                                    icon="mdi-minus"
                                    size="x-small"
                                    color="primary"
                                    variant="tonal"
                                    class="rounded-lg"
                                    title="إنقاص سؤال واحد"
                                    aria-label="إنقاص سؤال واحد"
                                    :disabled="unit.isExcluded || unit.locked || (unit.count || 0) <= 0"
                                    @click="adjustUnitCount(unit.id, -1)"
                                  />
                                  <div class="unit-percentage-display font-mono" :class="{ 'is-zero': !(unit.count || 0), 'is-excluded': unit.isExcluded }">
                                    {{ unit.count ?? 0 }}
                                  </div>
                                  <v-btn
                                    icon="mdi-plus"
                                    size="x-small"
                                    color="primary"
                                    variant="tonal"
                                    class="rounded-lg"
                                    title="زيادة سؤال واحد"
                                    aria-label="زيادة سؤال واحد"
                                    :disabled="unit.isExcluded || unit.locked || getUnitAvailable(unit) <= 0 || (unit.count || 0) >= getUnitAvailable(unit) || totalUnitsAssignedCount >= Number(exam.questionsCount)"
                                    @click="adjustUnitCount(unit.id, 1)"
                                  />
                                </div>
                              </div>

                              <!-- Exact Count Slider (step=1, capped at available) -->
                              <v-slider
                                :model-value="unit.count ?? 0"
                                :disabled="unit.isExcluded || unit.locked || getUnitAvailable(unit) <= 0"
                                @update:model-value="(val) => updateUnitCount(unit.id, val)"
                                :min="0"
                                :max="Math.max(0, Math.min(getUnitAvailable(unit), Number(exam.questionsCount) || 0))"
                                :step="1"
                                :color="unit.isExcluded ? 'error' : 'primary'"
                                track-color="rgba(var(--v-theme-primary), 0.14)"
                                hide-details
                                thumb-size="14"
                                track-size="5"
                                class="mt-1"
                              />
                              <div v-if="!unit.isExcluded && getUnitAvailable(unit) === 0" class="text-caption text-medium-emphasis mt-1">
                                لا توجد أسئلة معتمدة في هذه الوحدة حالياً
                              </div>
                            </div>
                          </v-col>
                        </v-row>
                      </div>
                    </template>
                  </template>
                  <template v-else>
                    <v-row dense>
                      <v-col
                        v-for="unit in currentActiveUnitsList"
                        :key="'grp-' + activeUnitGroupIndex + '-u-' + unit.id"
                        cols="12"
                        md="6"
                      >
                        <div class="modern-unit-card mb-3" :class="{ 'is-excluded': unit.isExcluded }">
                          <div class="d-flex justify-space-between align-start mb-2 gap-2">
                            <div class="flex-grow-1">
                              <div class="d-flex align-center gap-2 flex-wrap mb-1">
                                <span class="unit-title font-weight-black text-subtitle-2">{{ unit.name }}</span>
                                <v-chip v-if="unit.isExcluded" size="x-small" color="error" variant="tonal" label class="font-weight-medium">
                                  <v-icon start size="12">mdi-cancel</v-icon>
                                  مستبعد من الاختبار
                                </v-chip>
                              </div>
                              
                              <div class="d-flex align-center gap-2 flex-wrap">
                                <v-chip size="x-small" variant="tonal" label color="primary" class="font-weight-medium">
                                  {{ unit.lessonsCount ?? getUnitLessonsCount(unit.id) }} {{ exam.institution_type === 'university' ? 'محاضرة' : 'درس' }}
                                </v-chip>
                                <v-chip
                                  size="x-small"
                                  variant="tonal"
                                  label
                                  :color="getUnitAvailable(unit) > 0 ? 'success' : 'secondary'"
                                  class="font-weight-medium font-mono"
                                >
                                  المتاح: {{ getUnitAvailable(unit) }} سؤال
                                </v-chip>
                                <custom-btn
                                  type="show"
                                  :label="exam.institution_type === 'university' ? 'محتوى المفردة' : 'محتوى الوحدة'"
                                  icon="mdi-eye-outline"
                                  color="primary"
                                  variant="text"
                                  class="px-1 text-none"
                                  :click="() => { openUnitDetails(unit.id, unit.name) }"
                                />
                              </div>
                              <div v-if="Number(exam.questionsCount) > 0" class="d-flex align-center gap-2 flex-wrap text-caption mt-1 text-medium-emphasis">
                                <span>المحدد: <strong class="text-primary font-mono">{{ unit.count ?? getUnitRequiredQuestions(unit) }}</strong> سؤال</span>
                                <span>({{ unit.percentage || 0 }}%)</span>
                                <span>•</span>
                                <span>المتبقي: <strong class="font-mono">{{ Math.max(0, getUnitAvailable(unit) - (unit.count ?? getUnitRequiredQuestions(unit))) }}</strong></span>
                              </div>
                            </div>

                            <!-- Exact Count Stepper -->
                            <div class="d-flex align-center gap-1 unit-stepper-box">
                              <v-btn
                                :icon="unit.locked ? 'mdi-lock' : 'mdi-lock-open-variant-outline'"
                                size="x-small"
                                :color="unit.locked ? 'warning' : 'secondary'"
                                variant="text"
                                :title="unit.locked ? 'إلغاء تثبيت العدد' : 'تثبيت هذا العدد عند التوزيع المتساوي'"
                                :disabled="unit.isExcluded || getUnitAvailable(unit) <= 0"
                                @click="unit.locked = !unit.locked"
                              />
                              <v-btn
                                icon="mdi-minus"
                                size="x-small"
                                color="primary"
                                variant="tonal"
                                class="rounded-lg"
                                title="إنقاص سؤال واحد"
                                aria-label="إنقاص سؤال واحد"
                                :disabled="unit.isExcluded || unit.locked || (unit.count || 0) <= 0"
                                @click="adjustUnitCount(unit.id, -1)"
                              />
                              <div class="unit-percentage-display font-mono" :class="{ 'is-zero': !(unit.count || 0), 'is-excluded': unit.isExcluded }">
                                {{ unit.count ?? 0 }}
                              </div>
                              <v-btn
                                icon="mdi-plus"
                                size="x-small"
                                color="primary"
                                variant="tonal"
                                class="rounded-lg"
                                title="زيادة سؤال واحد"
                                aria-label="زيادة سؤال واحد"
                                :disabled="unit.isExcluded || unit.locked || getUnitAvailable(unit) <= 0 || (unit.count || 0) >= getUnitAvailable(unit) || totalUnitsAssignedCount >= Number(exam.questionsCount)"
                                @click="adjustUnitCount(unit.id, 1)"
                              />
                            </div>
                          </div>

                          <!-- Exact Count Slider -->
                          <v-slider
                            :model-value="unit.count ?? 0"
                            :disabled="unit.isExcluded || unit.locked || getUnitAvailable(unit) <= 0"
                            @update:model-value="(val) => updateUnitCount(unit.id, val)"
                            :min="0"
                            :max="Math.max(0, Math.min(getUnitAvailable(unit), Number(exam.questionsCount) || 0))"
                            :step="1"
                            :color="unit.isExcluded ? 'error' : 'primary'"
                            track-color="rgba(var(--v-theme-primary), 0.14)"
                            hide-details
                            thumb-size="14"
                            track-size="5"
                            class="mt-1"
                          />
                          <div v-if="!unit.isExcluded && getUnitAvailable(unit) === 0" class="text-caption text-medium-emphasis mt-1">
                            لا توجد أسئلة معتمدة في هذه الوحدة حالياً
                          </div>
                        </div>
                      </v-col>
                    </v-row>
                  </template>

                  <!-- Bottom Balance Status Card (Exact Count) -->
                  <div v-if="totalUnitsAssignedCount !== Number(exam.questionsCount)" class="unit-balance-alert-card is-warning mt-4">
                    <div class="d-flex align-center justify-space-between flex-wrap gap-3">
                      <div class="d-flex align-center gap-3">
                        <v-icon size="24" color="warning">mdi-alert-circle-outline</v-icon>
                        <div>
                          <div class="font-weight-bold text-subtitle-2 mb-0.5">
                            توزيع أسئلة الوحدات غير مكتمل ({{ totalUnitsAssignedCount }} / {{ exam.questionsCount }} سؤال)
                          </div>
                          <span class="text-caption text-medium-emphasis">
                            <template v-if="totalUnitsAssignedCount < Number(exam.questionsCount)">
                              يتبقى <strong>{{ Number(exam.questionsCount) - totalUnitsAssignedCount }}</strong> سؤال لتكتمل ورقة الاختبار.
                            </template>
                            <template v-else>
                              تم تجاوز العدد المطلوب بمقدار <strong>{{ totalUnitsAssignedCount - Number(exam.questionsCount) }}</strong> سؤال.
                            </template>
                          </span>
                        </div>
                      </div>

                      <custom-btn
                        type="show"
                        label="توزيع تلقائي حسب المتاح"
                        icon="mdi-scale-balance"
                        color="primary"
                        variant="tonal"
                        class="font-weight-medium rounded-xl text-none px-4"
                        :click="autoDistributeCurrentGroupUnits"
                      />
                    </div>
                  </div>

                  <div v-else class="unit-balance-alert-card is-success mt-4">
                    <div class="d-flex align-center gap-3">
                      <v-icon size="24" color="success">mdi-check-circle-outline</v-icon>
                      <div>
                        <div class="font-weight-bold text-subtitle-2 mb-0.5 text-success">
                          توزيع أسئلة الوحدات مكتمل ({{ totalUnitsAssignedCount }} / {{ exam.questionsCount }} سؤال — 100%)
                        </div>
                        <span class="text-caption text-medium-emphasis">جميع الوحدات المختارة ضمن الرصيد المعتمد الفعلي.</span>
                      </div>
                    </div>
                  </div>
                </div>

                <!-- Difficulty Distribution -->
                <div v-show="activeTab === 1">
                  <!-- ═══ ADVANCED MODE: Managed per group in Step 1 ═══ -->
                  <template v-if="modelsMode === 'advanced'">
                    <v-alert type="info" variant="tonal" density="comfortable" class="rounded-2xl mb-5">
                      <div class="d-flex align-center justify-space-between flex-wrap gap-3">
                        <div class="d-flex align-center gap-3">
                          <v-avatar size="38" color="info" variant="tonal" class="rounded-xl">
                            <v-icon size="24" color="info">mdi-tune-variant</v-icon>
                          </v-avatar>
                          <div>
                            <div class="font-weight-black text-subtitle-2">أنت تعمل في وضع النماذج المتقدمة والمناطقية (Advanced Mode)</div>
                            <div class="text-caption text-medium-emphasis">
                              تم تحديد وتوزيع نسب مستويات الصعوبة لكل مجموعة نماذج ومناطقها بشكل مستقل في <strong>الخطوة 1</strong>، ولا تسري أشرطة الصعوبة الموحدة هنا.
                            </div>
                          </div>
                        </div>
                        <custom-btn
                          type="show"
                          label="تعديل صعوبة المجموعات في الخطوة 1"
                          icon="mdi-cog-outline"
                          color="primary"
                          variant="tonal"
                          class="font-weight-bold"
                          :click="() => { step = 1 }"
                        />
                      </div>
                    </v-alert>

                    <div class="matrix-level-card pa-5 rounded-xl border-subtle mb-4">
                      <h5 class="text-subtitle-2 font-weight-black mb-3 d-flex align-center gap-2">
                        <v-icon size="20" color="primary">mdi-format-list-checks</v-icon>
                        جدول توزيع الصعوبة المعتمد لمجموعات النماذج:
                      </h5>
                      <v-table density="compact" class="executive-table rounded-xl border-subtle">
                        <thead>
                          <tr class="table-header-row">
                            <th class="font-weight-bold">المجموعة</th>
                            <th class="font-weight-bold">النماذج التابعة</th>
                            <th class="font-weight-bold">ملف الصعوبة</th>
                            <th class="font-weight-bold">سهل</th>
                            <th class="font-weight-bold">متوسط</th>
                            <th class="font-weight-bold">صعب</th>
                            <th class="font-weight-bold">المناطق المستهدفة</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr v-for="(group, gIdx) in modelGroups" :key="gIdx">
                            <td class="font-weight-bold">{{ group.name || ('المجموعة ' + (gIdx + 1)) }}</td>
                            <td>
                              <v-chip size="x-small" color="primary" variant="tonal" label class="font-weight-medium font-mono">
                                {{ getGroupVersionCodes(gIdx) }} ({{ group.count }} نماذج)
                              </v-chip>
                            </td>
                            <td>
                              <v-chip size="x-small" :color="difficultyColor(group.difficulty_profile)" variant="tonal" label class="font-weight-medium">
                                {{ difficultyLabel(group.difficulty_profile) }}
                              </v-chip>
                            </td>
                            <td>
                              <span class="text-success font-weight-bold">{{ group.difficulty_distribution.easy }}%</span>
                            </td>
                            <td>
                              <span class="text-warning font-weight-bold">{{ group.difficulty_distribution.medium }}%</span>
                            </td>
                            <td>
                              <span class="text-error font-weight-bold">{{ group.difficulty_distribution.hard }}%</span>
                            </td>
                            <td class="text-caption">
                              <span v-if="group.target_ids && group.target_ids.length > 0" class="font-weight-bold text-primary">
                                {{ getGroupTargetNames(group) }}
                              </span>
                              <span v-else-if="(group.scope_level || 'all') === 'all'" class="text-success font-weight-bold">
                                كافة المناطق (عام)
                              </span>
                              <span v-else class="text-medium-emphasis">لم يتم التحديد</span>
                            </td>
                          </tr>
                        </tbody>
                      </v-table>
                    </div>
                  </template>

                  <!-- ═══ UNIFORM MODE: Editable Sliders ═══ -->
                  <template v-else>
                    <div class="matrix-subtab-header">
                      <div>
                        <h4 class="text-subtitle-1 font-weight-black mb-0 text-high-emphasis">توزيع مستويات الصعوبة (الوضع الموحد)</h4>
                        <span class="text-caption text-medium-emphasis d-block mt-0.5">تسري هذه النسب على جميع النماذج المنتجة بالتساوي</span>
                      </div>
                      <custom-btn
                        type="show"
                        label="توزيع متساوٍ"
                        icon="mdi-scale-balance"
                        color="primary"
                        variant="tonal"
                        class="font-weight-bold rounded-xl text-none px-4"
                        :click="() => autoDistribute('difficulty')"
                      />
                    </div>

                    <v-row dense>
                      <v-col v-for="(level, index) in blueprint.difficulty" :key="index" cols="12" md="4">
                        <div class="matrix-level-card pa-4 rounded-xl border-subtle mb-2" :class="{ 'opacity-60': getDifficultyAvailable(level) === 0 }">
                          <div class="d-flex justify-space-between align-center gap-2 mb-2">
                            <div>
                              <span class="font-weight-bold d-block">{{ level.name }}</span>
                              <v-chip size="x-small" :color="getDifficultyAvailable(level) > 0 ? 'primary' : 'secondary'" variant="tonal" label class="font-weight-medium font-mono mt-1">
                                المتاح: {{ getDifficultyAvailable(level) }} سؤال
                              </v-chip>
                            </div>
                            <div class="d-flex align-center gap-1 unit-stepper-box">
                              <v-btn
                                :icon="level.locked ? 'mdi-lock' : 'mdi-lock-open-variant-outline'"
                                size="x-small"
                                :color="level.locked ? 'warning' : 'secondary'"
                                variant="text"
                                :title="level.locked ? 'إلغاء تثبيت العدد' : 'تثبيت هذا العدد عند التوزيع المتساوي'"
                                :disabled="getDifficultyAvailable(level) <= 0"
                                @click="level.locked = !level.locked"
                              />
                              <v-btn icon="mdi-minus" size="x-small" color="primary" variant="tonal" class="rounded-lg"
                                :disabled="level.locked || (level.count || 0) <= 0"
                                @click="updateDifficultyCount(index, (level.count || 0) - 1)" />
                              <div class="unit-percentage-display font-mono" :class="{ 'is-zero': !(level.count || 0) }">
                                {{ level.count ?? 0 }}
                              </div>
                              <v-btn icon="mdi-plus" size="x-small" color="primary" variant="tonal" class="rounded-lg"
                                :disabled="level.locked || getDifficultyAvailable(level) <= 0 || (level.count || 0) >= getDifficultyAvailable(level) || totalDifficultyAssignedCount >= Number(exam.questionsCount)"
                                @click="updateDifficultyCount(index, (level.count || 0) + 1)" />
                            </div>
                          </div>
                          <v-slider
                            :model-value="level.count ?? 0"
                            :disabled="level.locked || getDifficultyAvailable(level) <= 0"
                            @update:model-value="(val) => updateDifficultyCount(index, val)"
                            :min="0"
                            :max="Math.max(0, Math.min(getDifficultyAvailable(level), Number(exam.questionsCount) || 0))"
                            :step="1"
                            color="primary"
                            hide-details
                            thumb-size="14"
                            track-size="5"
                            class="mt-1"
                          />
                          <div class="text-caption text-medium-emphasis mt-1">
                            <span v-if="getDifficultyAvailable(level) === 0">لا توجد أسئلة معتمدة في هذا المستوى داخل الوحدات المختارة</span>
                            <span v-else>النسبة المحسوبة تلقائياً: <strong class="font-mono">{{ level.percentage || 0 }}%</strong></span>
                          </div>
                        </div>
                      </v-col>
                    </v-row>

                    <v-alert
                      :type="totalDifficultyAssignedCount === Number(exam.questionsCount) ? 'success' : 'warning'"
                      density="compact"
                      variant="tonal"
                      class="mt-4 rounded-xl text-caption"
                    >
                      الموزّع حالياً: <strong>{{ totalDifficultyAssignedCount }}</strong> من أصل <strong>{{ exam.questionsCount }}</strong> سؤال
                      <span v-if="totalDifficultyAssignedCount !== Number(exam.questionsCount)">
                        — يجب أن يتطابق المجموع تماماً مع عدد أسئلة الاختبار.
                      </span>
                    </v-alert>
                  </template>
                </div>

                <!-- Bloom Levels (Optional) -->
                <div v-show="activeTab === 2">
                  <div class="matrix-subtab-header">
                    <div>
                      <div class="d-flex align-center gap-3 flex-wrap">
                        <h4 class="text-subtitle-1 font-weight-black mb-0 text-high-emphasis">مستويات بلوم المعرفية</h4>
                        <v-switch
                          :model-value="bloomEnabled" @update:model-value="$emit('update:bloomEnabled', $event)"
                          color="primary"
                          hide-details
                          density="compact"
                          class="ma-0 pa-0"
                          :label="bloomEnabled ? 'مفعل' : 'غير مفعل (تلقائي)'"
                        />
                      </div>
                      <span class="text-caption text-medium-emphasis d-block mt-0.5">
                        توزيع نسب الأسئلة حسب المستويات المعرفية لهرم بلوم عند التفعيل
                      </span>
                    </div>
                    <custom-btn
                      v-if="bloomEnabled"
                      type="show"
                      label="توزيع متساوٍ"
                      icon="mdi-scale-balance"
                      color="primary"
                      variant="tonal"
                      class="font-weight-bold rounded-xl text-none px-4"
                      :click="() => autoDistribute('bloom')"
                    />
                  </div>

                  <v-alert v-if="!bloomEnabled" type="info" variant="tonal" density="compact" class="rounded-xl mb-4">
                    <v-icon start>mdi-information</v-icon>
                    مستويات بلوم المعرفية غير مفعلة تلقائياً — لن تدخل في حسبة توليد الاختبار، ويتم توزيع الأسئلة واعتمادها حسب أوزان الصعوبة والوحدات فقط.
                  </v-alert>

                  <v-row v-if="bloomEnabled" dense>
                    <v-col v-for="(level, index) in blueprint.bloom" :key="index" cols="12" sm="6" md="4">
                      <div class="matrix-level-card pa-4 rounded-xl border-subtle mb-2" :class="{ 'opacity-60': getBloomAvailable(level) === 0 }">
                        <div class="d-flex justify-space-between align-center gap-2 mb-2">
                          <div>
                            <span class="font-weight-bold d-block">{{ level.name }}</span>
                            <v-chip size="x-small" :color="getBloomAvailable(level) > 0 ? 'primary' : 'secondary'" variant="tonal" label class="font-weight-medium font-mono mt-1">
                              المتاح: {{ getBloomAvailable(level) }} سؤال
                            </v-chip>
                          </div>
                          <div class="d-flex align-center gap-1 unit-stepper-box">
                            <v-btn
                              :icon="level.locked ? 'mdi-lock' : 'mdi-lock-open-variant-outline'"
                              size="x-small"
                              :color="level.locked ? 'warning' : 'secondary'"
                              variant="text"
                              :title="level.locked ? 'إلغاء تثبيت العدد' : 'تثبيت هذا العدد عند التوزيع المتساوي'"
                              :disabled="getBloomAvailable(level) <= 0"
                              @click="level.locked = !level.locked"
                            />
                            <v-btn icon="mdi-minus" size="x-small" color="primary" variant="tonal" class="rounded-lg"
                              :disabled="level.locked || (level.count || 0) <= 0"
                              @click="updateBloomCount(index, (level.count || 0) - 1)" />
                            <div class="unit-percentage-display font-mono" :class="{ 'is-zero': !(level.count || 0) }">
                              {{ level.count ?? 0 }}
                            </div>
                            <v-btn icon="mdi-plus" size="x-small" color="primary" variant="tonal" class="rounded-lg"
                              :disabled="level.locked || getBloomAvailable(level) <= 0 || (level.count || 0) >= getBloomAvailable(level) || totalBloomAssignedCount >= Number(exam.questionsCount)"
                              @click="updateBloomCount(index, (level.count || 0) + 1)" />
                          </div>
                        </div>
                        <v-slider
                          :model-value="level.count ?? 0"
                          :disabled="level.locked || getBloomAvailable(level) <= 0"
                          @update:model-value="(val) => updateBloomCount(index, val)"
                          :min="0"
                          :max="Math.max(0, Math.min(getBloomAvailable(level), Number(exam.questionsCount) || 0))"
                          :step="1"
                          color="primary"
                          hide-details
                          thumb-size="14"
                          track-size="5"
                          class="mt-1"
                        />
                        <div class="text-caption text-medium-emphasis mt-1">
                          <span v-if="getBloomAvailable(level) === 0">لا توجد أسئلة معتمدة لهذا المستوى</span>
                          <span v-else>النسبة: <strong class="font-mono">{{ level.percentage || 0 }}%</strong></span>
                        </div>
                      </div>
                    </v-col>
                  </v-row>
                  <v-alert v-if="bloomEnabled && totalBloomAssignedCount !== Number(exam.questionsCount)"
                    type="warning" density="compact" variant="tonal"
                    class="mt-4 rounded-xl text-caption">
                    الموزّع في بلوم: <strong>{{ totalBloomAssignedCount }}</strong> من أصل <strong>{{ exam.questionsCount }}</strong> سؤال
                  </v-alert>
                </div>

                <!-- Question Types -->
                <div v-show="activeTab === 3">
                  <!-- Unified Flat Official Header (No Card) -->
                  <div class="matrix-subtab-header">
                    <div class="d-flex align-center gap-4 flex-wrap">
                      <div>
                        <div class="d-flex align-center gap-2 flex-wrap">
                          <h4 class="text-subtitle-1 font-weight-black mb-0 text-high-emphasis">الدرجة النهائية وتوزيع أنواع الأسئلة</h4>
                          <v-chip v-if="modelsMode === 'advanced'" size="x-small" color="primary" variant="tonal" label class="font-weight-medium">
                            تخصيص حسب المجموعات
                          </v-chip>
                        </div>
                        <span class="text-caption text-medium-emphasis d-block mt-0.5">
                          إجمالي درجات الامتحان التي يتم احتساب درجات الطلاب بناءً عليها
                        </span>
                      </div>

                      <div style="width: 170px;">
                        <custom-text-field
                          :model-value="exam.totalMarks"
                          type="number"
                          cols="12"
                          class="pa-0"
                          label="الدرجة النهائية"
                          icon="star-outline"
                          suffix="درجة"
                          :hideDetails="true"
                          min="1"
                          max="1000"
                          @update:model-value="(val) => { exam.totalMarks = Number(val) || 0 }"
                          @change="autoBalanceMarks"
                        />
                      </div>
                    </div>

                    <div class="d-flex align-center gap-2 flex-wrap">
                      <div
                        class="hero-total-badge d-flex align-center gap-2 px-3 py-1.5 rounded-lg"
                        :class="currentGroupDistributedMarks === exam.totalMarks ? 'badge-success' : 'badge-warning'"
                      >
                        <div>
                          <div class="text-caption font-weight-bold opacity-80">الدرجات الموزعة</div>
                          <div class="font-weight-black text-subtitle-1 font-mono leading-none">
                            {{ currentGroupDistributedMarks }} / {{ exam.totalMarks }}
                          </div>
                        </div>
                        <v-icon size="20">{{ currentGroupDistributedMarks === exam.totalMarks ? 'mdi-check-decagram' : 'mdi-alert-circle-outline' }}</v-icon>
                      </div>

                      <custom-btn
                        type="show"
                        label="موازنة الدرجات تلقائياً"
                        icon="mdi-calculator-variant"
                        color="primary"
                        variant="tonal"
                        class="font-weight-bold rounded-xl text-none px-4"
                        :click="autoBalanceMarks"
                      />

                      <template v-if="modelsMode === 'advanced'">
                        <custom-btn
                          type="show"
                          label="توزيع متساوٍ للكل"
                          icon="mdi-equal-box"
                          color="primary"
                          variant="tonal"
                          class="font-weight-bold rounded-xl text-none px-4"
                          :click="autoDistributeAllGroupsTypes"
                        />
                        <custom-btn
                          v-if="modelGroups.length > 1"
                          type="show"
                          label="نسخ هذا التوزيع للباقي"
                          icon="mdi-content-copy"
                          color="primary"
                          variant="tonal"
                          class="font-weight-bold rounded-xl text-none px-4"
                          :click="copyCurrentGroupTypesToAll"
                        />
                      </template>
                      <custom-btn
                        v-else
                        type="show"
                        label="توزيع النسب بالتساوي"
                        icon="mdi-scale-balance"
                        color="primary"
                        variant="tonal"
                        class="font-weight-bold rounded-xl text-none px-4"
                        :click="() => autoDistributeCurrentGroupTypes()"
                      />
                    </div>
                  </div>

                  <!-- Advanced Mode: Groups Tabs Selector (Zero Gray) -->
                  <div v-if="modelsMode === 'advanced'" class="model-groups-selector-hub mb-5">
                    <div class="d-flex align-center justify-space-between mb-3 flex-wrap gap-2">
                      <div class="d-flex align-center gap-2">
                        <div class="hub-bullet-dot"></div>
                        <span class="font-weight-black text-subtitle-2 text-high-emphasis">اختر مجموعة النماذج لتخصيص أنواع أسئلتها ودرجاتها:</span>
                        <v-chip size="x-small" color="primary" variant="tonal" label class="font-weight-medium">
                          {{ modelGroups.length }} مجموعات
                        </v-chip>
                      </div>
                      <span class="text-caption text-medium-emphasis d-flex align-center gap-1">
                        <v-icon size="14" color="primary">mdi-gesture-tap</v-icon>
                        انقر على أي مجموعة لتخصيص نسب ودرجات أنواع أسئلتها بشكل مستقل
                      </span>
                    </div>

                    <div class="group-pills-grid">
                      <div
                        v-for="(grp, gIdx) in modelGroups"
                        :key="gIdx"
                        class="group-switch-pill"
                        :class="{ 'is-active': activeTypeGroupIndex === gIdx }"
                        @click="selectTypeGroup(gIdx)"
                      >
                        <div class="d-flex align-center justify-space-between gap-2 mb-1.5">
                          <div class="d-flex align-center gap-2">
                            <v-icon size="20" :color="activeTypeGroupIndex === gIdx ? 'primary' : 'medium-emphasis'">
                              {{ activeTypeGroupIndex === gIdx ? 'mdi-folder-open' : 'mdi-folder-outline' }}
                            </v-icon>
                            <span class="group-pill-title font-weight-black">
                              {{ grp.name || ('المجموعة ' + (gIdx + 1)) }}
                            </span>
                          </div>
                          <v-chip
                            size="x-small"
                            :color="difficultyColor(grp.difficulty_profile)"
                            variant="tonal"
                            label
                            class="font-weight-medium"
                          >
                            {{ difficultyLabel(grp.difficulty_profile) }}
                          </v-chip>
                        </div>

                        <div class="d-flex align-center justify-space-between mt-2 pt-2 border-t-subtle text-caption">
                          <span class="text-medium-emphasis">
                            النماذج: <strong class="text-high-emphasis">{{ getGroupVersionCodes(gIdx) }}</strong>
                            ({{ grp.count || 1 }})
                          </span>
                          <span
                            class="font-weight-black font-mono pill-percentage-badge"
                            :class="getGroupTypesTotal(grp) === 100 ? 'is-complete' : 'is-pending'"
                          >
                            <v-icon size="12" start>{{ getGroupTypesTotal(grp) === 100 ? 'mdi-check' : 'mdi-clock-outline' }}</v-icon>
                            {{ getGroupTypesTotal(grp) }}% أسئلة
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>

                  <!-- Advanced Mode: Prominent Active Group Hero Command Banner -->
                  <div v-if="modelsMode === 'advanced'" class="active-group-hero-banner mb-5">
                    <div class="d-flex align-center justify-space-between flex-wrap gap-4">
                      <div class="d-flex align-center gap-3">
                        <div class="active-group-hero-avatar">
                          <v-icon size="28" color="white">mdi-shape</v-icon>
                        </div>
                        <div>
                          <div class="d-flex align-center gap-2 flex-wrap mb-1">
                            <h4 class="text-subtitle-1 font-weight-black mb-0 text-primary">
                              أنواع أسئلة ودرجات: {{ currentTypeGroup ? (currentTypeGroup.name || ('المجموعة ' + (activeTypeGroupIndex + 1))) : '' }}
                            </h4>
                            <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium">
                              {{ getGroupVersionCodes(activeTypeGroupIndex) }} ({{ currentTypeGroup ? currentTypeGroup.count : 1 }} نماذج)
                            </v-chip>
                            <v-chip size="small" :color="difficultyColor(currentTypeGroup?.difficulty_profile)" variant="tonal" label class="font-weight-medium">
                              {{ difficultyLabel(currentTypeGroup?.difficulty_profile) }}
                            </v-chip>
                          </div>
                          <span class="text-caption text-medium-emphasis d-block">
                            النسب والدرجات المحددة بالأسفل تنطبق حصرياً على نماذج هذه المجموعة
                          </span>
                        </div>
                      </div>

                      <div class="d-flex align-center gap-3 flex-wrap">
                        <div class="hero-total-badge d-flex align-center gap-2 px-3 py-2 rounded-lg"
                          :class="currentGroupTypesTotal === 100 ? 'badge-success' : 'badge-warning'">
                          <div>
                            <div class="text-caption font-weight-bold opacity-80">نسبة الأسئلة</div>
                            <div class="font-weight-black text-h6 font-mono leading-none">
                              {{ currentGroupTypesTotal }}%
                            </div>
                          </div>
                          <v-icon size="24">{{ currentGroupTypesTotal === 100 ? 'mdi-check-decagram' : 'mdi-alert-circle-outline' }}</v-icon>
                        </div>

                        <custom-btn
                          type="show"
                          label="توزيع متساوٍ للأسئلة"
                          icon="mdi-scale-balance"
                          color="primary"
                          variant="tonal"
                          class="font-weight-bold rounded-xl px-4"
                          :click="autoDistributeCurrentGroupTypes"
                        />
                      </div>
                    </div>
                  </div>

                  <!-- Question Types Cards Grid (Modern with Marks & Counts) -->
                  <v-row dense>
                    <v-col
                      v-for="qType in currentActiveTypesList"
                      :key="'type-' + (qType.id || qType.value)"
                      cols="12"
                      md="6"
                    >
                      <div class="modern-type-card mb-3" :class="`border-accent-${qType.color || 'primary'}`">
                        <div class="d-flex justify-space-between align-start mb-3 gap-2">
                          <div class="d-flex align-center gap-3 flex-grow-1">
                            <v-avatar size="40" :color="getTypeAvailable(qType) > 0 ? 'primary' : 'secondary'" variant="tonal" class="rounded-lg flex-shrink-0">
                              <v-icon size="22">{{ qType.icon || 'mdi-help-circle-outline' }}</v-icon>
                            </v-avatar>
                            <div>
                              <div class="d-flex align-center gap-2 flex-wrap mb-0.5">
                                <span class="font-weight-bold text-subtitle-2 text-high-emphasis">{{ qType.name }}</span>
                                <v-chip size="x-small" :color="getTypeAvailable(qType) > 0 ? 'success' : 'secondary'" variant="tonal" label class="font-weight-medium font-mono">
                                  المتاح: {{ getTypeAvailable(qType) }} سؤال
                                </v-chip>
                              </div>
                              <span class="text-caption text-medium-emphasis d-block">
                                <template v-if="getTypeAvailable(qType) === 0">لا توجد أسئلة معتمدة من هذا النوع داخل الوحدات المختارة</template>
                                <template v-else>{{ qType.subtitle || '' }} ({{ qType.percentage || 0 }}%)</template>
                              </span>
                            </div>
                          </div>

                          <!-- Exact Count Stepper (capped by real available balance) -->
                          <div class="d-flex align-center gap-1 unit-stepper-box flex-shrink-0">
                            <v-btn
                              :icon="qType.locked ? 'mdi-lock' : 'mdi-lock-open-variant-outline'"
                              size="x-small"
                              :color="qType.locked ? 'warning' : 'secondary'"
                              variant="text"
                              :title="qType.locked ? 'إلغاء تثبيت العدد' : 'تثبيت هذا العدد عند التوزيع المتساوي'"
                              :disabled="getTypeAvailable(qType) <= 0"
                              @click="qType.locked = !qType.locked"
                            />
                            <v-btn
                              icon="mdi-minus"
                              size="x-small"
                              color="primary"
                              variant="tonal"
                              class="rounded-lg"
                              title="إنقاص سؤال واحد"
                              aria-label="إنقاص سؤال واحد"
                              :disabled="qType.locked || (qType.count || 0) <= 0"
                              @click="adjustTypeCount(qType.id || qType.value, -1)"
                            />
                            <div class="unit-percentage-display font-mono" :class="{ 'is-zero': !(qType.count || 0) }">
                              {{ qType.count ?? 0 }}
                            </div>
                            <v-btn
                              icon="mdi-plus"
                              size="x-small"
                              color="primary"
                              variant="tonal"
                              class="rounded-lg"
                              title="زيادة سؤال واحد"
                              aria-label="زيادة سؤال واحد"
                              :disabled="qType.locked || getTypeAvailable(qType) <= 0 || (qType.count || 0) >= getTypeAvailable(qType) || totalTypesAssignedCount >= Number(exam.questionsCount)"
                              @click="adjustTypeCount(qType.id || qType.value, 1)"
                            />
                          </div>
                        </div>

                        <!-- 📊 Three Metrics Grid: Questions Count × Mark = Total Marks -->
                        <div class="type-metrics-bar d-flex align-center justify-space-between p-2 mb-2 rounded-xl">
                          <!-- Metric 1: Count of Questions -->
                          <div class="type-metric-item text-center flex-1">
                            <div class="text-caption text-medium-emphasis mb-0.5">عدد الأسئلة</div>
                            <div class="font-weight-black text-subtitle-2 font-mono text-high-emphasis">
                              {{ getTypeQuestionsCount(qType) }} سؤال
                            </div>
                          </div>

                          <div class="text-medium-emphasis font-weight-black px-1">×</div>

                          <!-- Metric 2: Mark per Question with Stepper -->
                          <div class="type-metric-item text-center flex-1">
                            <div class="text-caption text-medium-emphasis mb-0.5">درجة السؤال</div>
                            <div class="d-flex align-center justify-center gap-1">
                              <v-btn
                                icon="mdi-minus"
                                size="x-small"
                                color="medium-emphasis"
                                variant="text"
                                title="إنقاص درجة السؤال"
                                aria-label="إنقاص درجة السؤال"
                                :disabled="(qType.mark || 1) <= 0.25"
                                @click="adjustTypeMark(qType.id || qType.value, -0.5)"
                              />
                              <span class="font-weight-black text-subtitle-2 font-mono text-primary px-1">
                                <template v-if="qType.markHighCount > 0">{{ qType.mark }}–{{ qType.markHighValue }} د</template>
                                <template v-else>{{ qType.mark !== undefined ? qType.mark : 1 }} د</template>
                              </span>
                              <v-btn
                                icon="mdi-plus"
                                size="x-small"
                                color="medium-emphasis"
                                variant="text"
                                title="زيادة درجة السؤال"
                                aria-label="زيادة درجة السؤال"
                                @click="adjustTypeMark(qType.id || qType.value, 0.5)"
                              />
                            </div>
                            <div v-if="qType.markHighCount > 0" class="text-caption text-medium-emphasis font-mono">
                              {{ qType.markHighCount }}×{{ qType.markHighValue }} + {{ Math.max(0, getTypeQuestionsCount(qType) - qType.markHighCount) }}×{{ qType.mark }}
                            </div>
                          </div>

                          <div class="text-medium-emphasis font-weight-black px-1">=</div>

                          <!-- Metric 3: Total Marks for this Type -->
                          <div class="type-metric-item text-center flex-1">
                            <div class="text-caption text-medium-emphasis mb-0.5">إجمالي الدرجات</div>
                            <div class="font-weight-black text-subtitle-2 font-mono text-success">
                              {{ getTypeTotalMarks(qType) }} درجة
                            </div>
                          </div>
                        </div>

                        <!-- Exact Count Slider (step=1, capped at available) -->
                        <v-slider
                          :model-value="qType.count ?? 0"
                          :disabled="getTypeAvailable(qType) <= 0"
                          @update:model-value="(val) => updateTypeCount(qType.id || qType.value, val)"
                          :min="0"
                          :max="Math.max(0, Math.min(getTypeAvailable(qType), Number(exam.questionsCount) || 0))"
                          :step="1"
                          color="primary"
                          track-color="rgba(var(--v-theme-primary), 0.12)"
                          hide-details
                          thumb-size="14"
                          track-size="5"
                          class="mt-1"
                        />
                      </div>
                    </v-col>
                  </v-row>

                  <!-- Bottom Combined Status Card (Exact Questions Count & Marks Balance) -->
                  <div
                    class="unit-balance-alert-card mt-4"
                    :class="(totalTypesAssignedCount === Number(exam.questionsCount) && Math.abs(currentGroupDistributedMarks - exam.totalMarks) < 0.001) ? 'is-success' : 'is-warning'"
                  >
                    <div class="d-flex align-center justify-space-between flex-wrap gap-3">
                      <div class="d-flex align-center gap-3">
                        <v-icon size="24" :color="(totalTypesAssignedCount === Number(exam.questionsCount) && Math.abs(currentGroupDistributedMarks - exam.totalMarks) < 0.001) ? 'success' : 'warning'">
                          {{ (totalTypesAssignedCount === Number(exam.questionsCount) && Math.abs(currentGroupDistributedMarks - exam.totalMarks) < 0.001) ? 'mdi-check-circle-outline' : 'mdi-alert-circle-outline' }}
                        </v-icon>
                        <div>
                          <div class="font-weight-bold text-subtitle-2 mb-0.5">
                            <template v-if="totalTypesAssignedCount === Number(exam.questionsCount) && Math.abs(currentGroupDistributedMarks - exam.totalMarks) < 0.001">
                              توزيع الأسئلة والدرجات مكتمل ({{ totalTypesAssignedCount }} سؤال / {{ exam.totalMarks }} درجة)
                            </template>
                            <template v-else>
                              توزيع الأسئلة أو الدرجات يحتاج إلى موازنة
                            </template>
                          </div>
                          <span class="text-caption text-medium-emphasis">
                            <template v-if="totalTypesAssignedCount !== Number(exam.questionsCount)">
                              الأسئلة الموزعة: <strong>{{ totalTypesAssignedCount }}</strong> من أصل <strong>{{ exam.questionsCount }}</strong> سؤال.
                            </template>
                            <template v-if="Math.abs(currentGroupDistributedMarks - exam.totalMarks) >= 0.001">
                              الدرجات الموزعة: <strong>{{ currentGroupDistributedMarks }}</strong> من أصل <strong>{{ exam.totalMarks }}</strong> درجة
                              (الفارق: {{ Math.round(Math.abs(exam.totalMarks - currentGroupDistributedMarks) * 100) / 100 }}).
                            </template>
                          </span>
                        </div>
                      </div>

                      <div class="d-flex align-center gap-2 flex-wrap">
                        <custom-btn
                          type="show"
                          label="توزيع تلقائي حسب المتاح"
                          icon="mdi-scale-balance"
                          color="primary"
                          variant="tonal"
                          v-if="totalTypesAssignedCount !== Number(exam.questionsCount)"
                          class="font-weight-medium rounded-xl text-none px-4"
                          :click="autoDistributeCurrentGroupTypes"
                        />
                        <custom-btn
                          type="show"
                          label="موازنة الدرجات تلقائياً"
                          icon="mdi-calculator-variant"
                          color="primary"
                          variant="tonal"
                          v-if="Math.abs(currentGroupDistributedMarks - exam.totalMarks) >= 0.001"
                          class="font-weight-medium rounded-xl text-none px-4"
                          :click="autoBalanceMarks"
                        />
                      </div>
                    </div>
                  </div>
                </div>

              </div>
            </div>

  </div>
</template>

<script setup>
import { computed } from 'vue'
import { difficultyColor, difficultyLabel } from '../../composables/examHelpers'

const props = defineProps({
  exam: {
    type: Object,
    required: true
  },
  activeTab: {
    type: Number,
    default: 0
  },
  matrixTabItems: {
    type: Array,
    required: true
  },
  blueprint: {
    type: Object,
    required: true
  },
  modelsMode: {
    type: String,
    default: 'uniform'
  },
  modelGroups: {
    type: Array,
    default: () => []
  },
  bloomEnabled: {
    type: Boolean,
    default: false
  },
  theme: {
    type: Object,
    default: () => ({})
  },
  activeUnitGroupIndex: {
    type: Number,
    default: 0
  },
  currentUnitGroup: {
    type: Object,
    default: null
  },
  currentGroupUnitsTotal: {
    type: Number,
    default: 100
  },
  currentActiveUnitsList: {
    type: Array,
    default: () => []
  },
  activeTypeGroupIndex: {
    type: Number,
    default: 0
  },
  currentTypeGroup: {
    type: Object,
    default: null
  },
  currentGroupTypesTotal: {
    type: Number,
    default: 100
  },
  currentGroupDistributedMarks: {
    type: Number,
    default: 100
  },
  currentActiveTypesList: {
    type: Array,
    default: () => []
  },
  totalDifficultyPercentage: {
    type: Number,
    default: 100
  },
  totalBloomPercentage: {
    type: Number,
    default: 100
  },
  hasTermSeparation: {
    type: Function,
    required: true
  },
  isUnitInTerm: {
    type: Function,
    required: true
  },
  selectUnitGroup: {
    type: Function,
    required: true
  },
  selectTypeGroup: {
    type: Function,
    required: true
  },
  getGroupVersionCodes: {
    type: Function,
    required: true
  },
  getGroupTargetNames: {
    type: Function,
    required: true
  },
  getGroupUnitsTotal: {
    type: Function,
    required: true
  },
  getGroupTypesTotal: {
    type: Function,
    required: true
  },
  getUnitLessonsCount: {
    type: Function,
    required: true
  },
  getUnitApprovedQuestionsCount: {
    type: Function,
    required: true
  },
  getUnitRequiredQuestions: {
    type: Function,
    required: true
  },
  getUnitRemainingQuestions: {
    type: Function,
    required: true
  },
  adjustUnitPercentage: {
    type: Function,
    required: true
  },
  updateUnitPercentage: {
    type: Function,
    required: true
  },
  autoDistributeCurrentGroupUnits: {
    type: Function,
    required: true
  },
  autoDistributeAllGroupsUnits: {
    type: Function,
    required: true
  },
  copyCurrentGroupUnitsToAll: {
    type: Function,
    required: true
  },
  adjustTypePercentage: {
    type: Function,
    required: true
  },
  updateTypePercentage: {
    type: Function,
    required: true
  },
  adjustTypeMark: {
    type: Function,
    required: true
  },
  setTotalMarks: {
    type: Function,
    required: true
  },
  autoBalanceMarks: {
    type: Function,
    required: true
  },
  getTypeQuestionsCount: {
    type: Function,
    required: true
  },
  getTypeTotalMarks: {
    type: Function,
    required: true
  },
  autoDistributeCurrentGroupTypes: {
    type: Function,
    required: true
  },
  autoDistributeAllGroupsTypes: {
    type: Function,
    required: true
  },
  copyCurrentGroupTypesToAll: {
    type: Function,
    required: true
  },
  updateDistribution: {
    type: Function,
    required: true
  },
  autoDistribute: {
    type: Function,
    required: true
  },
  openUnitDetails: {
    type: Function,
    required: true
  },
  bankAvailability: {
    type: Object,
    default: null
  },
  getUnitAvailable: {
    type: Function,
    required: true
  },
  getDifficultyAvailable: {
    type: Function,
    required: true
  },
  getBloomAvailable: {
    type: Function,
    required: true
  },
  getTypeAvailable: {
    type: Function,
    required: true
  },
  updateUnitCount: {
    type: Function,
    required: true
  },
  adjustUnitCount: {
    type: Function,
    required: true
  },
  updateDifficultyCount: {
    type: Function,
    required: true
  },
  updateBloomCount: {
    type: Function,
    required: true
  },
  updateTypeCount: {
    type: Function,
    required: true
  },
  adjustTypeCount: {
    type: Function,
    required: true
  },
  liveFeasibilityConflicts: {
    type: Array,
    default: () => []
  },
  relaxDifficulty: {
    type: Boolean,
    default: false
  },
  adjustingBlueprint: {
    type: Boolean,
    default: false
  },
  relaxedDifficultyNotice: {
    type: String,
    default: ''
  }
})

const totalUnitsAssignedCount = computed(() =>
  (props.currentActiveUnitsList || []).reduce((s, u) => s + Math.max(0, Math.round(Number(u?.count) || 0)), 0)
)
const totalDifficultyAssignedCount = computed(() =>
  (props.blueprint?.difficulty || []).reduce((s, d) => s + Math.max(0, Math.round(Number(d?.count) || 0)), 0)
)
const totalBloomAssignedCount = computed(() =>
  (props.blueprint?.bloom || []).reduce((s, b) => s + Math.max(0, Math.round(Number(b?.count) || 0)), 0)
)
const totalTypesAssignedCount = computed(() =>
  (props.currentActiveTypesList || []).reduce((s, t) => s + Math.max(0, Math.round(Number(t?.count) || 0)), 0)
)

defineEmits([
  'update:activeTab',
  'update:bloomEnabled',
  'update:activeUnitGroupIndex',
  'update:activeTypeGroupIndex',
  'update:relaxDifficulty',
  'autoAdjust'
])
</script>

<style scoped>
.conflict-explain-box {
  background: #fffbeb;
  border: 1px solid #f59e0b;
  border-inline-start: 4px solid #b45309;
  border-radius: 12px;
  padding: 12px 16px;
  color: #451a03;
  font-size: 0.84rem;
  line-height: 1.75;
}
.conflict-explain-title { font-weight: 800; color: #92400e; font-size: 0.88rem; }
.conflict-explain-list { margin: 0; }
.conflict-explain-list li { margin-bottom: 4px; font-weight: 500; }
.conflict-explain-hint { color: #78350f; padding-top: 8px; border-top: 1px dashed rgba(180, 83, 9, 0.35); }
:global(.v-theme--dark) .conflict-explain-box { background: rgba(180, 83, 9, 0.16); border-color: #d97706; color: #fef3c7; }
:global(.v-theme--dark) .conflict-explain-title { color: #fcd34d; }
:global(.v-theme--dark) .conflict-explain-hint { color: #fde68a; border-top-color: rgba(251, 191, 36, 0.35); }
</style>
