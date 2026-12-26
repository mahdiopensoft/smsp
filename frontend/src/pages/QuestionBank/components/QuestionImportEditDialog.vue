<template>
  <custom-dialog
    :modelValue="modelValue"
    @update:modelValue="$emit('update:modelValue', $event)"
    :title="dialogTitle"
    width="820"
    :showClose="true"
  >
    <div v-if="draft" class="d-flex flex-column gap-4 pa-1">
      <v-row dense>
        <v-col cols="12" sm="4">
          <v-select
            v-model="draft.type"
            :items="questionTypes"
            item-title="title"
            item-value="value"
            label="نوع السؤال"
            density="compact"
            variant="outlined"
            hide-details
            @update:model-value="onTypeChange"
          />
        </v-col>
        <v-col cols="6" sm="2">
          <v-text-field
            v-model.number="draft.mark"
            type="number"
            min="0.5"
            step="0.5"
            label="الدرجة"
            density="compact"
            variant="outlined"
            hide-details
          />
        </v-col>
        <v-col cols="6" sm="2">
          <v-text-field
            v-model.number="draft.time"
            type="number"
            min="1"
            label="الزمن (د)"
            density="compact"
            variant="outlined"
            hide-details
          />
        </v-col>
        <v-col cols="6" sm="2">
          <v-select
            v-model="draft.difficulty"
            :items="difficultyOptions"
            label="الصعوبة"
            density="compact"
            variant="outlined"
            hide-details
          />
        </v-col>
        <v-col cols="6" sm="2">
          <v-select
            v-model="draft.bloom"
            :items="bloomOptions"
            label="بلوم"
            density="compact"
            variant="outlined"
            hide-details
          />
        </v-col>
      </v-row>

      <v-textarea
        v-model="draft.text"
        label="نص السؤال *"
        placeholder="اكتب نص السؤال هنا..."
        rows="2"
        auto-grow
        density="compact"
        variant="outlined"
        :maxlength="5000"
        :counter="5000"
        :rules="[$required, $max_length(5000)]"
        hide-details="auto"
      />

      <v-row v-if="needsOptions" dense>
        <v-col cols="12" sm="6">
          <v-text-field v-model="draft.opt1" label="الخيار 1 *" density="compact" variant="outlined" :maxlength="1000" :rules="[$required, $max_length(1000)]" hide-details="auto" />
        </v-col>
        <v-col cols="12" sm="6">
          <v-text-field v-model="draft.opt2" label="الخيار 2 *" density="compact" variant="outlined" :maxlength="1000" :rules="[$required, $max_length(1000)]" hide-details="auto" />
        </v-col>
        <v-col cols="12" sm="6">
          <v-text-field v-model="draft.opt3" label="الخيار 3" density="compact" variant="outlined" :maxlength="1000" :rules="[$max_length(1000)]" hide-details="auto" />
        </v-col>
        <v-col cols="12" sm="6">
          <v-text-field v-model="draft.opt4" label="الخيار 4" density="compact" variant="outlined" :maxlength="1000" :rules="[$max_length(1000)]" hide-details="auto" />
        </v-col>
      </v-row>

      <div>
        <v-select
          v-if="draft.type === 'Single Choice'"
          v-model="draft.answer"
          :items="choiceItems"
          item-title="title"
          item-value="value"
          label="الإجابة الصحيحة *"
          density="compact"
          variant="outlined"
          :rules="[$required]"
          hide-details="auto"
        />
        <v-select
          v-else-if="draft.type === 'Multiple Choice'"
          v-model="draft.multipleAnswers"
          :items="choiceItems"
          item-title="title"
          item-value="value"
          label="الإجابات الصحيحة *"
          multiple
          chips
          closable-chips
          density="compact"
          variant="outlined"
          :rules="[$required]"
          hide-details="auto"
        />
        <v-select
          v-else-if="draft.type === 'True/False'"
          v-model="draft.answer"
          :items="['صح', 'خطأ']"
          label="الإجابة الصحيحة *"
          density="compact"
          variant="outlined"
          :rules="[$required]"
          hide-details="auto"
        />
        <v-textarea
          v-else
          v-model="draft.answer"
          label="الإجابة النموذجية المرجعية *"
          rows="3"
          auto-grow
          density="compact"
          variant="outlined"
          :maxlength="5000"
          :counter="5000"
          :rules="[$required, $max_length(5000)]"
          hide-details="auto"
        />
      </div>

      <v-divider />

      <div class="text-caption font-weight-medium text-medium-emphasis">
        الربط بالمنهج (اختياري إذا تم اختيار درس افتراضي من القائمة الجانبية)
      </div>
      <v-row dense>
        <v-col cols="12" sm="4">
          <v-text-field v-model="draft.unit" label="الوحدة (اختياري)" density="compact" variant="outlined" hide-details />
        </v-col>
        <v-col cols="12" sm="4">
          <v-text-field v-model="draft.lesson" label="الدرس (اختياري)" density="compact" variant="outlined" hide-details />
        </v-col>
        <v-col cols="12" sm="4">
          <v-text-field v-model="draft.objective" label="هدف الدرس (اختياري)" density="compact" variant="outlined" hide-details />
        </v-col>
      </v-row>
    </div>

    <template #actions>
      <custom-btn
        label="إلغاء"
        variant="outlined"
        color="secondary"
        :click="() => $emit('update:modelValue', false)"
      />
      <custom-btn
        type="add"
        label="حفظ التعديلات"
        icon="mdi-content-save-outline"
        color="primary"
        :click="save"
      />
    </template>
  </custom-dialog>
</template>

<script>
export default {
  name: "QuestionImportEditDialog",
  props: {
    modelValue: { type: Boolean, default: false },
    row: { type: Object, default: null },
  },
  emits: ["update:modelValue", "save"],
  data() {
    return {
      draft: null,
      questionTypes: [
        { title: "اختيار واحد", value: "Single Choice" },
        { title: "خيارات متعددة", value: "Multiple Choice" },
        { title: "صح وخطأ", value: "True/False" },
        { title: "مقالي", value: "Essay" },
      ],
      difficultyOptions: ["سهل", "متوسط", "صعب"],
      bloomOptions: ["تذكر", "فهم", "تطبيق", "تحليل", "تقييم", "إبداع"],
    };
  },
  computed: {
    dialogTitle() {
      return this.row?.rowNum ? `تعديل السؤال رقم (${this.row.rowNum})` : "تعديل السؤال";
    },
    needsOptions() {
      return this.draft?.type === "Single Choice" || this.draft?.type === "Multiple Choice";
    },
    choiceItems() {
      if (!this.draft) return [];
      return [1, 2, 3, 4].map((i) => ({
        title: this.draft[`opt${i}`] ? `${i}: ${this.draft[`opt${i}`]}` : `الخيار ${i}`,
        value: String(i),
      }));
    },
  },
  watch: {
    modelValue(open) {
      if (open && this.row) this.initDraft(this.row);
    },
  },
  methods: {
    initDraft(row) {
      let multipleAnswers = [];
      if (row.type === "Multiple Choice" && row.answer) {
        multipleAnswers = String(row.answer).replace(/،/g, ",").split(",").map((p) => p.trim()).filter(Boolean);
      } else if (row.type === "Multiple Choice") {
        multipleAnswers = ["1"];
      }
      this.draft = {
        type: row.type || "Single Choice",
        text: row.text || "",
        opt1: row.opt1 || "",
        opt2: row.opt2 || "",
        opt3: row.opt3 || "",
        opt4: row.opt4 || "",
        answer: row.answer || (row.type === "True/False" ? "صح" : "1"),
        multipleAnswers,
        mark: Number(row.mark) || 1,
        time: Math.max(1, parseInt(row.time, 10) || 1),
        difficulty: row.difficulty || "متوسط",
        bloom: row.bloom || "تطبيق",
        unit: row.unit || "",
        lesson: row.lesson || "",
        objective: row.objective || "",
      };
    },
    onTypeChange(newType) {
      if (!this.draft) return;
      if (newType === "True/False" && !["صح", "خطأ"].includes(this.draft.answer)) {
        this.draft.answer = "صح";
      } else if (newType === "Single Choice") {
        if (this.draft.multipleAnswers?.length) this.draft.answer = this.draft.multipleAnswers[0];
        else if (!["1", "2", "3", "4"].includes(this.draft.answer)) this.draft.answer = "1";
      } else if (newType === "Multiple Choice" && !this.draft.multipleAnswers?.length) {
        this.draft.multipleAnswers = [this.draft.answer || "1"];
      }
    },
    save() {
      if (!this.draft) return;
      this.$emit("save", { ...this.draft });
      this.$emit("update:modelValue", false);
    },
  },
};
</script>
