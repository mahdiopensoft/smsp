<template>
  <div class="sync-log-view">
    <VForm ref="filterForm" class="no_print mb-4">
      <filter-fields :label="$t('sync_log_filters.title')">
        <template #fields>
          <v-col cols="12" md="3">
            <v-autocomplete
              v-model="filter.subject"
              :items="screenOptions"
              item-title="title"
              item-value="value"
              :label="$t('sync_log_filters.screen_subject')"
              prepend-inner-icon="mdi-monitor-dashboard"
              density="compact"
              variant="outlined"
              clearable
              hide-details="auto"
              :loading="loadingScreens"
            />
          </v-col>

          <v-col cols="12" md="2">
            <v-select
              v-model="filter.status"
              :items="statusOptions"
              item-title="title"
              item-value="value"
              :label="$t('sync_log_filters.status')"
              prepend-inner-icon="mdi-list-status"
              density="compact"
              variant="outlined"
              clearable
              hide-details="auto"
            />
          </v-col>

          <custom-date
            v-model="filter.date_from"
            :cols="3"
            initialType="DD"
            :returnGregorian="true"
            :label="$t('sync_log_filters.date_from')"
          />

          <custom-date
            v-model="filter.date_to"
            :cols="3"
            initialType="DD"
            :returnGregorian="true"
            :label="$t('sync_log_filters.date_to')"
            :rules="[validateDateRange]"
          />

          <v-col cols="12" md="auto" class="d-flex align-center gap-2">
            <custom-btn
              type="filter" label="فلترة"
              :height="40"
              :click="applyFilters"
              class="mb-4"
            />
            <v-btn
              v-if="hasActiveInlineFilters"
              variant="tonal"
              color="error"
              height="40"
              class="mb-4"
              :aria-label="$t('sync_log_filters.clear')"
              @click="resetFilters"
            >
              <v-icon icon="mdi-filter-off-outline" start size="18" />
              {{ $t("sync_log_filters.clear") }}
            </v-btn>
          </v-col>
        </template>
      </filter-fields>
    </VForm>

    <v-alert
      v-if="routeScreenName"
      type="info"
      variant="tonal"
      density="compact"
      closable
      class="mb-3 rounded-lg"
      @click:close="clearScreenQuery"
    >
      <span class="text-body-2">
        {{ $t("sync_log_filters.filtered_by_screen") }}
        <strong>{{ routeScreenName }}</strong>
        <span v-if="filter.subject" class="ms-1 opacity-70">({{ filter.subject }})</span>
      </span>
    </v-alert>

    <custom-data-table
      ref="syncLogTable"
      v-bind="{
        items,
        getData,
        headers,
        customLoading: loading,
        actions: true,
        create: false,
        editItem: false,
        delItem: false,
        restore: false,
        log: false,
      }"
    >
      <template v-slot:item-slot="{ item, key, index }">
        <span v-if="key === 'numbering'">{{ index + 1 }}</span>

        <v-chip
          v-else-if="key === 'status'"
          size="x-small"
          variant="tonal"
          :color="getStatusColor(item.status)"
        >
          {{ getStatusLabel(item.status) }}
        </v-chip>

        <v-chip
          v-else-if="key === 'direction'"
          size="x-small"
          variant="tonal"
          :color="item.direction === 1 ? 'secondary' : 'primary'"
        >
          {{ getDirectionLabel(item.direction) }}
        </v-chip>

        <span v-else-if="key === 'operation'">
          {{ getOperationLabel(item.operation) }}
        </span>

        <span
          v-else-if="
            key === 'started_at' ||
            key === 'completed_at' ||
            key === 'request_timestamp'
          "
          dir="ltr"
          class="text-caption"
        >
          {{ formatDateTime(item[key]) }}
        </span>

        <span v-else-if="key === 'duration_ms'">
          {{ formatDuration(item.duration_ms) }}
        </span>

        <span
          v-else-if="
            key === 'error_traceback' ||
            key === 'request_summary' ||
            key === 'response_summary' ||
            key === 'metadata'
          "
          dir="ltr"
          class="log-json-preview text-caption"
          :title="formatJsonPreview(item[key], 600)"
        >
          {{ formatJsonPreview(item[key], 90) }}
        </span>

        <span v-else>
          {{ item[key] ?? "—" }}
        </span>
      </template>
    </custom-data-table>
  </div>
</template>

<script>
const SUPERVISOR_ONLY_FIELDS = new Set([
  "error_traceback",
  "request_summary",
  "response_summary",
  "metadata",
  "auth_method",
  "failed_records",
]);

export default {
  data() {
    return {
      data: {},
      items: {
        results: [],
        pagination: {
          count: 0,
          current_page: 1,
          num_pages: 0,
        },
      },
      drawer: false,
      loading: false,
      loadingScreens: false,
      screensList: [],
      routeScreenName: "",
      url: "sync/logs/",
      filter: {
        subject: null,
        status: null,
        date_from: null,
        date_to: null,
      },
    };
  },
  computed: {
    isSupervisor() {
      return (
        this.$state?.is_super_user === true ||
        this.$state?.is_super_user === "true"
      );
    },
    statusOptions() {
      return [
        { value: 1, title: this.$t("sync_log_filters.status_pending") },
        { value: 2, title: this.$t("sync_log_filters.status_success") },
        { value: 3, title: this.$t("sync_log_filters.status_partial") },
        { value: 4, title: this.$t("sync_log_filters.status_error") },
      ];
    },
    screenOptions() {
      const seen = new Set();
      const opts = [];
      for (const s of this.screensList || []) {
        const subject =
          s?.settings?.subject ||
          (s?.main_model ? String(s.main_model).split(".").pop() : "") ||
          s?.screen ||
          "";
        if (!subject || seen.has(subject)) continue;
        seen.add(subject);
        opts.push({
          title: s?.screen ? `${s.screen} (${subject})` : subject,
          value: subject,
        });
      }
      if (this.filter.subject && !seen.has(this.filter.subject)) {
        opts.unshift({
          title: this.routeScreenName
            ? `${this.routeScreenName} (${this.filter.subject})`
            : this.filter.subject,
          value: this.filter.subject,
        });
      }
      return opts;
    },
    hasActiveInlineFilters() {
      return Boolean(
        this.filter.subject ||
          this.filter.status ||
          this.filter.date_from ||
          this.filter.date_to
      );
    },
    headers() {
      const base = [
        { title: this.$t("system_id"), key: "system_id" },
        { title: this.$t("direction"), key: "direction" },
        { title: this.$t("operation"), key: "operation" },
        { title: this.$t("subject"), key: "subject" },
        { title: this.$t("status"), key: "status", show: true },
        { title: this.$t("started_at"), key: "started_at", show: true },
        { title: this.$t("completed_at"), key: "completed_at", show: false },
        { title: this.$t("duration_ms"), key: "duration_ms", show: true },
        { title: this.$t("records_total"), key: "records_total" },
        { title: this.$t("records_created"), key: "records_created" },
        { title: this.$t("records_updated"), key: "records_updated" },
        { title: this.$t("records_failed"), key: "records_failed" },
        { title: this.$t("error_message"), key: "error_message" },
      ];

      if (this.isSupervisor) {
        base.push(
          { title: this.$t("error_traceback"), key: "error_traceback", show: false },
          { title: this.$t("request_summary"), key: "request_summary", show: false },
          { title: this.$t("response_summary"), key: "response_summary", show: false },
          { title: this.$t("metadata"), key: "metadata", show: false },
          { title: this.$t("auth_method"), key: "auth_method", show: false }
        );
      }

      base.push({
        title: this.$t("request_timestamp"),
        key: "request_timestamp",
        show: false,
      });

      return base;
    },
  },
  watch: {
    "$route.query": {
      handler(q) {
        this.syncFromRouteQuery(q);
        this.$refs.syncLogTable?.fetchData?.();
      },
    },
  },
  created() {
    this.syncFromRouteQuery(this.$route?.query);
    this.loadScreensList();
  },
  methods: {
    syncFromRouteQuery(q) {
      if (!q) return;
      if (q.subject) {
        this.filter.subject = String(q.subject);
      }
      if (q.status != null && q.status !== "") {
        const parsed = Number(q.status);
        this.filter.status = Number.isNaN(parsed) ? null : parsed;
      }
      if (q.date_from) this.filter.date_from = String(q.date_from);
      if (q.date_to) this.filter.date_to = String(q.date_to);
      this.routeScreenName = q.screen_name ? String(q.screen_name) : "";
    },
    async loadScreensList() {
      try {
        this.loadingScreens = true;
        const res = await this.$axios("sync/screens/all/", { skipInterceptor: true });
        const list = res?.data?.data;
        if (Array.isArray(list)) {
          this.screensList = list;
        }
      } catch (_e) {
        this.screensList = [];
      } finally {
        this.loadingScreens = false;
      }
    },
    toIsoDate(val) {
      if (!val) return undefined;
      const str = String(val).trim();
      if (!str) return undefined;
      const yearPart = parseInt(str.split("-")[0], 10);
      if (yearPart >= 1300 && yearPart <= 1550) {
        const hijriParsed = this.$moment(str, "iYYYY-iMM-iDD", true);
        if (hijriParsed.isValid()) return hijriParsed.locale("en").format("YYYY-MM-DD");
      }
      const parsed = this.$moment(
        str,
        ["YYYY-MM-DD", "DD-MM-YYYY", this.$moment.ISO_8601],
        true
      );
      return parsed.isValid() ? parsed.locale("en").format("YYYY-MM-DD") : str;
    },
    validateDateRange(val) {
      if (!val || !this.filter.date_from) return true;
      const start = this.toIsoDate(this.filter.date_from);
      const end = this.toIsoDate(val);
      if (!start || !end) return true;
      return end >= start || this.$t("sync_log_filters.date_range_error");
    },
    buildInlineFilters() {
      const filters = [];
      if (this.filter.subject) {
        filters.push({
          field: "subject",
          operation: "icontains",
          value: String(this.filter.subject).trim(),
        });
      }
      if (this.filter.status != null && this.filter.status !== "") {
        filters.push({
          field: "status",
          operation: "exact",
          value: Number(this.filter.status),
        });
      }
      const fromIso = this.toIsoDate(this.filter.date_from);
      if (fromIso) {
        filters.push({
          field: "started_at",
          operation: "gte",
          value: `${fromIso}T00:00:00`,
        });
      }
      const toIso = this.toIsoDate(this.filter.date_to);
      if (toIso) {
        filters.push({
          field: "started_at",
          operation: "lte",
          value: `${toIso}T23:59:59`,
        });
      }
      return filters;
    },
    sanitizeLogRows(payload) {
      if (this.isSupervisor || !payload) return payload;
      const stripRow = (row) => {
        if (!row || typeof row !== "object") return row;
        const clean = { ...row };
        for (const field of SUPERVISOR_ONLY_FIELDS) {
          delete clean[field];
        }
        return clean;
      };
      if (Array.isArray(payload)) return payload.map(stripRow);
      if (Array.isArray(payload.results)) {
        return { ...payload, results: payload.results.map(stripRow) };
      }
      return payload;
    },
    async getData(params = this.$params) {
      try {
        this.loading = true;
        const baseParams = { ...(params?.params || {}) };
        const inlineFilters = this.buildInlineFilters();
        const tableFilters = Array.isArray(baseParams.filters)
          ? baseParams.filters
          : [];
        const combinedFilters = [...inlineFilters, ...tableFilters];

        if (combinedFilters.length > 0) {
          baseParams.filters = combinedFilters;
          baseParams.hasPagination = true;
        } else {
          delete baseParams.filters;
        }

        const response = await this.$axios(this.url, { params: baseParams });
        const payload = response?.data?.data ?? response?.data;
        this.items = this.sanitizeLogRows(payload) || {
          results: [],
          pagination: { count: 0, current_page: 1, num_pages: 0 },
        };
        return response;
      } finally {
        this.loading = false;
      }
    },
    async applyFilters() {
      const valid = await this.$validate(this.$refs.filterForm);
      if (!valid) return;
      if (this.$refs.syncLogTable?.params) {
        this.$refs.syncLogTable.params.page = 1;
      }
      await this.$refs.syncLogTable?.fetchData();
    },
    async resetFilters() {
      this.filter = {
        subject: null,
        status: null,
        date_from: null,
        date_to: null,
      };
      this.routeScreenName = "";
      if (this.$refs.syncLogTable?.params) {
        this.$refs.syncLogTable.params.page = 1;
      }
      await this.$refs.syncLogTable?.fetchData();
    },
    clearScreenQuery() {
      this.filter.subject = null;
      this.routeScreenName = "";
      this.$refs.syncLogTable?.fetchData();
    },
    getStatusColor(status) {
      if (status === 2) return "teal";
      if (status === 3) return "amber-darken-2";
      if (status === 4) return "error";
      return "info";
    },
    getStatusLabel(status) {
      const map = {
        1: this.$t("sync_log_filters.status_pending"),
        2: this.$t("sync_log_filters.status_success"),
        3: this.$t("sync_log_filters.status_partial"),
        4: this.$t("sync_log_filters.status_error"),
      };
      return map[status] || String(status ?? "—");
    },
    getDirectionLabel(direction) {
      if (direction === 1) return "سحب";
      if (direction === 2) return this.$t("upload");
      return String(direction ?? "—");
    },
    getOperationLabel(op) {
      const map = {
        1: "سحب",
        2: this.$t("upload"),
        3: this.$t("uploadAll"),
        4: "استيراد",
        5: "تصدير",
      };
      return map[op] || String(op ?? "—");
    },
    formatDateTime(val) {
      if (!val) return "—";
      const parsed = this.$moment(val);
      return parsed.isValid()
        ? parsed.locale("en").format("YYYY-MM-DD HH:mm:ss")
        : String(val);
    },
    formatDuration(ms) {
      if (ms == null) return "—";
      const n = Number(ms);
      if (Number.isNaN(n)) return String(ms);
      if (n >= 1000) return `${(n / 1000).toFixed(2)} s`;
      return `${n} ms`;
    },
    formatJsonPreview(val, maxLen = 90) {
      if (val == null || val === "") return "—";
      const str = typeof val === "string" ? val : JSON.stringify(val);
      return str.length > maxLen ? `${str.slice(0, maxLen)}…` : str;
    },
  },
};
</script>

<style scoped>
.sync-log-view .log-json-preview {
  display: inline-block;
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--font-family-sans, "Tajawal", sans-serif);
}

.sync-log-view .gap-2 {
  gap: 0.5rem;
}
</style>
