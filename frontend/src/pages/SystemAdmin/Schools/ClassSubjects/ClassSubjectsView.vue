<template>
  <div class="class-subjects-page">
    <!-- Filters Bar (المراحل الدراسية ومسارات الصفوف) -->
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6 shadow-sm">
      <v-row dense class="align-center">
        <!-- Educational Stage Filter (المرحلة الدراسية) -->
        <auto-list
          v-model="filterStage"
          name="ClassPhase"
          placeholder="المرحلة الدراسية"
          cols="3"
          :add="false"
          @update:model-value="onStageChange"
        />

        <!-- ClassTrack Filter (الصف والمسار) -->
        <auto-list
          v-model="filterClassTrack"
          name="ClassTrackByStage"
          :param="filterStage"
          placeholder="مسارات الصفوف الدراسية"
          cols="3"
          :add="false"
          :disabled="!filterStage"
        />

        <!-- Filter Actions (تصفية + تفريغ) -->
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold flex-grow-1 mb-6"
            :loading="loading"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold flex-grow-1 mb-6"
            :disabled="loading || saving"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- Empty State when no ClassTrack is selected -->
    <v-card
      v-if="!appliedClassTrack"
      class="main-card border-0 pa-12 text-center rounded-2xl shadow-sm d-flex flex-column align-center justify-center"
      min-height="350"
    >
      <v-icon size="64" color="primary" class="mb-4">mdi-school-outline</v-icon>
      <h3 class="text-h6 font-weight-bold mb-2">يرجى تحديد مسار الصف</h3>
      <p class="text-medium-emphasis text-body-2" style="max-width: 450px;">
        اختر المرحلة الدراسية ثم مسار الصف، وبعدها اضغط على زر «تصفية» لعرض مصفوفة المواد وإسنادها وضبط درجاتها مباشرة.
      </p>
    </v-card>

    <!-- Main Data Table Using custom-data-table-with-save Component -->
    <div v-else class="table-container">
      <custom-data-table-with-save
        ref="tableWithSave"
        v-bind="{
          headers: headers,
          getData: loadMatrixData,
          items: items,
          top: false,
          itemValue: 'school_subject_id',
        }"
        :showIndex="true"
        :canAdd="false"
        :customLoading="loading || saving"
        :click="saveData"
        @vue:mounted="tableMounted = true"
        @vue:unmounted="tableMounted = false"
      >
        <template v-slot:action>
          <div class="d-flex align-center flex-wrap gap-2">
            <v-chip size="small" color="primary" variant="tonal" class="font-weight-medium">
              إجمالي المواد: {{ items.length }}
            </v-chip>
            <v-chip size="small" color="success" variant="tonal" class="font-weight-medium">
              المسندة: {{ assignedCount }}
            </v-chip>
            <template v-if="isTableEditing">
              <v-autocomplete
                v-model="defaultMarksSystem"
                :items="marksSystems"
                item-title="display_name"
                item-value="id"
                label="نظام الدرجات الافتراضي"
                prepend-inner-icon="mdi-chart-box-outline"
                density="compact"
                variant="outlined"
                hide-details
                clearable
                :disabled="loading || saving || items.length === 0"
                class="default-ms-select"
              />
              <custom-btn
                type="done"
                label="تطبيق على المحدد"
                :disabled="!defaultMarksSystem || assignedCount === 0 || saving"
                :click="applyDefaultMarksSystem"
              />
            </template>
          </div>
        </template>

        <!-- Lightweight custom cell rendering: instant view mode + fast inline edit mode -->
        <template #item="{ item, key }">
          <!-- إسناد -->
          <template v-if="key === 'is_assigned'">
            <div class="d-flex justify-center">
              <v-checkbox-btn
                v-if="isTableEditing"
                v-model="item.is_assigned"
                color="primary"
                density="compact"
                hide-details
                @update:model-value="onAssignedChange(item)"
              />
              <v-icon
                v-else
                :icon="item.is_assigned ? 'mdi-check-circle' : 'mdi-checkbox-blank-circle-outline'"
                :color="item.is_assigned ? 'primary' : 'grey-lighten-1'"
                size="20"
              />
            </div>
          </template>

          <!-- المادة -->
          <template v-else-if="key === 'subject_name'">
            <span class="font-weight-medium text-body-2">{{ item.subject_name }}</span>
          </template>

          <!-- نظام الدرجات المدرسي -->
          <template v-else-if="key === 'marks_system_id'">
            <v-autocomplete
              v-if="isTableEditing"
              v-model="item.marks_system_id"
              :items="marksSystems"
              item-title="display_name"
              item-value="id"
              density="compact"
              variant="outlined"
              hide-details
              clearable
              placeholder="اختر نظام الدرجات"
              class="matrix-select my-1"
              :menu-props="{ zIndex: 10050 }"
              @update:model-value="onMarksSystemChange(item)"
            />
            <span v-else class="text-body-2">
              {{ getMarksSystemName(item.marks_system_id) }}
            </span>
          </template>

          <!-- الحقول الرقمية: درجة الرسوب / أعلى درجة / وزن الرأفة -->
          <template
            v-else-if="
              key === 'min_score' ||
              key === 'max_score' ||
              key === 'priority_weight'
            "
          >
            <v-text-field
              v-if="isTableEditing"
              v-model.number="item[key]"
              type="number"
              :min="key === 'min_score' ? 0 : 1"
              :max="key === 'priority_weight' ? 100 : 500"
              step="1"
              density="compact"
              variant="outlined"
              hide-details="auto"
              :rules="getNumericRules(key, item)"
              class="matrix-num-input my-1"
            />
            <span v-else class="text-body-2">
              {{ item[key] !== null && item[key] !== undefined && item[key] !== "" ? item[key] : "—" }}
            </span>
          </template>

          <!-- الحقول المنطقية -->
          <template
            v-else-if="
              key === 'added_to_total' ||
              key === 'optional' ||
              key === 'is_core_subject' ||
              key === 'requires_double_entry'
            "
          >
            <div class="d-flex justify-center">
              <v-checkbox-btn
                v-if="isTableEditing"
                v-model="item[key]"
                color="primary"
                density="compact"
                hide-details
              />
              <v-icon
                v-else
                :icon="item[key] ? 'mdi-check' : 'mdi-minus'"
                :color="item[key] ? 'success' : 'grey'"
                size="18"
              />
            </div>
          </template>

          <!-- مفعل -->
          <template v-else-if="key === 'is_active'">
            <div class="d-flex justify-center">
              <v-checkbox-btn v-if="isTableEditing" v-model="item.is_active" color="success" density="compact" hide-details />
              <v-chip v-else size="x-small" :color="item.is_active ? 'success' : 'error'" variant="tonal" class="font-weight-medium">
                {{ item.is_active ? "مفعل" : "غير مفعل" }}
              </v-chip>
            </div>
          </template>

          <!-- ملاحظة -->
          <template v-else-if="key === 'note'">
            <v-text-field
              v-if="isTableEditing"
              v-model="item.note"
              maxlength="250"
              density="compact"
              variant="outlined"
              hide-details
              placeholder="ملاحظة..."
              class="matrix-note-input my-1"
            />
            <span v-else class="text-caption text-medium-emphasis">
              {{ item.note || "—" }}
            </span>
          </template>

          <!-- افتراضي لأي عمود إضافي -->
          <template v-else>
            <span>{{ item[key] ?? "—" }}</span>
          </template>
        </template>
      </custom-data-table-with-save>
    </div>
  </div>
</template>

<script>
import { strictIntRangeRule } from "@/utils/screenFieldLimits";

const MIN_SCORE_RULE = strictIntRangeRule({ min: 0, max: 500 });
const MAX_SCORE_RULE = strictIntRangeRule({ min: 1, max: 500 });
const WEIGHT_RULE = strictIntRangeRule({ min: 1, max: 100 });

export default {
  name: "ClassSubjectsView",
  data() {
    return {
      filterStage: null,
      filterClassTrack: null,
      appliedClassTrack: null,
      loading: false,
      saving: false,
      tableMounted: false,
      items: [],
      marksSystems: [],
      defaultMarksSystem: null,
      url: "api/academic/class-subjects/",
    };
  },
  computed: {
    headers() {
      return [
        this.isTableEditing
          ? { title: "إسناد", key: "is_assigned", width: "56", align: "center", type: { name: "check" }, check: false }
          : { title: "إسناد", key: "is_assigned", width: "75", align: "center" },
        { title: "المادة", key: "subject_name", width: "170" },
        { title: "نظام الدرجات", key: "marks_system_id", width: "225" },
        { title: "درجة الرسوب", key: "min_score", width: "150", align: "center" },
        { title: "أعلى درجة", key: "max_score", width: "140", align: "center" },
        { title: "تضاف للمجموع؟", key: "added_to_total", width: "115", align: "center" },
        { title: "اختياري", key: "optional", width: "85", align: "center" },
        { title: "رسوب كلي", key: "is_core_subject", width: "90", align: "center" },
        { title: "وزن الرأفة", key: "priority_weight", width: "120", align: "center" },
        { title: "إدخال مزدوج", key: "requires_double_entry", width: "105", align: "center" },
        { title: "مفعل", key: "is_active", width: "85", align: "center" },
        { title: "ملاحظة", key: "note", width: "180" },
      ];
    },
    isTableEditing() {
      return Boolean(this.tableMounted && this.$refs.tableWithSave?.isEditing);
    },
    assignedCount() {
      return this.items.filter((i) => i.is_assigned).length;
    },
    marksSystemMap() {
      const map = {};
      for (const m of this.marksSystems) {
        if (m && m.id != null) map[m.id] = m;
      }
      return map;
    },
  },
  watch: {
    filterClassTrack(val, oldVal) {
      if (val !== oldVal) {
        this.appliedClassTrack = null;
        this.items = [];
      }
    },
    assignedCount(newVal, oldVal) {
      if (this.isTableEditing && newVal > oldVal) {
        this.items.forEach((item) => {
          if (item.is_assigned) this.onAssignedChange(item);
        });
      }
    },
  },
  async created() {
    await this.fetchMarksSystems();
  },
  methods: {
    getNumericRules(key, item) {
      if (!item.is_assigned) return [];
      if (key === "min_score") {
        return [
          MIN_SCORE_RULE,
          (v) => (v === null || v === "" || item.max_score == null || item.max_score === "" || Number(v) < Number(item.max_score)) || "يجب أن تقل عن أعلى درجة",
        ];
      }
      if (key === "max_score") {
        return [
          MAX_SCORE_RULE,
          (v) => (v === null || v === "" || item.min_score == null || item.min_score === "" || Number(v) > Number(item.min_score)) || "يجب أن تفوق درجة الرسوب",
        ];
      }
      return [WEIGHT_RULE];
    },
    getMarksSystemName(id) {
      if (id == null || id === "") return "—";
      const sys = this.marksSystemMap[id];
      return sys ? sys.display_name || sys.name || "—" : "—";
    },
    onAssignedChange(item) {
      if (item.is_assigned) {
        if (!item.marks_system_id && this.marksSystems.length > 0) {
          const picked = (this.defaultMarksSystem && this.marksSystemMap[this.defaultMarksSystem]) || this.marksSystems[0];
          item.marks_system_id = picked.id;
          if (picked.min_grade != null) item.min_score = picked.min_grade;
          if (picked.max_grade != null) item.max_score = picked.max_grade;
        }
        if (item.is_active == null) item.is_active = true;
        if (item.added_to_total == null) item.added_to_total = true;
        if (item.optional == null) item.optional = false;
        if (item.is_core_subject == null) item.is_core_subject = false;
        if (item.priority_weight == null) item.priority_weight = 1;
      }
    },
    onMarksSystemChange(item) {
      const sys = this.marksSystemMap[item.marks_system_id];
      if (sys) {
        if (sys.min_grade != null) item.min_score = sys.min_grade;
        if (sys.max_grade != null) item.max_score = sys.max_grade;
      }
    },
    applyDefaultMarksSystem() {
      const sys = this.marksSystemMap[this.defaultMarksSystem];
      if (!sys) return;
      let count = 0;
      this.items.forEach((item) => {
        if (item.is_assigned) {
          item.marks_system_id = sys.id;
          if (sys.min_grade != null) item.min_score = sys.min_grade;
          if (sys.max_grade != null) item.max_score = sys.max_grade;
          count += 1;
        }
      });
      if (this.$alert) {
        this.$alert("success", { message: `تم تطبيق نظام «${sys.name}» على (${count}) مادة محددة.` });
      }
    },

    onStageChange() {
      this.filterClassTrack = null;
      this.appliedClassTrack = null;
      this.items = [];
    },

    async applyFilters() {
      if (!this.filterClassTrack) {
        this.appliedClassTrack = null;
        this.items = [];
        if (this.$snack) {
          this.$snack("error", { message: "يرجى اختيار المرحلة الدراسية ومسار الصف أولاً" });
        }
        return;
      }
      if (this.$refs.tableWithSave) {
        this.$refs.tableWithSave.isEditing = false;
      }
      this.appliedClassTrack = this.filterClassTrack;
      await this.loadMatrixData();
    },

    resetFilters() {
      this.filterStage = null;
      this.filterClassTrack = null;
      this.appliedClassTrack = null;
      this.items = [];
    },

    normalizeMarksSystems(list) {
      return (Array.isArray(list) ? list : []).map((m) => ({
        ...m,
        name: m.name || m.name_ar || "",
        display_name: m.display_name || `${m.name || m.name_ar || ""} (${m.min_grade ?? 49}/${m.max_grade ?? 100})`,
      }));
    },
    async fetchMarksSystems() {
      try {
        const res = await this.$axios.get("api/academic/school-marks-systems/?hasPagination=false&is_active=true");
        const raw = res.data?.data ?? res.data?.results ?? res.data ?? [];
        this.marksSystems = this.normalizeMarksSystems(raw);
      } catch (e) {
        console.warn("Could not fetch school marks systems:", e);
        this.marksSystems = [];
      }
    },

    async loadMatrixData() {
      if (!this.appliedClassTrack) return;
      this.loading = true;
      try {
        const res = await this.$axios.get(`${this.url}matrix/`, {
          params: { class_track_id: this.appliedClassTrack },
        });
        if (res.data?.success && Array.isArray(res.data?.data)) {
          this.items = res.data.data;
        } else {
          await this.loadFallbackData();
        }
      } catch (err) {
        console.warn("Matrix endpoint unavailable, executing fallback:", err);
        await this.loadFallbackData();
      } finally {
        this.loading = false;
      }
    },

    async loadFallbackData() {
      try {
        const [subRes, csRes] = await Promise.all([
          this.$axios
            .get("api/academic/school-subjects/?hasPagination=false&is_active=true")
            .catch(() =>
              this.$axios.get("api/academic/subjects/?hasPagination=false&is_active=true")
            ),
          this.$axios.get(
            `${this.url}?class_track=${this.appliedClassTrack}&hasPagination=false`
          ),
        ]);

        const rawSubs = subRes.data?.data ?? subRes.data?.results ?? subRes.data ?? [];
        const subjects = Array.isArray(rawSubs) ? rawSubs : [];

        const rawCs = csRes.data?.data ?? csRes.data?.results ?? csRes.data ?? [];
        const assigned = Array.isArray(rawCs) ? rawCs : [];

        const assignedMap = {};
        assigned.forEach((cs) => {
          if (cs.school_subject) assignedMap[cs.school_subject] = cs;
          else if (cs.subject) assignedMap[cs.subject] = cs;
        });

        this.items = subjects.map((s) => {
          const cs = assignedMap[s.id];
          return {
            id: cs?.id || null,
            school_subject_id: s.id,
            subject_id: cs?.subject || s.id,
            subject_name: s.name_ar,
            is_assigned: !!cs,
            marks_system_id: cs?.marks_system ?? null,
            grading_system_id: cs?.grading_system ?? null,
            min_score: cs?.min_score ?? null,
            max_score: cs?.max_score ?? null,
            added_to_total: cs?.added_to_total ?? true,
            optional: cs?.optional ?? false,
            is_core_subject: cs?.is_core_subject ?? false,
            priority_weight: cs?.priority_weight ?? 1,
            requires_double_entry: cs?.requires_double_entry ?? null,
            is_active: cs?.is_active ?? true,
            note: cs?.note || "",
          };
        });
      } catch (error) {
        console.error("Error loading fallback data:", error);
        this.items = [];
      }
    },

    async saveData() {
      if (!this.appliedClassTrack) return;
      this.saving = true;
      try {
        const payload = {
          class_track_id: this.appliedClassTrack,
          items: this.items,
        };

        const res = await this.$axios.post(`${this.url}bulk-save/`, payload);
        const msg = res.data?.message || "تم حفظ مواد مسار الصف بنجاح";
        if (this.$snack) this.$snack("add", { message: msg });
        else if (this.$alert) this.$alert("success", { message: msg });
        await this.loadMatrixData();
        return res;
      } catch (err) {
        console.error("Error saving class subjects:", err);
        const errMsg = err?.response?.data?.message || "حدث خطأ أثناء حفظ مواد مسار الصف";
        if (this.$snack) this.$snack("error", { message: errMsg });
        else if (this.$alert) this.$alert("errorData", { message: errMsg });
        throw err;
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style scoped>
.class-subjects-page { font-family: inherit; }
.table-container { width: 100%; }
.table-container :deep(thead th), .table-container :deep(thead th span) { font-weight: 400 !important; }
.table-container :deep(thead th .v-checkbox .v-label) { display: none !important; }
.table-container :deep(thead th .v-checkbox .v-selection-control) { justify-content: center; min-height: auto; }
.default-ms-select { min-width: 240px; max-width: 290px; }
.matrix-select { min-width: 210px; }
.matrix-num-input { min-width: 115px; max-width: 150px; width: 100%; margin-inline: auto; }
.matrix-num-input :deep(.v-input__details) { padding-inline: 2px; padding-top: 4px; min-height: auto; overflow: visible !important; }
.matrix-num-input :deep(.v-messages), .matrix-num-input :deep(.v-messages__message) { white-space: normal !important; overflow: visible !important; text-overflow: unset !important; word-break: break-word; line-height: 1.35; text-align: center; }
.table-container :deep(tbody td:has(.matrix-num-input)) { white-space: normal !important; overflow: visible !important; vertical-align: top; padding-top: 8px; padding-bottom: 8px; }
.matrix-note-input { min-width: 150px; }
</style>
