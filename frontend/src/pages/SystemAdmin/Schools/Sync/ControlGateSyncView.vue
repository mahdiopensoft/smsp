<template>
  <div class="pa-2">
    <!-- Header Card (Receiver-Only Architecture) -->
    <v-card class="main-card border-0 pa-5 rounded-2xl mb-5" elevation="0">
      <div class="d-flex flex-wrap align-center justify-space-between gap-3 mb-4">
        <div class="d-flex align-center gap-3">
          <v-avatar color="primary" variant="tonal" size="46">
            <v-icon size="26">mdi-cloud-check-outline</v-icon>
          </v-avatar>
          <div>
            <h2 class="text-h6 font-weight-bold mb-0">مراقبة استقبال المزامنة من نظام الكنترول</h2>
            <div class="text-caption text-medium-emphasis">
              بنك الأسئلة يعمل بنمط <strong>الاستقبال فقط (Receiver)</strong> عبر <code>OpenSoftCoreV41.gate_sync</code> وتوقيع HMAC-SHA256
            </div>
          </div>
        </div>

        <div class="d-flex flex-wrap align-center gap-2">
          <v-chip color="success" variant="tonal" size="small" class="font-weight-bold" prepend-icon="mdi-shield-check">
            نمط الاستقبال فقط (Push من الكنترول)
          </v-chip>
          <v-chip color="indigo" variant="tonal" size="small" class="font-mono font-weight-bold">
            System ID: {{ statusData.system_id || 'smsp-001' }}
          </v-chip>
          <v-chip color="teal" variant="tonal" size="small" class="font-weight-bold">
            {{ statusData.screens_count || 0 }} نقطة استقبال
          </v-chip>
        </div>
      </div>

      <v-alert type="info" variant="tonal" density="comfortable" class="mb-4">
        تُنفَّذ عمليات المزامنة حصراً من <strong>نظام الكنترول</strong> (عبر شاشة إعدادات المزامنة في الكنترول)،
        وتصل البيانات تلقائياً إلى نقاط الاستقبال <code>/sync/import/</code> في بنك الأسئلة.
      </v-alert>

      <div class="d-flex flex-wrap align-center gap-2">
        <custom-btn
          type="show"
          label="تحديث السجلات والحالة"
          icon="mdi-refresh"
          color="primary"
          variant="tonal"
          :loading="loading"
          :click="fetchStatus"
        />
        <custom-btn
          type="show"
          label="تحديث تسجيل نقاط الاستقبال"
          icon="mdi-cog-refresh-outline"
          color="warning"
          variant="tonal"
          :loading="registeringScreens"
          :click="setupScreens"
        />
      </div>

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

    <!-- Registered Receiver Endpoints -->
    <v-card class="main-card border-0 pa-5 rounded-2xl mb-5" elevation="0">
      <div class="d-flex align-center justify-space-between mb-3">
        <div class="text-subtitle-1 font-weight-bold">
          نقاط الاستقبال المسجلة ({{ statusData.screens?.length || 0 }})
        </div>
      </div>

      <v-table density="compact">
        <thead>
          <tr>
            <th>الترتيب</th>
            <th>الكيان</th>
            <th>المعرف (Subject)</th>
            <th>نقطة الاستقبال في بنك الأسئلة (POST)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="scr in statusData.screens || []" :key="scr.subject">
            <td class="font-mono">{{ scr.order }}</td>
            <td class="font-weight-bold">{{ scr.label }}</td>
            <td class="font-mono text-caption">{{ scr.subject }}</td>
            <td class="font-mono text-caption" dir="ltr">{{ scr.import_endpoint }}</td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <!-- Recent Inbound Sync Logs -->
    <v-card class="main-card border-0 pa-5 rounded-2xl" elevation="0">
      <div class="text-subtitle-1 font-weight-bold mb-3">آخر دفعات المزامنة المستلمة من الكنترول (SyncLog)</div>
      <v-table density="compact">
        <thead>
          <tr>
            <th>#</th>
            <th>النظام المرسل</th>
            <th>الكيان</th>
            <th class="text-center">إنشاء</th>
            <th class="text-center">تحديث</th>
            <th class="text-center">فشل</th>
            <th class="text-center">المدة</th>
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
            <td class="text-center font-mono text-caption">{{ log.duration_ms || 0 }} ms</td>
            <td class="font-mono text-caption">{{ formatDate(log.started_at) }}</td>
          </tr>
          <tr v-if="!(statusData.recent_logs && statusData.recent_logs.length)">
            <td colspan="8" class="text-center text-medium-emphasis py-4">لم تصل أي دفعات مزامنة من الكنترول بعد</td>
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
      registeringScreens: false,
      statusData: {},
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
      } catch (err) {
        this.setFeedback('error', err?.response?.data?.message || 'تعذر تحميل حالة استقبال المزامنة');
      } finally {
        this.loading = false;
      }
    },
    async setupScreens() {
      this.registeringScreens = true;
      try {
        const res = await this.$axios.post('api/academic/control-gate-sync/setup-screens/');
        this.setFeedback('success', res.data?.message || 'تم تحديث تسجيل نقاط الاستقبال بنجاح');
        await this.fetchStatus();
      } catch (err) {
        this.setFeedback('error', err?.response?.data?.message || 'تعذر تحديث نقاط الاستقبال');
      } finally {
        this.registeringScreens = false;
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
