<template>
  <Home>
    <template v-slot:title>
      <div
        v-if="profile"
        class="w-100 py-5 px-4 d-flex flex-column align-center text-center sidebar-header-container"
      >
        <h2
          v-if="profile?.organization_name"
          class="text-subtitle-1 font-weight-black mb-3 text-wrap text-high-emphasis"
          style="line-height: 1.4; font-size: 1.05rem !important; color: inherit"
        >
          {{ profile.organization_name }}
        </h2>

        <div
          v-if="profile?.year_m || profile?.year"
          class="d-flex align-center justify-center flex-wrap w-100 mt-1"
          style="gap: 8px"
        >
          <v-chip
            v-if="profile?.year_m"
            size="small"
            variant="tonal"
            color="primary"
            class="font-weight-medium px-3 justify-center rounded-lg"
            style="font-size: 0.75rem; letter-spacing: 0.5px"
          >
            <v-icon start icon="mdi-calendar-range" size="13" class="me-1" />
            {{ profile.year_m }} م
          </v-chip>

          <v-chip
            v-if="profile?.year"
            size="small"
            variant="tonal"
            color="warning"
            class="font-weight-medium px-3 justify-center rounded-lg"
            style="font-size: 0.75rem; letter-spacing: 0.5px"
          >
            <v-icon start icon="mdi-moon-waning-crescent" size="13" class="me-1" />
            {{ profile.year }} هـ
          </v-chip>
        </div>
      </div>
      <div v-else-if="loadingHeader" class="w-100 d-flex justify-center py-6">
        <v-progress-circular indeterminate color="primary" :width="3" size="28" />
      </div>
    </template>
  </Home>
</template>

<script setup>
import { state } from "@/store/state";
</script>

<script>
import shared from "external-components";

export default {
  components: { Home: shared.Home },
  data() {
    return {
      profile: undefined,
      loadingHeader: true,
      tab: {},
    };
  },
  async created() {
    try {
      const res = await this.$axios("get-header/");
      this.profile = res?.data?.data || res?.data || null;
    } catch (err) {
      console.warn("Could not fetch sidebar header:", err);
      this.profile = null;
    } finally {
      this.loadingHeader = false;
    }
  },
  methods: {
    moveToNex(screen) {
      this.$navigateTo({
        name: screen,
        blank: false,
      });
    },
  },
};
</script>
