<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="استوديو المجسمات والذرات 3D (طباعة 300 DPI)"
    width="min(1000px, 95vw)"
    height="88vh"
  >
    <div>
      <!-- Category Tabs -->
      <v-tabs v-model="categoryTab" color="indigo-darken-1" density="compact" show-arrows class="mb-2 border-b" @update:model-value="onCategoryChanged">
        <v-tab value="all" prepend-icon="mdi-cube-scan">الكل ({{ allModels.length }})</v-tab>
        <v-tab value="particles" prepend-icon="mdi-atom">الذرات والجسيمات 3D</v-tab>
        <v-tab value="molecules" prepend-icon="mdi-molecule">الجزيئات والبلورات 3D</v-tab>
        <v-tab value="geometry" prepend-icon="mdi-shape-plus">المجسمات الهندسية 3D</v-tab>
      </v-tabs>

      <v-row dense class="align-center mb-2">
        <v-col cols="12" sm="4">
          <custom-text-field v-model="snapshotTitle" label="عنوان اللقطة 3D" :max-length="100" :counter="100" :rules="[$required, $max_length(100)]" />
        </v-col>
        <auto-list
          v-model="selectedModelKey"
          name="LocalTextOption"
          :objects="filteredModelOptions"
          label="اختر النموذج 3D"
          cols="5"
          :add="false"
          @update:model-value="rebuildScene"
        />
        <v-col cols="12" sm="3" class="d-flex align-center justify-end gap-2">
          <v-btn-toggle v-model="renderStyle" mandatory density="compact" color="primary" variant="outlined" rounded="lg" @update:model-value="rebuildScene">
            <v-btn value="color" size="small" class="font-weight-bold px-2">ملوّن</v-btn>
            <v-btn value="print_bw" size="small" class="font-weight-bold px-2">أبيض / أسود</v-btn>
          </v-btn-toggle>
        </v-col>
      </v-row>

      <!-- Options Bar -->
      <div class="d-flex align-center flex-wrap gap-3 mb-2 px-1">
        <v-checkbox v-model="showLabels" label="التسميات والمفتاح" density="compact" color="primary" hide-details @update:model-value="rebuildScene" />
        <v-checkbox v-if="showLabels" v-model="fullLabels" label="أسماء كاملة" density="compact" color="primary" hide-details @update:model-value="rebuildScene" />
        <v-checkbox v-model="showFormulaHeader" label="إظهار صيغة المركب" density="compact" color="primary" hide-details />
        <v-checkbox v-model="showAxes" label="محاور X, Y, Z" density="compact" color="primary" hide-details @update:model-value="rebuildScene" />
        <v-checkbox v-model="showWireframeEdges" label="إبراز الحواف" density="compact" color="primary" hide-details @update:model-value="rebuildScene" />
        <v-checkbox v-model="autoRotate" label="دوران تلقائي" density="compact" color="indigo" hide-details />
        <v-spacer />
        <v-btn size="x-small" variant="tonal" color="primary" prepend-icon="mdi-magnify-plus-outline" @click="zoomCamera(0.85)">تقريب</v-btn>
        <v-btn size="x-small" variant="tonal" color="primary" prepend-icon="mdi-magnify-minus-outline" @click="zoomCamera(1.18)">تبعيد</v-btn>
        <v-btn size="x-small" variant="tonal" color="secondary" prepend-icon="mdi-restore" @click="resetCamera">إعادة الزاوية</v-btn>
      </div>

      <!-- Interactive Three.js 3D Viewport + Formula Header + Live Legend Bar -->
      <div class="three-stage rounded-xl border overflow-hidden">
        <div v-if="showFormulaHeader && activeFormulaHeader" class="studio-formula-bar text-center px-3 py-2 border-b">
          <span class="formula-code font-weight-bold" dir="ltr">{{ activeFormulaHeader.formula }}</span>
          <span v-if="activeFormulaHeader.subtitle" class="text-caption text-medium-emphasis ms-2">— {{ activeFormulaHeader.subtitle }}</span>
        </div>
        <div
          ref="viewportRef"
          class="three-viewport"
          @pointerdown="onPointerDown"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
          @pointerleave="onPointerUp"
          @wheel.prevent="onWheel"
        ></div>
        <div v-if="showLabels && activeLegendItems.length" class="studio-legend-bar d-flex align-center justify-center flex-wrap gap-4 px-3 py-2 border-t">
          <div v-for="item in activeLegendItems" :key="item.label" class="d-flex align-center gap-2 text-caption font-weight-medium">
            <span class="legend-swatch" :class="`swatch-${item.shape}`" :style="getSwatchStyle(item)"></span>
            <span>{{ item.label }}</span>
          </div>
        </div>
      </div>

      <div class="text-caption text-medium-emphasis mt-2">
        اسحب بالماوس لتدوير المجسم بزاوية 360° واضبط التكبير، ثم اضغط «التقاط 300 DPI وحفظها بالأرشيف» لإدراجها في السؤال مع مفتاح العناصر الموضّح أعلاه (أو أوقف «إظهار أسماء العناصر» لسؤال «سمِّ الأجزاء»).
      </div>
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">
        إلغاء
      </v-btn>
      <custom-btn
        type="save"
        label="التقاط 300 DPI وحفظها بالأرشيف"
        icon="mdi-camera-iris"
        color="indigo-darken-1"
        variant="flat"
        :loading="saving"
        :click="capture300DpiSnapshot"
      />
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import { useTheme } from 'vuetify'
import * as THREE from 'three'
import { uploadStudioImageToArchive } from '@/utils/mediaArchiveUpload'
import { STUDIO_3D_MODELS, getModelLegend, getModelFormulaHeader, composite300DpiWithLegend } from '@/utils/studio3dLabels'
import { buildStudio3DScene, clearGroupResources } from '@/utils/studio3dSceneBuilder'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  academicContext: { type: Object, default: () => ({}) },
  customElement: { type: Object, default: null },
})
const emit = defineEmits(['update:modelValue', 'saved'])

const viewportRef = ref(null)
const categoryTab = ref('all')
const snapshotTitle = ref('مجسم ثلاثي الأبعاد (3D)')
const selectedModelKey = ref('atom_bohr_3d')
const renderStyle = ref('color')
const showLabels = ref(true)
const fullLabels = ref(false)
const showFormulaHeader = ref(true)
const showAxes = ref(false)
const showWireframeEdges = ref(true)
const autoRotate = ref(false)
const saving = ref(false)
const theme = useTheme()
const isDark = computed(() => Boolean(theme.global.current.value.dark))
const viewportBgHex = () => (isDark.value ? 0x1e293b : 0xffffff)

const allModels = computed(() => {
  if (!props.customElement) return STUDIO_3D_MODELS
  return [
    {
      text: `ذرة ${props.customElement.nameAr} (${props.customElement.symbol}) — ${props.customElement.number}`,
      fullTitle: `ذرة ${props.customElement.nameAr} (${props.customElement.symbol}) ثلاثية الأبعاد`,
      value: 'atom_dynamic_3d',
      cat: 'particles',
    },
    ...STUDIO_3D_MODELS,
  ]
})
const filteredModelOptions = computed(() =>
  categoryTab.value === 'all' ? allModels.value : allModels.value.filter((m) => m.cat === categoryTab.value)
)
const activeLegendItems = computed(() =>
  getModelLegend(selectedModelKey.value, renderStyle.value === 'print_bw', props.customElement)
)
const activeFormulaHeader = computed(() =>
  getModelFormulaHeader(selectedModelKey.value, props.customElement)
)

function getSwatchStyle(item) {
  return item.shape === 'ring' ? { borderColor: item.color } : { backgroundColor: item.color }
}

function onCategoryChanged() {
  const list = filteredModelOptions.value
  if (list.length && !list.some((m) => m.value === selectedModelKey.value)) {
    selectedModelKey.value = list[0].value
    rebuildScene()
  }
}

let renderer = null
let scene = null
let camera = null
let rootGroup = null
let animId = null
let resizeObserver = null
let spherical = { theta: 0.65, phi: 1.15, radius: 5.5 }
let drag = null

function updateCameraPosition() {
  if (!camera) return
  camera.position.set(
    spherical.radius * Math.sin(spherical.phi) * Math.sin(spherical.theta),
    spherical.radius * Math.cos(spherical.phi),
    spherical.radius * Math.sin(spherical.phi) * Math.cos(spherical.theta)
  )
  camera.lookAt(0, 0, 0)
}

function rebuildScene() {
  if (!scene) return
  if (rootGroup) {
    clearGroupResources(rootGroup)
    scene.remove(rootGroup)
  }
  rootGroup = new THREE.Group()
  scene.add(rootGroup)

  const key = selectedModelKey.value
  const labelObj = allModels.value.find((m) => m.value === key)
  if (labelObj) snapshotTitle.value = labelObj.fullTitle || labelObj.text

  buildStudio3DScene(rootGroup, key, {
    isBw: renderStyle.value === 'print_bw',
    showAxes: showAxes.value,
    showLabels: showLabels.value,
    fullLabels: fullLabels.value,
    showWireframeEdges: showWireframeEdges.value,
    customElement: props.customElement,
  })
}

function initThree() {
  const container = viewportRef.value
  if (!container) return
  disposeThree()

  const w = container.clientWidth || 860
  const h = 340

  scene = new THREE.Scene()
  scene.background = new THREE.Color(viewportBgHex())

  camera = new THREE.PerspectiveCamera(42, w / h, 0.1, 100)
  updateCameraPosition()

  renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.setSize(w, h)
  container.innerHTML = ''
  container.appendChild(renderer.domElement)

  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => {
      if (!renderer || !camera || !container) return
      const nw = container.clientWidth
      if (nw > 10) {
        camera.aspect = nw / h
        camera.updateProjectionMatrix()
        renderer.setSize(nw, h)
      }
    })
    resizeObserver.observe(container)
  }

  const amb = new THREE.AmbientLight(0xffffff, 0.72)
  const dir1 = new THREE.DirectionalLight(0xffffff, 0.85)
  dir1.position.set(5, 8, 6)
  const dir2 = new THREE.DirectionalLight(0xffffff, 0.35)
  dir2.position.set(-6, -4, -5)
  scene.add(amb, dir1, dir2)

  rebuildScene()

  const animate = () => {
    animId = requestAnimationFrame(animate)
    if (autoRotate.value && !drag && rootGroup) {
      spherical.theta += 0.008
      updateCameraPosition()
    }
    if (renderer && scene && camera) renderer.render(scene, camera)
  }
  animate()
}

function disposeThree() {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (animId) cancelAnimationFrame(animId)
  animId = null
  if (rootGroup) {
    clearGroupResources(rootGroup)
    rootGroup = null
  }
  if (renderer) {
    renderer.dispose()
    renderer = null
  }
  scene = null
  camera = null
}

watch(
  () => props.modelValue,
  async (opened) => {
    if (opened) {
      if (props.customElement) {
        categoryTab.value = 'particles'
        selectedModelKey.value = 'atom_dynamic_3d'
        spherical = { theta: 0.0, phi: 0.52, radius: 7.8 }
      }
      await nextTick()
      setTimeout(initThree, 60)
    } else {
      disposeThree()
    }
  }
)

watch(isDark, () => {
  if (scene) scene.background = new THREE.Color(viewportBgHex())
})

onBeforeUnmount(disposeThree)

const onPointerDown = (evt) => {
  drag = { x: evt.clientX, y: evt.clientY, theta: spherical.theta, phi: spherical.phi }
}
const onPointerMove = (evt) => {
  if (!drag) return
  spherical.theta = drag.theta - (evt.clientX - drag.x) * 0.008
  spherical.phi = Math.max(0.15, Math.min(Math.PI - 0.15, drag.phi - (evt.clientY - drag.y) * 0.008))
  updateCameraPosition()
}
const onPointerUp = () => { drag = null }
const onWheel = (evt) => zoomCamera(evt.deltaY > 0 ? 1.08 : 0.92)
function zoomCamera(factor) {
  spherical.radius = Math.max(2.4, Math.min(12, spherical.radius * factor))
  updateCameraPosition()
}
function resetCamera() {
  spherical = { theta: 0.65, phi: 1.15, radius: 5.5 }
  updateCameraPosition()
}

async function capture300DpiSnapshot() {
  if (!renderer || !scene || !camera) return
  saving.value = true
  try {
    const oldW = renderer.domElement.width
    const oldH = renderer.domElement.height
    const oldAspect = camera.aspect
    const oldRatio = renderer.getPixelRatio() || 1

    const prevBg = scene.background
    scene.background = new THREE.Color(0xffffff)
    camera.aspect = 1800 / 1200
    camera.updateProjectionMatrix()
    renderer.setPixelRatio(1)
    renderer.setSize(1800, 1200, false)
    renderer.render(scene, camera)

    const blob = await composite300DpiWithLegend(renderer.domElement, {
      legendItems: activeLegendItems.value,
      showLegend: showLabels.value,
      header: showFormulaHeader.value ? activeFormulaHeader.value : null,
    })

    scene.background = prevBg
    camera.aspect = oldAspect
    camera.updateProjectionMatrix()
    renderer.setPixelRatio(oldRatio)
    renderer.setSize(oldW / oldRatio, oldH / oldRatio, false)

    const asset = await uploadStudioImageToArchive({
      blob,
      filename: `studio3d_${selectedModelKey.value}_${Date.now()}.png`,
      title: snapshotTitle.value.trim() || 'لقطة ثلاثية الأبعاد 3D',
      assetType: '3d_snapshot',
      tags: '3D, مجسمات, ذرات, جسيمات, طباعة 300 DPI',
      sourceMetadata: {
        studio: 'three_3d',
        modelKey: selectedModelKey.value,
        renderStyle: renderStyle.value,
        showLabels: showLabels.value,
        spherical,
      },
      academicContext: props.academicContext,
    })
    emit('saved', asset)
    closeDialog()
  } finally {
    saving.value = false
  }
}

const closeDialog = () => emit('update:modelValue', false)
</script>

<style scoped>
.three-stage { background: rgb(var(--v-theme-surface)); }
.three-viewport { width: 100%; height: 340px; background: rgb(var(--v-theme-surface)); overflow: hidden; cursor: grab; user-select: none; }
.three-viewport:active { cursor: grabbing; }
.studio-formula-bar { background: rgba(var(--v-theme-on-surface), 0.04); color: rgb(var(--v-theme-on-surface)); }
.formula-code { font-size: 18px !important; letter-spacing: 0.3px; display: inline-block; }
.studio-legend-bar { background: rgba(var(--v-theme-on-surface), 0.04); color: rgb(var(--v-theme-on-surface)); }
.legend-swatch { display: inline-block; flex-shrink: 0; }
.swatch-dot { width: 12px; height: 12px; border-radius: 50%; border: 1.5px solid rgba(var(--v-theme-on-surface), 0.55); }
.swatch-square { width: 12px; height: 12px; border-radius: 2px; border: 1.5px solid rgba(var(--v-theme-on-surface), 0.55); }
.swatch-ring { width: 13px; height: 13px; border-radius: 50%; border: 2.5px solid rgba(var(--v-theme-on-surface), 0.65); background: transparent; }
.swatch-line { width: 18px; height: 3px; border-radius: 2px; }
</style>
