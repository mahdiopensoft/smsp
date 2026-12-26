<template>
  <VRow>
    <auto-list
      :model-value="modelValue?.fk_sync_group ?? null"
      name="SyncGroup"
      :rules="[$required]"
      @update:model-value="updateField('fk_sync_group', $event)"
    />
    <custom-text-field
      :model-value="modelValue?.order ?? null"
      type="number"
      min="0"
      max="9999"
      :rules="[v => v === null || v === '' || (Number(v) >= 0 && Number(v) <= 9999) || 'الترتيب يجب أن يكون بين 0 و 9999']"
      :label="$t('order')"
      @update:model-value="updateField('order', $event)"
    />
    <custom-text-note
      :model-value="settingsDraft"
      :label="$t('settings')"
      :rules="[jsonRule]"
      :max-length="10000"
      dir="ltr"
      @update:model-value="onSettingsInput"
    />
  </VRow>
</template>
<script>
export default {
  props: {
    modelValue: {
      type: Object,
      default: () => ({}),
    },
  },
  emits: ["update:modelValue"],
  data() {
    return {
      settingsDraft: "",
    };
  },
  watch: {
    "modelValue.settings": {
      immediate: true,
      handler(val) {
        const formatted =
          val == null
            ? ""
            : typeof val === "string"
            ? val
            : JSON.stringify(val, null, 2);
        if (formatted !== this.settingsDraft) {
          this.settingsDraft = formatted;
        }
      },
    },
  },
  methods: {
    updateField(key, value) {
      this.$emit("update:modelValue", {
        ...(this.modelValue || {}),
        [key]: value,
      });
    },
    onSettingsInput(raw) {
      this.settingsDraft = raw ?? "";
      const trimmed = String(this.settingsDraft).trim();
      if (!trimmed) {
        this.updateField("settings", null);
        return;
      }
      try {
        const parsed = JSON.parse(trimmed);
        this.updateField("settings", parsed);
      } catch (_e) {
        this.updateField("settings", this.settingsDraft);
      }
    },
    jsonRule(value) {
      if (value == null || String(value).trim() === "") return true;
      try {
        JSON.parse(String(value));
        return true;
      } catch (_e) {
        return this.$t("this_json_is_not_true") || "صيغة JSON غير صحيحة";
      }
    },
  },
};
</script>