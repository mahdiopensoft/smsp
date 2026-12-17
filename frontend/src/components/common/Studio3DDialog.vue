<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="استوديو المجسمات والذرات والجسيمات والجزيئات 3D (التقاط طباعة 300 DPI — 100% Offline)"
    width="1080"
    height="88vh"
  >
    <div>
      <!-- Category Tabs -->
      <v-tabs v-model="categoryTab" color="indigo-darken-1" density="compact" class="mb-2 border-b" @update:model-value="onCategoryChanged">
        <v-tab value="all" prepend-icon="mdi-cube-scan">الكل ({{ allModels.length }})</v-tab>
        <v-tab value="particles" prepend-icon="mdi-atom">الذرات والجسيمات والمجالات 3D</v-tab>
        <v-tab value="molecules" prepend-icon="mdi-molecule">الجزيئات والبلورات الكيميائية 3D</v-tab>
        <v-tab value="geometry" prepend-icon="mdi-shape-plus">المجسمات الهندسية الفراغية 3D</v-tab>
      </v-tabs>

      <v-row dense class="align-center mb-2">
        <v-col cols="12" sm="4">
          <custom-text-field v-model="snapshotTitle" label="عنوان اللقطة ثلاثية الأبعاد *" />
        </v-col>
        <auto-list
          v-model="selectedModelKey"
          name="LocalTextOption"
          :objects="filteredModelOptions"
          label="اختر مجسماً أو ذرة أو جزيئاً 3D"
          cols="5"
          :add="false"
          @update:model-value="rebuildScene"
        />
        <v-col cols="12" sm="3" class="d-flex align-center justify-end gap-2">
          <v-btn-toggle v-model="renderStyle" mandatory density="compact" color="primary" variant="outlined" rounded="lg" @update:model-value="rebuildScene">
            <v-btn value="color" size="small" class="font-weight-bold">ملوّن 3D</v-btn>
            <v-btn value="print_bw" size="small" class="font-weight-bold">طباعة أبيض/أسود</v-btn>
          </v-btn-toggle>
        </v-col>
      </v-row>

      <!-- Options Bar -->
      <div class="d-flex align-center flex-wrap gap-3 mb-2 px-2">
        <v-checkbox v-model="showAxes" label="إظهار محاور X, Y, Z" density="compact" color="primary" hide-details @update:model-value="rebuildScene" />
        <v-checkbox v-model="showWireframeEdges" label="إبراز الحواف للطباعة" density="compact" color="primary" hide-details @update:model-value="rebuildScene" />
        <v-checkbox v-model="autoRotate" label="دوران تلقائي" density="compact" color="indigo" hide-details />
        <v-spacer />
        <v-btn size="x-small" variant="tonal" color="primary" prepend-icon="mdi-magnify-plus-outline" @click="zoomCamera(0.85)">تقريب</v-btn>
        <v-btn size="x-small" variant="tonal" color="primary" prepend-icon="mdi-magnify-minus-outline" @click="zoomCamera(1.18)">تبعيد</v-btn>
        <v-btn size="x-small" variant="tonal" color="secondary" prepend-icon="mdi-restore" @click="resetCamera">إعادة الزاوية</v-btn>
      </div>

      <!-- Interactive Three.js 3D Viewport -->
      <div
        ref="viewportRef"
        class="three-viewport rounded-xl border"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointerleave="onPointerUp"
        @wheel.prevent="onWheel"
      ></div>

      <div class="text-caption text-medium-emphasis mt-2">
        اسحب بالماوس لتدوير المجسم أو الذرة بحرية بزاوية 360° واضبط التكبير حتى تصل للزاوية المثالية، ثم اضغط «التقاط صورة 300 DPI للطباعة» لحفظها بخلفية بيضاء نقية في أرشيف الدرس وإدراجها في السؤال.
      </div>
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">
        إلغاء
      </v-btn>
      <custom-btn
        type="save"
        label="التقاط صورة 300 DPI للطباعة وحفظها بالأرشيف"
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
import * as THREE from 'three'
import { uploadStudioImageToArchive } from '@/utils/mediaArchiveUpload'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  academicContext: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['update:modelValue', 'saved'])

const viewportRef = ref(null)
const categoryTab = ref('all')
const snapshotTitle = ref('مجسم ثلاثي الأبعاد (3D)')
const selectedModelKey = ref('atom_bohr_3d')
const renderStyle = ref('color') // 'color' | 'print_bw'
const showAxes = ref(true)
const showWireframeEdges = ref(true)
const autoRotate = ref(false)
const saving = ref(false)

const allModels = [
  // Atoms, Particles & Physics 3D
  { text: 'نموذج ذرة رذرفورد / بور 3D (نواة بروتونات ونيوترونات + مدارات إلكترونية)', value: 'atom_bohr_3d', cat: 'particles' },
  { text: 'ذرة الكربون C-12 ثلاثية الأبعاد (مستويات الطاقة K و L)', value: 'atom_carbon_3d', cat: 'particles' },
  { text: 'قضيب مغناطيسي N-S مع خطوط المجال المغناطيسي 3D', value: 'physics_magnet_3d', cat: 'particles' },
  { text: 'ثنائي القطب الكهربائي (+q / -q) مع خطوط المجال 3D', value: 'physics_dipole_3d', cat: 'particles' },

  // Molecules & Crystals 3D
  { text: 'جزيء Mn(CO)₆ ثماني الأوجه (كيمياء 3D)', value: 'mol_mnco6', cat: 'molecules' },
  { text: 'الشبكة البلورية لكلوريد الصوديوم NaCl (أيونات Na⁺ و Cl⁻)', value: 'crystal_nacl', cat: 'molecules' },
  { text: 'جزيء الميثان CH₄ رباعي الأوجه (زاوية 109.5°)', value: 'mol_ch4', cat: 'molecules' },
  { text: 'جزيء الأمونيا NH₃ هرم ثلاثي القاعدة (زاوية 107°)', value: 'mol_nh3', cat: 'molecules' },
  { text: 'جزيء الماء H₂O المنحني (زاوية 104.5°)', value: 'mol_h2o', cat: 'molecules' },
  { text: 'جزيء ثاني أكسيد الكربون CO₂ الخطي (O=C=O)', value: 'mol_co2', cat: 'molecules' },
  { text: 'حلقة البنزين C₆H₆ ثلاثية الأبعاد', value: 'mol_benzene', cat: 'molecules' },
  { text: 'جزيء الإيثانول C₂H₅OH ثلاثي الأبعاد', value: 'mol_ethanol', cat: 'molecules' },

  // Spatial Geometry Solids 3D
  { text: 'مكعب هندسي (هندسة فراغية)', value: 'geo_cube', cat: 'geometry' },
  { text: 'متوازي مستطيلات (هندسة فراغية)', value: 'geo_cuboid', cat: 'geometry' },
  { text: 'مخروط دائري قائم (هندسة فراغية)', value: 'geo_cone', cat: 'geometry' },
  { text: 'أسطوانة دائرية قائمة (هندسة فراغية)', value: 'geo_cylinder', cat: 'geometry' },
  { text: 'هرم رباعي منتظم (هندسة فراغية)', value: 'geo_pyramid', cat: 'geometry' },
  { text: 'هرم ثلاثي منتظم / رباعي الأوجه (Tetrahedron)', value: 'geo_tetrahedron', cat: 'geometry' },
  { text: 'منشور ثلاثي (هندسة / بصريات)', value: 'geo_prism', cat: 'geometry' },
  { text: 'منشور سداسي منتظم (هندسة فراغية)', value: 'geo_hex_prism', cat: 'geometry' },
  { text: 'كرة هندسية (هندسة فراغية)', value: 'geo_sphere', cat: 'geometry' },
  { text: 'حلقة هندسية ثلاثية الأبعاد (Torus)', value: 'geo_torus', cat: 'geometry' },
]

const filteredModelOptions = computed(() => {
  if (categoryTab.value === 'all') return allModels
  return allModels.filter((m) => m.cat === categoryTab.value)
})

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
let spherical = { theta: 0.65, phi: 1.15, radius: 5.5 }
let drag = null

function updateCameraPosition() {
  if (!camera) return
  camera.position.x = spherical.radius * Math.sin(spherical.phi) * Math.sin(spherical.theta)
  camera.position.y = spherical.radius * Math.cos(spherical.phi)
  camera.position.z = spherical.radius * Math.sin(spherical.phi) * Math.cos(spherical.theta)
  camera.lookAt(0, 0, 0)
}

function bwTone(colorHex) {
  if (colorHex === 0xef4444 || colorHex === 0xdc2626) return 0x334155
  if (colorHex === 0x2563eb || colorHex === 0x1d4ed8 || colorHex === 0x9333ea) return 0x475569
  if (colorHex === 0x16a34a || colorHex === 0x22c55e) return 0x94a3b8
  if (colorHex === 0x334155 || colorHex === 0x475569) return 0x1e293b
  return 0xe2e8f0
}

function addAtom(parent, pos, radius, colorHex) {
  const isBw = renderStyle.value === 'print_bw'
  const mat = new THREE.MeshStandardMaterial({
    color: isBw ? bwTone(colorHex) : colorHex,
    roughness: isBw ? 0.5 : 0.28,
    metalness: isBw ? 0.05 : 0.16,
  })
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 30, 30), mat)
  mesh.position.set(pos[0], pos[1], pos[2])
  parent.add(mesh)
  return mesh
}

function addBond(parent, p1, p2, radius = 0.08) {
  const v1 = new THREE.Vector3(...p1)
  const v2 = new THREE.Vector3(...p2)
  const dir = new THREE.Vector3().subVectors(v2, v1)
  const len = dir.length()
  const geom = new THREE.CylinderGeometry(radius, radius, len, 16)
  const mat = new THREE.MeshStandardMaterial({ color: renderStyle.value === 'print_bw' ? 0x1e293b : 0x64748b, roughness: 0.4 })
  const mesh = new THREE.Mesh(geom, mat)
  mesh.position.copy(v1).add(v2).multiplyScalar(0.5)
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize())
  parent.add(mesh)
}

function addDoubleBond(parent, p1, p2, offset = 0.11, radius = 0.06) {
  const v1 = new THREE.Vector3(...p1)
  const v2 = new THREE.Vector3(...p2)
  const dir = new THREE.Vector3().subVectors(v2, v1).normalize()
  const perp = new THREE.Vector3(0, 1, 0)
  if (Math.abs(dir.dot(perp)) > 0.9) perp.set(1, 0, 0)
  perp.cross(dir).normalize().multiplyScalar(offset)
  addBond(parent, v1.clone().add(perp).toArray(), v2.clone().add(perp).toArray(), radius)
  addBond(parent, v1.clone().sub(perp).toArray(), v2.clone().sub(perp).toArray(), radius)
}

function addOrbitalRing(parent, radius, rotX = 0, rotY = 0, rotZ = 0, electronAngles = [0]) {
  const group = new THREE.Group()
  group.rotation.set(rotX, rotY, rotZ)
  const ringGeom = new THREE.TorusGeometry(radius, 0.024, 12, 80)
  const ringMat = new THREE.MeshBasicMaterial({ color: renderStyle.value === 'print_bw' ? 0x334155 : 0x64748b })
  group.add(new THREE.Mesh(ringGeom, ringMat))
  electronAngles.forEach((ang) => {
    addAtom(group, [Math.cos(ang) * radius, Math.sin(ang) * radius, 0], 0.15, 0x2563eb)
  })
  parent.add(group)
}

function addGeometryMesh(parent, geometry) {
  const mat = renderStyle.value === 'print_bw'
    ? new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.85, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 })
    : new THREE.MeshStandardMaterial({ color: 0x3b82f6, opacity: 0.82, transparent: true, roughness: 0.35 })
  const mesh = new THREE.Mesh(geometry, mat)
  parent.add(mesh)
  if (showWireframeEdges.value) {
    const edges = new THREE.EdgesGeometry(geometry, 15)
    const line = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color: 0x0f172a }))
    parent.add(line)
  }
}

function clearGroupResources(group) {
  if (!group) return
  group.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose()
    if (obj.material) {
      if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose())
      else obj.material.dispose()
    }
  })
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
  const labelObj = allModels.find((m) => m.value === key)
  if (labelObj) snapshotTitle.value = labelObj.text

  if (showAxes.value) {
    const axes = new THREE.AxesHelper(2.7)
    rootGroup.add(axes)
  }

  // ── 1. ATOMS, PARTICLES & PHYSICS 3D ──
  if (key === 'atom_bohr_3d') {
    const nucOffsets = [
      [0.18, 0.12, 0.1], [-0.18, -0.1, 0.14], [0.1, -0.18, -0.12],
      [-0.14, 0.18, -0.12], [0, 0.02, 0.22], [0.02, -0.02, -0.22],
      [0.24, -0.08, 0.02], [-0.24, 0.08, 0.02],
    ]
    nucOffsets.forEach((p, idx) => {
      addAtom(rootGroup, p, 0.22, idx % 2 === 0 ? 0xef4444 : 0x94a3b8)
    })
    addOrbitalRing(rootGroup, 1.45, Math.PI / 3, 0.2, 0, [0.4, Math.PI + 0.4])
    addOrbitalRing(rootGroup, 1.85, -Math.PI / 3, 0.5, 0.3, [1.2, 3.4])
    addOrbitalRing(rootGroup, 2.2, Math.PI / 2.2, -0.6, 0.8, [2.1, 5.2])
  } else if (key === 'atom_carbon_3d') {
    // Carbon-12 nucleus cluster
    const nucPts = [
      [0.18, 0.15, 0.1], [-0.18, 0.15, -0.1], [0.15, -0.18, -0.12],
      [-0.15, -0.18, 0.12], [0, 0.24, 0], [0, -0.24, 0],
      [0.24, 0, 0], [-0.24, 0, 0], [0, 0, 0.24], [0, 0, -0.24],
    ]
    nucPts.forEach((p, idx) => addAtom(rootGroup, p, 0.2, idx % 2 === 0 ? 0xef4444 : 0x94a3b8))
    // K-shell (2 electrons) & L-shell (4 electrons)
    addOrbitalRing(rootGroup, 1.2, Math.PI / 2, 0, 0, [0, Math.PI])
    addOrbitalRing(rootGroup, 2.05, Math.PI / 2, 0, 0, [0, Math.PI / 2, Math.PI, (3 * Math.PI) / 2])
  } else if (key === 'physics_magnet_3d') {
    const nMat = new THREE.MeshStandardMaterial({ color: renderStyle.value === 'print_bw' ? 0x475569 : 0xdc2626, roughness: 0.4 })
    const sMat = new THREE.MeshStandardMaterial({ color: renderStyle.value === 'print_bw' ? 0xe2e8f0 : 0x2563eb, roughness: 0.4 })
    const nBox = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.65, 0.65), nMat)
    nBox.position.set(-0.7, 0, 0)
    const sBox = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.65, 0.65), sMat)
    sBox.position.set(0.7, 0, 0)
    rootGroup.add(nBox, sBox)
    if (showWireframeEdges.value) {
      const boxOutline = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(2.8, 0.65, 0.65)), new THREE.LineBasicMaterial({ color: 0x0f172a }))
      rootGroup.add(boxOutline)
    }
    // 3D Magnetic Dipole Field Lines around magnet
    const loopAngles = [0, Math.PI / 3, (2 * Math.PI) / 3, Math.PI, (4 * Math.PI) / 3, (5 * Math.PI) / 3]
    loopAngles.forEach((rotX) => {
      [1.35, 2.1].forEach((amp) => {
        const curve = new THREE.CubicBezierCurve3(
          new THREE.Vector3(-1.35, 0.1, 0),
          new THREE.Vector3(-1.8, amp, 0),
          new THREE.Vector3(1.8, amp, 0),
          new THREE.Vector3(1.35, 0.1, 0)
        )
        const geom = new THREE.TubeGeometry(curve, 36, 0.022, 8, false)
        const mesh = new THREE.Mesh(geom, new THREE.MeshBasicMaterial({ color: 0x0f172a }))
        mesh.rotation.x = rotX
        rootGroup.add(mesh)
      })
    })
  } else if (key === 'physics_dipole_3d') {
    addAtom(rootGroup, [-1.35, 0, 0], 0.42, 0xef4444) // +q
    addAtom(rootGroup, [1.35, 0, 0], 0.42, 0x2563eb) // -q
    addBond(rootGroup, [-1.35, 0, 0], [1.35, 0, 0], 0.03)
    const angles = [0, Math.PI / 4, Math.PI / 2, (3 * Math.PI) / 4, Math.PI, (5 * Math.PI) / 4, (3 * Math.PI) / 2, (7 * Math.PI) / 4]
    angles.forEach((rx) => {
      const curve = new THREE.CubicBezierCurve3(
        new THREE.Vector3(-1.35, 0, 0),
        new THREE.Vector3(-0.7, 1.55, 0),
        new THREE.Vector3(0.7, 1.55, 0),
        new THREE.Vector3(1.35, 0, 0)
      )
      const mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 32, 0.02, 8, false), new THREE.MeshBasicMaterial({ color: 0x334155 }))
      mesh.rotation.x = rx
      rootGroup.add(mesh)
    })

  // ── 2. MOLECULES & CRYSTALS 3D ──
  } else if (key === 'mol_mnco6') {
    addAtom(rootGroup, [0, 0, 0], 0.44, 0x9333ea)
    const dirs = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]
    dirs.forEach(([dx, dy, dz]) => {
      const cPos = [dx * 1.15, dy * 1.15, dz * 1.15]
      const oPos = [dx * 1.92, dy * 1.92, dz * 1.92]
      addAtom(rootGroup, cPos, 0.28, 0x475569)
      addAtom(rootGroup, oPos, 0.31, 0xef4444)
      addBond(rootGroup, [0, 0, 0], cPos, 0.085)
      addBond(rootGroup, cPos, oPos, 0.11)
    })
  } else if (key === 'crystal_nacl') {
    const step = 1.05
    for (let x = -1; x <= 1; x++) {
      for (let y = -1; y <= 1; y++) {
        for (let z = -1; z <= 1; z++) {
          const isNa = (x + y + z + 6) % 2 === 0
          const p = [x * step, y * step, z * step]
          addAtom(rootGroup, p, isNa ? 0.22 : 0.34, isNa ? 0x9333ea : 0x16a34a)
          if (x < 1) addBond(rootGroup, p, [(x + 1) * step, y * step, z * step], 0.04)
          if (y < 1) addBond(rootGroup, p, [x * step, (y + 1) * step, z * step], 0.04)
          if (z < 1) addBond(rootGroup, p, [x * step, y * step, (z + 1) * step], 0.04)
        }
      }
    }
  } else if (key === 'mol_ch4') {
    addAtom(rootGroup, [0, 0, 0], 0.42, 0x334155)
    const verts = [[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]]
    verts.forEach(([x, y, z]) => {
      const p = [x * 0.92, y * 0.92, z * 0.92]
      addAtom(rootGroup, p, 0.28, 0xe2e8f0)
      addBond(rootGroup, [0, 0, 0], p)
    })
  } else if (key === 'mol_nh3') {
    const nPos = [0, 0.45, 0]
    addAtom(rootGroup, nPos, 0.42, 0x2563eb)
    for (let i = 0; i < 3; i++) {
      const ang = (Math.PI * 2 * i) / 3
      const hPos = [Math.cos(ang) * 1.15, -0.35, Math.sin(ang) * 1.15]
      addAtom(rootGroup, hPos, 0.27, 0xe2e8f0)
      addBond(rootGroup, nPos, hPos)
    }
  } else if (key === 'mol_h2o') {
    addAtom(rootGroup, [0, 0.3, 0], 0.46, 0xef4444)
    const h1 = [-1.05, -0.45, 0]
    const h2 = [1.05, -0.45, 0]
    addAtom(rootGroup, h1, 0.3, 0xe2e8f0)
    addAtom(rootGroup, h2, 0.3, 0xe2e8f0)
    addBond(rootGroup, [0, 0.3, 0], h1)
    addBond(rootGroup, [0, 0.3, 0], h2)
  } else if (key === 'mol_co2') {
    const c = [0, 0, 0]
    const o1 = [-1.45, 0, 0]
    const o2 = [1.45, 0, 0]
    addAtom(rootGroup, c, 0.4, 0x334155)
    addAtom(rootGroup, o1, 0.38, 0xef4444)
    addAtom(rootGroup, o2, 0.38, 0xef4444)
    addDoubleBond(rootGroup, c, o1)
    addDoubleBond(rootGroup, c, o2)
  } else if (key === 'mol_benzene') {
    const rC = 1.25
    const rH = 2.1
    const cPts = []
    for (let i = 0; i < 6; i++) {
      const ang = (Math.PI * 2 * i) / 6
      const c = [Math.cos(ang) * rC, 0, Math.sin(ang) * rC]
      const h = [Math.cos(ang) * rH, 0, Math.sin(ang) * rH]
      cPts.push(c)
      addAtom(rootGroup, c, 0.3, 0x334155)
      addAtom(rootGroup, h, 0.21, 0xe2e8f0)
      addBond(rootGroup, c, h, 0.065)
    }
    for (let i = 0; i < 6; i++) {
      if (i % 2 === 0) addDoubleBond(rootGroup, cPts[i], cPts[(i + 1) % 6], 0.08, 0.055)
      else addBond(rootGroup, cPts[i], cPts[(i + 1) % 6], 0.08)
    }
  } else if (key === 'mol_ethanol') {
    const c1 = [-1.1, -0.25, 0]
    const c2 = [0.2, 0.3, 0]
    const o = [1.35, -0.35, 0]
    const ho = [2.05, 0.2, 0]
    addAtom(rootGroup, c1, 0.38, 0x334155)
    addAtom(rootGroup, c2, 0.38, 0x334155)
    addAtom(rootGroup, o, 0.36, 0xef4444)
    addAtom(rootGroup, ho, 0.24, 0xe2e8f0)
    addBond(rootGroup, c1, c2)
    addBond(rootGroup, c2, o)
    addBond(rootGroup, o, ho)
    const hs1 = [[-1.95, 0.2, 0], [-1.15, -0.95, 0.72], [-1.15, -0.95, -0.72]]
    const hs2 = [[0.25, 1.0, 0.72], [0.25, 1.0, -0.72]]
    hs1.forEach((h) => { addAtom(rootGroup, h, 0.24, 0xe2e8f0); addBond(rootGroup, c1, h, 0.065) })
    hs2.forEach((h) => { addAtom(rootGroup, h, 0.24, 0xe2e8f0); addBond(rootGroup, c2, h, 0.065) })

  // ── 3. SPATIAL GEOMETRY SOLIDS 3D ──
  } else if (key === 'geo_cube') {
    addGeometryMesh(rootGroup, new THREE.BoxGeometry(2.1, 2.1, 2.1))
  } else if (key === 'geo_cuboid') {
    addGeometryMesh(rootGroup, new THREE.BoxGeometry(2.8, 1.5, 1.8))
  } else if (key === 'geo_cone') {
    addGeometryMesh(rootGroup, new THREE.ConeGeometry(1.3, 2.5, 40))
  } else if (key === 'geo_cylinder') {
    addGeometryMesh(rootGroup, new THREE.CylinderGeometry(1.1, 1.1, 2.4, 40))
  } else if (key === 'geo_pyramid') {
    addGeometryMesh(rootGroup, new THREE.ConeGeometry(1.5, 2.3, 4))
  } else if (key === 'geo_tetrahedron') {
    addGeometryMesh(rootGroup, new THREE.TetrahedronGeometry(1.75))
  } else if (key === 'geo_prism') {
    addGeometryMesh(rootGroup, new THREE.CylinderGeometry(1.25, 1.25, 2.4, 3))
  } else if (key === 'geo_hex_prism') {
    addGeometryMesh(rootGroup, new THREE.CylinderGeometry(1.25, 1.25, 2.3, 6))
  } else if (key === 'geo_sphere') {
    addGeometryMesh(rootGroup, new THREE.SphereGeometry(1.45, 28, 20))
  } else if (key === 'geo_torus') {
    addGeometryMesh(rootGroup, new THREE.TorusGeometry(1.2, 0.45, 20, 48))
  }
}

function initThree() {
  const container = viewportRef.value
  if (!container) return
  disposeThree()

  const w = container.clientWidth || 860
  const h = 370

  scene = new THREE.Scene()
  scene.background = new THREE.Color(0xffffff)

  camera = new THREE.PerspectiveCamera(42, w / h, 0.1, 100)
  updateCameraPosition()

  renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.setSize(w, h)
  container.innerHTML = ''
  container.appendChild(renderer.domElement)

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
    if (renderer && scene && camera) {
      renderer.render(scene, camera)
    }
  }
  animate()
}

function disposeThree() {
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
      await nextTick()
      setTimeout(initThree, 60)
    } else {
      disposeThree()
    }
  }
)

onBeforeUnmount(disposeThree)

function onPointerDown(evt) {
  drag = { x: evt.clientX, y: evt.clientY, theta: spherical.theta, phi: spherical.phi }
}
function onPointerMove(evt) {
  if (!drag) return
  spherical.theta = drag.theta - (evt.clientX - drag.x) * 0.008
  spherical.phi = Math.max(0.15, Math.min(Math.PI - 0.15, drag.phi - (evt.clientY - drag.y) * 0.008))
  updateCameraPosition()
}
function onPointerUp() {
  drag = null
}
function onWheel(evt) {
  zoomCamera(evt.deltaY > 0 ? 1.08 : 0.92)
}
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

    camera.aspect = 1800 / 1200
    camera.updateProjectionMatrix()
    renderer.setSize(1800, 1200, false)
    renderer.render(scene, camera)

    const blob = await new Promise((resolve) => renderer.domElement.toBlob(resolve, 'image/png', 1.0))

    camera.aspect = oldAspect
    camera.updateProjectionMatrix()
    renderer.setSize(oldW / (renderer.getPixelRatio() || 1), oldH / (renderer.getPixelRatio() || 1), false)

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
.three-viewport {
  width: 100%;
  height: 370px;
  background: #ffffff;
  overflow: hidden;
  cursor: grab;
  user-select: none;
}
.three-viewport:active {
  cursor: grabbing;
}
</style>
