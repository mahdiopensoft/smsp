<template>
  <div>
    <custom-dialog
      :model-value="modelValue"
      width="980"
      height="82vh"
      title="اللجان الامتحانية"
      :subTitle="center ? `${center.name_ar} (${center.code})` : ''"
      @update:model-value="$emit('update:modelValue', $event)"
    >
      <div v-if="center" class="pa-4 committees-dialog-body">
        <custom-data-table
          ref="committeesTable"
          v-bind="{
            headers: committeeHeaders,
            items: committeesItems,
            getData: getCommitteesData,
            create: openAddCommitteeDialog,
            editItem: openEditCommitteeDialog,
            delItem: 'api/academic/exam-committees/',
          }"
          :customLoading="loadingCommittees"
          :search="true"
          :hasFilter="false"
          :log="false"
          :showSelect="false"
          :hasInfo="false"
          :ExportToExcel="false"
          :delRefresh="true"
        >
          <template v-slot:item-slot="{ item, key }">
            <template v-if="key === 'name'">
              <span class="font-weight-regular">{{ item.name || "-" }}</span>
            </template>
            <template v-else-if="key === 'num_students'">
              <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium">
                {{ item.num_students ?? 0 }}
              </v-chip>
            </template>
          </template>
        </custom-data-table>
      </div>
    </custom-dialog>

    <custom-dialog
      v-model="committeeFormDialog"
      width="480"
      height="auto"
      :title="committeeForm.id ? 'تعديل اللجنة الامتحانية' : 'إضافة لجنة امتحانية'"
      :subTitle="center ? `${center.name_ar} (${center.code})` : ''"
    >
      <v-form ref="committeeFormRef" @submit.prevent="saveCommittee" class="pa-4">
        <v-row dense>
          <v-col cols="12" class="mb-2">
            <v-text-field
              v-model="committeeForm.name"
              label="اسم اللجنة (مثال: لجنة 1) *"
              :maxlength="100"
              :counter="100"
              :rules="[$required, nonBlankRule, $max_length(100)]"
              density="compact"
              variant="outlined"
              hide-details="auto"
              autofocus
            />
          </v-col>
          <v-col cols="12">
            <v-text-field
              v-model.number="committeeForm.num_students"
              label="عدد الطلاب *"
              type="number"
              min="0"
              max="5000"
              step="1"
              :maxlength="4"
              :rules="[numStudentsRule]"
              density="compact"
              variant="outlined"
              hide-details="auto"
            />
          </v-col>
        </v-row>
      </v-form>
      <template #actions>
        <custom-btn
          label="إلغاء"
          variant="outlined"
          color="primary"
          :click="() => (committeeFormDialog = false)"
        />
        <custom-btn
          type="add"
          :label="committeeForm.id ? 'حفظ التعديلات' : 'إضافة اللجنة'"
          color="primary"
          variant="flat"
          :loading="savingSubItem"
          :click="saveCommittee"
        />
      </template>
    </custom-dialog>
  </div>
</template>

<script>
import { nonBlankRule, strictIntRangeRule } from "@/utils/screenFieldLimits";

const numStudentsRule = strictIntRangeRule({ min: 0, max: 5000, required: true });

export default {
  name: "ExamCommitteesDialog",
  props: {
    modelValue: { type: Boolean, default: false },
    center: { type: Object, default: null },
  },
  emits: ["update:modelValue"],
  data() {
    return {
      nonBlankRule,
      numStudentsRule,
      committeesItems: { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } },
      loadingCommittees: false,
      savingSubItem: false,
      committeeFormDialog: false,
      committeeForm: { id: null, name: "", num_students: 25 },
    };
  },
  computed: {
    committeeHeaders() {
      return [
        { title: "اسم اللجنة", key: "name", sortable: true },
        { title: "عدد الطلاب", key: "num_students", align: "center", sortable: true },
      ];
    },
  },
  watch: {
    modelValue(open) {
      if (open && this.center?.id) {
        this.committeesItems = { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } };
        this.getCommitteesData();
      }
    },
  },
  methods: {
    normalizeTablePayload(res) {
      const d = res?.data;
      if (d && Array.isArray(d.results)) {
        return {
          ...d,
          pagination: d.pagination || { count: d.count ?? d.results.length, current_page: 1, num_pages: d.results.length ? 1 : 0 },
        };
      }
      if (d?.data && Array.isArray(d.data.results)) {
        return {
          ...d.data,
          pagination: d.data.pagination || { count: d.data.count ?? d.data.results.length, current_page: 1, num_pages: d.data.results.length ? 1 : 0 },
        };
      }
      const arr = Array.isArray(d) ? d : Array.isArray(d?.data) ? d.data : [];
      return {
        count: arr.length,
        results: arr,
        pagination: { count: arr.length, current_page: 1, num_pages: arr.length ? 1 : 0 },
      };
    },
    async getCommitteesData(params = null) {
      if (!this.center?.id) return;
      this.loadingCommittees = true;
      const queryParams = {
        page: 1,
        page_size: 10,
        hasPagination: true,
        ...(params?.params || params || {}),
        exam_center: this.center.id,
      };
      try {
        const res = await this.$axios.get("api/academic/exam-committees/", { params: queryParams });
        this.committeesItems = this.normalizeTablePayload(res);
      } catch (err) {
        console.error("Failed to load exam committees:", err);
        this.committeesItems = { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } };
      } finally {
        this.loadingCommittees = false;
      }
    },
    openAddCommitteeDialog() {
      this.committeeForm = { id: null, name: "", num_students: 25 };
      this.committeeFormDialog = true;
      this.$nextTick(() => this.$refs.committeeFormRef?.resetValidation?.());
    },
    openEditCommitteeDialog(item) {
      if (!item?.id) return;
      this.committeeForm = {
        id: item.id,
        name: item.name || "",
        num_students: item.num_students ?? 0,
      };
      this.committeeFormDialog = true;
      this.$nextTick(() => this.$refs.committeeFormRef?.resetValidation?.());
    },
    async saveCommittee() {
      if (!this.center?.id) return;
      const validation = await this.$refs.committeeFormRef?.validate?.();
      if (validation && !validation.valid) return;
      this.savingSubItem = true;
      const payload = {
        name: String(this.committeeForm.name || "").trim(),
        num_students: Number(this.committeeForm.num_students ?? 0),
        exam_center: this.center.id,
        academic_year: this.center.academic_year,
      };
      try {
        if (this.committeeForm.id) {
          await this.$axios.patch(`api/academic/exam-committees/${this.committeeForm.id}/`, payload);
        } else {
          await this.$axios.post("api/academic/exam-committees/", payload);
        }
        this.committeeFormDialog = false;
        if (this.$refs.committeesTable?.fetchData) {
          await this.$refs.committeesTable.fetchData();
        } else {
          await this.getCommitteesData();
        }
      } catch (err) {
        const d = err?.response?.data;
        const details = d?.details || d;
        const detailText =
          details && typeof details === "object"
            ? Object.values(details).flat().filter((x) => typeof x === "string").join(" | ")
            : "";
        const msg = detailText || d?.message || "تعذر حفظ بيانات اللجنة";
        this.$alert?.("errorData", { message: msg, title: "خطأ" });
      } finally {
        this.savingSubItem = false;
      }
    },
  },
};
</script>

<style scoped>
.committees-dialog-body :deep(.custom-data-table .v-data-table__th),
.committees-dialog-body :deep(.custom-data-table .v-data-table__th *),
.committees-dialog-body :deep(.custom-data-table tbody td),
.committees-dialog-body :deep(.custom-data-table tbody td span) {
  font-weight: 400 !important;
}
</style>
