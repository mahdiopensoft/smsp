<template>
  <div class="pa-2">
    <!-- Header & Connection Card -->
    <v-card class="main-card border-0 pa-5 rounded-2xl mb-5" elevation="0">
      <div class="d-flex flex-wrap align-center justify-space-between gap-3 mb-4">
        <div class="d-flex align-center gap-3">
          <v-avatar color="primary" variant="tonal" size="46">
            <v-icon size="26">mdi-sync</v-icon>
          </v-avatar>
          <div>
            <h2 class="text-h6 font-weight-bold mb-0">المزامنة الشبكية المباشرة مع نظام الكنترول</h2>
            <div class="text-caption text-medium-emphasis">
              عبر محرك <code>OpenSoftCoreV41.gate_sync</code> وتوقيع HMAC-SHA256 الآمن (بدون ملفات JSON/Excel)
            </div>
          </div>
        </div>

        <div class="d-flex flex-wrap align-center gap-2">
          <v-chip color="indigo" variant="tonal" size="small" class="font-mono font-weight-bold">
            System ID: {{ statusData.system_id || 'smsp-001' }}
          </v-chip>
          <v-chip color="teal" variant="tonal" size="small" class="font-weight-bold">
            {{ statusData.screens_count || 0 }} كيان مسجّل
          </v-chip>
        </div>
      </div>

      <v-row dense class="align-center">
        <v-col cols="12" md="5">
          <v-text-field
            v-model="serverUrl"
            label="رابط سيرفر نظام الكنترول (Control Backend URL)"
            placeholder="http://127.0.0.1:8000"
            prepend-inner-icon="mdi-server-network"
            density="compact"
            variant="outlined"
            dir="ltr"
            hide-details
          />
        </v-col>

        <v-col cols="12" md="7" class="d-flex flex-wrap align-center gap-2">
          <custom-btn
            type="show"
            label="حفظ الرابط"
            icon="mdi-content-save-outline"
            color="secondary"
            variant="tonal"
            :loading="savingUrl"
            :click="saveServerUrl"
          />
          <custom-btn
            type="show"
            label="اختبار الاتصال"
            icon="mdi-lan-connect"
            color="info"
            variant="tonal"
            :loading="testingConnection"
            :click="testConnection"
          />
          <custom-btn
            type="show"
            label="تحديث تسجيل الشاشات"
            icon="mdi-cog-refresh-outline"
            color="warning"
            variant="tonal"
            :loading="registeringScreens"
            :click="setupScreens"
          />
          <custom-btn
            type="show"
            label="سحب شامل من الكنترول الآن"
            icon="mdi-cloud-download-outline"
            color="primary"
            variant="flat"
            class="font-weight-bold"
            :loading="pullingAll"
            :click="() => { runPullAll() }"
          />
        </v-col>
      </v-row>

      <v-alert
        v-if="feedback.message"
        :type="feedback.type"
        variant="tonal"
        density="comfortable"
        class="mt-4"
        closable
        @click:close="feedback.message = ''"
      >
        {{ feedback.message }}
      </v-alert>
    </v-card>

    <!-- Pull Summary Banner -->
    <v-card v-if="lastPullResult" class="main-card border-0 pa-4 rounded-2xl mb-5" elevation="0">
      <div class="d-flex flex-wrap align-center justify-space-between gap-2 mb-3">
        <div class="text-subtitle-1 font-weight-bold">نتيجة آخر عملية سحب مباشر</div>
        <div class="d-flex gap-2">
          <v-chip color="success" variant="tonal" size="small">إنشاء: {{ lastPullResult.totals.created }}</v-chip>
          <v-chip color="primary" variant="tonal" size="small">تحديث: {{ lastPullResult.totals.updated }}</v-chip>
          <v-chip :color="lastPullResult.totals.errors ? 'error' : 'teal'" variant="tonal" size="small">
            أخطاء: {{ lastPullResult.totals.errors }}
          </v-chip>
          <v-chip variant="outlined" size="small">{{ lastPullResult.duration_ms }} ms</v-chip>
        </div>
      </div>

      <v-table density="compact">
        <thead>
          <tr>
            <th>#</th>
            <th>الكيان</th>
            <th>الحالة</th>
            <th class="text-center">إنشاء</th>
            <th class="text-center">تحديث</th>
            <th class="text-center">أخطاء</th>
            <th class="text-center">المدة</th>
            <th>ملاحظة</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="step in lastPullResult.steps" :key="step.subject">
            <td>{{ step.order }}</td>
            <td class="font-weight-medium">{{ step.label }}</td>
            <td>
              <v-chip size="x-small" :color="step.status === 'success' ? 'success' : 'error'" variant="tonal">
                {{ step.status === 'success' ? 'نجح' : 'خطأ' }}
              </v-chip>
            </td>
            <td class="text-center">{{ step.stats?.created || 0 }}</td>
            <td class="text-center">{{ step.stats?.updated || 0 }}</td>
            <td class="text-center">{{ step.stats?.errors || 0 }}</td>
            <td class="text-center font-mono">{{ step.duration_ms }} ms</td>
            <td class="text-caption text-medium-emphasis">{{ step.message || '-' }}</td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <!-- Registered Screens & Individual Pull -->
    <v-card class="main-card border-0 pa-5 rounded-2xl mb-5" elevation="0">
      <div class="d-flex align-center justify-space-between mb-3">
        <div class="text-subtitle-1 font-weight-bold">الكيانات المسجلة في مجموعة المزامنة ({{ statusData.screens?.length || 0 }})</div>
        <custom-btn
          type="show"
          label="تحديث"
          icon="mdi-refresh"
          variant="text"
          :loading="loading"
          :click="fetchStatus"
        />
      </div>

      <v-table density="compact">
        <thead>
          <tr>
            <th>الترتيب</th>
            <th>الكيان</th>
            <th>المعرف (Subject)</th>
            <th>مسار الكنترول</th>
            <th class="text-center">إجراء</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="scr in statusData.screens || []" :key="scr.subject">
            <td class="font-mono">{{ scr.order }}</td>
            <td class="font-weight-bold">{{ scr.label }}</td>
            <td class="font-mono text-caption">{{ scr.subject }}</td>
            <td class="font-mono text-caption" dir="ltr">/{{ scr.remote_prefix_url }}/sync/export/</td>
            <td class="text-center">
              <custom-btn
                type="show"
                label="سحب الآن"
                icon="mdi-download"
                color="primary"
                variant="tonal"
                :loading="pullingSubject === scr.subject"
                :disabled="pullingAll"
                :click="() => { runPullAll([scr.subject]) }"
              />
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <!-- Recent Sync Logs -->
    <v-card class="main-card border-0 pa-5 rounded-2xl" elevation="0">
      <div class="text-subtitle-1 font-weight-bold mb-3">آخر سجلات المزامنة (SyncLog)</div>
      <v-table density="compact">
        <thead>
          <tr>
            <th>#</th>
            <th>النظام</th>
            <th>الكيان</th>
            <th class="text-center">إنشاء</th>
            <th class="text-center">تحديث</th>
            <th class="text-center">فشل</th>
            <th>التوقيت</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="log in statusData.recent_logs || []" :key="log.id">
            <td class="font-mono">{{ log.id }}</td>
            <td class="font-mono text-caption">{{ log.system_id }}</td>
            <td class="font-weight-medium">{{ log.subject }}</td>
            <td class="text-center text-success font-weight-bold">{{ log.records_created }}</td>
            <td class="text-center text-primary font-weight-bold">{{ log.records_updated }}</td>
            <td class="text-center" :class="log.records_failed ? 'text-error font-weight-bold' : ''">
              {{ log.records_failed }}
            </td>
            <td class="font-mono text-caption">{{ formatDate(log.started_at) }}</td>
          </tr>
          <tr v-if="!(statusData.recent_logs && statusData.recent_logs.length)">
            <td colspan="7" class="text-center text-medium-emphasis py-4">لا توجد عمليات مزامنة مسجلة بعد</td>
          </tr>
        </tbody>
      </v-table>
    </v-card>
  </div>
</template>

<script>
export default {
  name: 'ControlGateSyncView',
  data() {
    return {
      loading: false,
      savingUrl: false,
      testingConnection: false,
      registeringScreens: false,
      pullingAll: false,
      pullingSubject: null,
      serverUrl: '',
      statusData: {},
      lastPullResult: null,
      feedback: {
        type: 'info',
        message: '',
      },
    };
  },
  created() {
    this.fetchStatus();
  },
  methods: {
    setFeedback(type, message) {
      this.feedback = { type, message };
    },
    async fetchStatus() {
      this.loading = true;
      try {
        const res = await this.$axios.get('api/academic/control-gate-sync/status/');
        this.statusData = res.data?.data || {};
        this.serverUrl = this.statusData?.group?.server_url || '';
      } catch (err) {
        this.setFeedback('error', err?.response?.data?.message || 'تعذر تحميل حالة المزامنة');
      } finally {
        this.loading = false;
      }
    },
    async saveServerUrl() {
      this.savingUrl = true;
      try {
        const res = await this.$axios.post('api/academic/control-gate-sync/update-server-url/', {
          server_url: this.serverUrl,
        });
        this.setFeedback('success', res.data?.message || 'تم حفظ الرابط');
        await this.fetchStatus();
      } catch (err) {
        this.setFeedback('error', err?.response?.data?.message || 'تعذر حفظ الرابط');
      } finally {
        this.savingUrl = false;
      }
    },
    async testConnection() {
      this.testingConnection = true;
      try {
        const res = await this.$axios.post('api/academic/control-gate-sync/test-connection/', {
          server_url: this.serverUrl,
        });
        this.setFeedback('success', res.data?.message || 'الاتصال ناجح');
      } catch (err) {
        this.setFeedback('error', err?.response?.data?.message || 'فشل الاتصال بسيرفر الكنترول');
      } finally {
        this.testingConnection = false;
      }
    },
    async setupScreens() {
      this.registeringScreens = true;
      try {
        const res = await this.$axios.post('api/academic/control-gate-sync/setup-screens/', {
          server_url: this.serverUrl,
        });
        this.setFeedback('success', res.data?.message || 'تم تحديث الشاشات');
        await this.fetchStatus();
      } catch (err) {
        this.setFeedback('error', err?.response?.data?.message || 'تعذر تحديث الشاشات');
      } finally {
        this.registeringScreens = false;
      }
    },
    async runPullAll(subjects = null) {
      if (subjects && subjects.length === 1) {
        this.pullingSubject = subjects[0];
      } else {
        this.pullingAll = true;
      }
      try {
        const payload = { server_url: this.serverUrl };
        if (subjects) payload.subjects = subjects;
        const res = await this.$axios.post('api/academic/control-gate-sync/pull-all/', payload);
        this.lastPullResult = res.data?.data || null;
        this.setFeedback(res.data?.success ? 'success' : 'warning', res.data?.message || 'اكتملت العملية');
        await this.fetchStatus();
      } catch (err) {
        this.setFeedback('error', err?.response?.data?.message || 'حدث خطأ أثناء السحب من الكنترول');
      } finally {
        this.pullingAll = false;
        this.pullingSubject = null;
      }
    },
    formatDate(val) {
      if (!val) return '-';
      try {
        return new Date(val).toLocaleString('ar-SA');
      } catch {
        return val;
      }
    },
  },
};
</script>

<style scoped>
.gap-2 {
  gap: 8px;
}
.gap-3 {
  gap: 12px;
}
</style>
