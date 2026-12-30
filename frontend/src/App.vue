
<template>
  <app />
</template>
<script setup>
import { watch, onMounted } from "vue";
import { useTheme } from "vuetify";
import { state } from "@/store/state";
import shared from "external-components";

const app = shared.App;
const theme = useTheme();

const syncTheme = (targetTheme) => {
  const themeName =
    typeof targetTheme === "string" ? targetTheme : targetTheme?.name_en;

  if (themeName && theme.global.name.value !== themeName) {
    theme.global.name.value = themeName;
  }
};

onMounted(() => {
  syncTheme(state?.theme);
});

watch(
  () => state?.theme?.name_en,
  (newThemeName) => {
    syncTheme(newThemeName);
  },
  { immediate: true }
);
</script>
