<template>
  <v-menu location="bottom end" :close-on-content-click="true">
    <template #activator="{ props: menuProps, isActive }">
      <v-btn
        v-bind="menuProps"
        size="small"
        height="36"
        :color="isActive ? 'primary' : 'secondary'"
        :variant="isActive ? 'flat' : 'tonal'"
        rounded="lg"
        class="option-media-menu-btn px-2"
        title="إدراج معادلة أو آية أو رسم علمي أو صورة لهذا الخيار"
        :disabled="disabled"
      >
        <v-icon size="17" class="me-1">mdi-plus-box-multiple-outline</v-icon>
        <span class="text-caption font-weight-medium d-none d-md-inline">وسائط</span>
        <v-icon size="15" class="ms-1">mdi-menu-down</v-icon>
      </v-btn>
    </template>

    <v-list density="compact" rounded="xl" elevation="6" min-width="235" class="py-1">
      <v-list-subheader class="text-caption font-weight-bold text-primary" style="min-height: 26px;">
        المعادلات والنصوص
      </v-list-subheader>
      <v-list-item
        prepend-icon="mdi-math-integral-box"
        title="معادلة بصرية"
        @click="$emit('visual-math')"
      />
      <v-list-item
        prepend-icon="mdi-book-open-page-variant"
        title="آية قرآنية"
        @click="$emit('quran')"
      />

      <v-divider class="my-1" />
      <v-list-subheader class="text-caption font-weight-bold text-primary" style="min-height: 26px;">
        الرسوم العلمية (2D / 3D)
      </v-list-subheader>
      <v-list-item
        prepend-icon="mdi-flash"
        title="فيزياء 2D (دوائر، قوى، بصريات)"
        @click="$emit('studio', 'physics')"
      />
      <v-list-item
        prepend-icon="mdi-hexagon-multiple-outline"
        title="كيمياء 2D (صيغ بنائية ومركبات)"
        @click="$emit('studio', 'chemistry')"
      />
      <v-list-item
        prepend-icon="mdi-brain"
        title="أحياء (تأشير تشريحي + بانيت)"
        @click="$emit('studio', 'biology')"
      />
      <v-list-item
        prepend-icon="mdi-periodic-table"
        title="الجدول الدوري والتفاعلات"
        @click="$emit('studio', 'periodic')"
      />
      <v-list-item
        prepend-icon="mdi-cube-scan"
        title="ثلاثي الأبعاد 3D (طباعة 300 DPI)"
        @click="$emit('studio', '3d')"
      />

      <v-divider class="my-1" />
      <v-list-subheader class="text-caption font-weight-bold text-primary" style="min-height: 26px;">
        الصور والوسائط
      </v-list-subheader>
      <v-list-item
        prepend-icon="mdi-image-multiple-outline"
        title="اختيار من أرشيف الصور"
        @click="$emit('media-archive')"
      />
      <v-list-item
        prepend-icon="mdi-upload"
        title="رفع صورة من الجهاز"
        @click="$emit('upload-image')"
      />
    </v-list>
  </v-menu>
</template>

<script>
export default {
  name: "OptionMediaMenu",
  props: {
    disabled: {
      type: Boolean,
      default: false,
    },
  },
  emits: ["visual-math", "quran", "studio", "media-archive", "upload-image"],
};
</script>
