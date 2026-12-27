<template>
  <div class="pt-resources-tab">
    <div class="mb-3">
      <div class="text-subtitle-2 font-weight-bold mb-1">ملصقات استخدامات العناصر اليومية (معاينة أوفلاين)</div>
      <div class="text-caption text-medium-emphasis">
        انقر على أي ملصق لمعاينته بالحجم الكامل، أو استخدم زر التحميل للطباعة.
      </div>
    </div>

    <v-row dense class="mb-4">
      <v-col v-for="img in imageResources" :key="img.file" cols="12" md="4">
        <div class="res-card rounded-xl border overflow-hidden h-100 d-flex flex-column">
          <div
            class="res-thumb-box cursor-pointer position-relative"
            @click="openPreview(img)"
          >
            <img :src="img.path" :alt="img.title" class="res-thumb-img" loading="lazy" />
            <v-btn
              icon="mdi-magnify-plus-outline"
              size="x-small"
              variant="elevated"
              color="surface"
              class="res-zoom-btn"
              aria-label="معاينة الملصق"
              @click.stop="openPreview(img)"
            />
          </div>
          <div class="pa-3 flex-grow-1 d-flex flex-column">
            <div class="text-body-2 font-weight-bold mb-1">{{ img.title }}</div>
            <div class="text-caption text-medium-emphasis mb-3 flex-grow-1">{{ img.desc }}</div>
            <div class="d-flex align-center justify-space-between ga-2">
              <span class="text-caption text-medium-emphasis font-mono">{{ img.sizeLabel }}</span>
              <div class="d-flex align-center ga-1">
                <v-btn size="x-small" variant="tonal" color="primary" rounded="lg" prepend-icon="mdi-eye-outline" @click="openPreview(img)">
                  معاينة
                </v-btn>
                <v-btn size="x-small" variant="outlined" color="secondary" rounded="lg" prepend-icon="mdi-download" :href="img.path" :download="img.file">
                  تحميل
                </v-btn>
              </div>
            </div>
          </div>
        </div>
      </v-col>
    </v-row>

    <div class="mb-2">
      <div class="text-subtitle-2 font-weight-bold">ملفات PDF جاهزة للطباعة</div>
    </div>

    <v-row dense class="mb-3">
      <v-col v-for="doc in pdfResources" :key="doc.file" cols="12" md="4">
        <div class="res-card rounded-xl border pa-3 h-100 d-flex flex-column">
          <div class="d-flex align-start ga-2 mb-2">
            <v-avatar size="36" color="error" variant="tonal" class="rounded-lg flex-shrink-0">
              <v-icon size="20">mdi-file-pdf-box</v-icon>
            </v-avatar>
            <div class="min-w-0">
              <div class="text-body-2 font-weight-bold">{{ doc.title }}</div>
              <div class="text-caption text-medium-emphasis font-mono">{{ doc.sizeLabel }}</div>
            </div>
          </div>
          <div class="text-caption text-medium-emphasis mb-3 flex-grow-1">{{ doc.desc }}</div>
          <div class="d-flex align-center ga-2">
            <v-btn size="x-small" variant="tonal" color="primary" rounded="lg" prepend-icon="mdi-open-in-new" :href="doc.path" target="_blank" rel="noopener">
              فتح
            </v-btn>
            <v-btn size="x-small" variant="outlined" color="secondary" rounded="lg" prepend-icon="mdi-download" :href="doc.path" :download="doc.file">
              تحميل
            </v-btn>
          </div>
        </div>
      </v-col>
    </v-row>

    <v-alert type="info" variant="tonal" density="compact" rounded="lg" class="text-caption">
      المصدر: <strong>The Periodic Table of the Elements, in Pictures and Words</strong> — إعداد Keith Enevoldsen
      (<span dir="ltr">elements.wlonk.com</span>)، مرخّص بموجب <strong>CC BY-SA 4.0</strong> للاستخدام التعليمي مع ذكر المصدر.
      <a href="/resources/periodic_table/ATTRIBUTION.txt" target="_blank" rel="noopener" class="ms-2 text-primary font-weight-medium">
        عرض نص الترخيص
      </a>
    </v-alert>

    <!-- Core Read-Only Poster Preview Dialog -->
    <custom-dialog
      v-model="previewDialog"
      :title="activePreview?.title || 'معاينة الملصق'"
      :subTitle="activePreview?.desc || ''"
      width="min(1100px, 95vw)"
      height="auto"
      :showClose="true"
    >
      <div class="pa-3 text-center">
        <v-img
          v-if="activePreview"
          :src="activePreview.path"
          :alt="activePreview.title"
          max-height="72vh"
          contain
          class="rounded-lg bg-grey-lighten-4 mx-auto"
        />
      </div>
      <template #actions>
        <div class="d-flex align-center justify-space-between w-100 ga-2 flex-wrap">
          <v-btn v-if="activePreview" size="small" color="primary" variant="tonal" rounded="lg" prepend-icon="mdi-download" :href="activePreview.path" :download="activePreview.file">
            تحميل الصورة ({{ activePreview.sizeLabel }})
          </v-btn>
          <custom-btn type="show" label="إغلاق" icon="mdi-close" color="secondary" variant="outlined" :click="() => { previewDialog = false }" />
        </div>
      </template>
    </custom-dialog>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const BASE = '/resources/periodic_table/'

const imageResources = [
  {
    file: 'Elements_Pics_w2000.png',
    path: `${BASE}Elements_Pics_w2000.png`,
    title: 'الجدول الدوري بالصور والاستخدامات',
    desc: 'يوضح الاستخدام اليومي الحقيقي لكل عنصر بدقة 2000px.',
    sizeLabel: '869 KB',
  },
  {
    file: 'Elements_Pics_Simple_w2000.png',
    path: `${BASE}Elements_Pics_Simple_w2000.png`,
    title: 'النسخة المبسّطة للأطفال',
    desc: 'تصميم مبسّط يربط كل عنصر بصورة مألوفة من حياتنا اليومية.',
    sizeLabel: '756 KB',
  },
  {
    file: 'Elements_Words_w2000.png',
    path: `${BASE}Elements_Words_w2000.png`,
    title: 'نسخة الكلمات والاستخدامات',
    desc: 'يلخّص أبرز استخدامات العناصر بعبارات قصيرة وواضحة.',
    sizeLabel: '965 KB',
  },
]

const pdfResources = [
  {
    file: 'Elements_Pics+Words_11x17.pdf',
    path: `${BASE}Elements_Pics+Words_11x17.pdf`,
    title: 'ملصق الصور والكلمات (11×17)',
    desc: 'نسخة PDF كاملة عالية الدقة مناسبة للطباعة المدرسية.',
    sizeLabel: '966 KB',
  },
  {
    file: 'Orbitals.pdf',
    path: `${BASE}Orbitals.pdf`,
    title: 'ملصق المدارات الذرية (s/p/d/f)',
    desc: 'يشرح أشكال المدارات الذرية وتوزيع الإلكترونات بصرياً.',
    sizeLabel: '2.1 MB',
  },
  {
    file: 'Element_Worksheet.pdf',
    path: `${BASE}Element_Worksheet.pdf`,
    title: 'ورقة عمل قابلة للطباعة للطلاب',
    desc: 'نشاط صفي مبسّط للتعرّف على عناصر الجدول الدوري.',
    sizeLabel: '128 KB',
  },
]

const previewDialog = ref(false)
const activePreview = ref(null)

const openPreview = (item) => {
  activePreview.value = item
  previewDialog.value = true
}
</script>

<style scoped>
.res-card { background: rgb(var(--v-theme-surface)); }
.res-thumb-box {
  background: #f8fafc;
  height: 155px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 6px;
  border-bottom: 1px solid rgba(var(--v-border-color), 0.14);
}
.res-thumb-img { width: 100%; height: 100%; object-fit: contain; display: block; }
.res-zoom-btn { position: absolute; bottom: 8px; left: 8px; opacity: 0.92; }
.font-mono { font-family: ui-monospace, monospace !important; }
</style>
