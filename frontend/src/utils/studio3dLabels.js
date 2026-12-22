/**
 * 3D Studio Model Catalog, Crisp Canvas Sprite Labels & 300 DPI Print Legend Compositor (100% Offline).
 * Keeps Studio3DDialog.vue concise and guarantees every exported image is crystal-clear for exam papers.
 */
import * as THREE from 'three'

export const STUDIO_3D_MODELS = [
  // Atoms, Particles & Physics 3D
  { text: 'ذرة رذرفورد / بور 3D', fullTitle: 'نموذج ذرة رذرفورد / بور ثلاثي الأبعاد', value: 'atom_bohr_3d', cat: 'particles' },
  { text: 'ذرة الكربون C-12 (مستويات K, L)', fullTitle: 'ذرة الكربون C-12 (مستويات الطاقة K و L)', value: 'atom_carbon_3d', cat: 'particles' },
  { text: 'قضيب مغناطيسي N-S والمجال', fullTitle: 'قضيب مغناطيسي N-S مع خطوط المجال', value: 'physics_magnet_3d', cat: 'particles' },
  { text: 'ثنائي القطب الكهربائي (+q / -q)', fullTitle: 'ثنائي القطب الكهربائي (+q / -q)', value: 'physics_dipole_3d', cat: 'particles' },

  // Molecules & Crystals 3D
  { text: 'جزيء Mn(CO)₆ ثماني الأوجه', fullTitle: 'جزيء Mn(CO)₆ ثماني الأوجه', value: 'mol_mnco6', cat: 'molecules' },
  { text: 'بلورة كلوريد الصوديوم NaCl', fullTitle: 'الشبكة البلورية لكلوريد الصوديوم NaCl', value: 'crystal_nacl', cat: 'molecules' },
  { text: 'جزيء الميثان CH₄ (109.5°)', fullTitle: 'جزيء الميثان CH₄ رباعي الأوجه (109.5°)', value: 'mol_ch4', cat: 'molecules' },
  { text: 'جزيء الأمونيا NH₃ (107°)', fullTitle: 'جزيء الأمونيا NH₃ هرم ثلاثي القاعدة (107°)', value: 'mol_nh3', cat: 'molecules' },
  { text: 'جزيء الماء H₂O (104.5°)', fullTitle: 'جزيء الماء H₂O المنحني (104.5°)', value: 'mol_h2o', cat: 'molecules' },
  { text: 'ثاني أكسيد الكربون CO₂ (خطي)', fullTitle: 'جزيء ثاني أكسيد الكربون CO₂ الخطي (O=C=O)', value: 'mol_co2', cat: 'molecules' },
  { text: 'حلقة البنزين C₆H₆', fullTitle: 'حلقة البنزين العطرية C₆H₆', value: 'mol_benzene', cat: 'molecules' },
  { text: 'جزيء الإيثانول C₂H₅OH', fullTitle: 'جزيء الإيثانول C₂H₅OH', value: 'mol_ethanol', cat: 'molecules' },

  // Spatial Geometry Solids 3D
  { text: 'مكعب هندسي', fullTitle: 'مكعب هندسي (هندسة فراغية)', value: 'geo_cube', cat: 'geometry' },
  { text: 'متوازي مستطيلات', fullTitle: 'متوازي مستطيلات (هندسة فراغية)', value: 'geo_cuboid', cat: 'geometry' },
  { text: 'مخروط دائري قائم', fullTitle: 'مخروط دائري قائم', value: 'geo_cone', cat: 'geometry' },
  { text: 'أسطوانة دائرية قائمة', fullTitle: 'أسطوانة دائرية قائمة', value: 'geo_cylinder', cat: 'geometry' },
  { text: 'هرم رباعي منتظم', fullTitle: 'هرم رباعي منتظم', value: 'geo_pyramid', cat: 'geometry' },
  { text: 'رباعي الأوجه (Tetrahedron)', fullTitle: 'هرم ثلاثي منتظم (رباعي الأوجه)', value: 'geo_tetrahedron', cat: 'geometry' },
  { text: 'منشور ثلاثي', fullTitle: 'منشور ثلاثي (هندسة / بصريات)', value: 'geo_prism', cat: 'geometry' },
  { text: 'منشور سداسي منتظم', fullTitle: 'منشور سداسي منتظم', value: 'geo_hex_prism', cat: 'geometry' },
  { text: 'كرة هندسية', fullTitle: 'كرة هندسية ثلاثية الأبعاد', value: 'geo_sphere', cat: 'geometry' },
  { text: 'حلقة هندسية (Torus)', fullTitle: 'حلقة هندسية ثلاثية الأبعاد (Torus)', value: 'geo_torus', cat: 'geometry' },
]

const LEGEND_MAP = {
  atom_bohr_3d: [
    { label: 'بروتون (p⁺)', color: '#ef4444', bw: '#334155', shape: 'dot' },
    { label: 'نيوترون (n⁰)', color: '#94a3b8', bw: '#cbd5e1', shape: 'dot' },
    { label: 'إلكترون (e⁻)', color: '#2563eb', bw: '#475569', shape: 'dot' },
    { label: 'مدار إلكتروني', color: '#64748b', bw: '#334155', shape: 'ring' },
  ],
  atom_carbon_3d: [
    { label: 'بروتون (p⁺)', color: '#ef4444', bw: '#334155', shape: 'dot' },
    { label: 'نيوترون (n⁰)', color: '#94a3b8', bw: '#cbd5e1', shape: 'dot' },
    { label: 'إلكترون (e⁻)', color: '#2563eb', bw: '#475569', shape: 'dot' },
    { label: 'مستويات الطاقة K (2e⁻) و L (4e⁻)', color: '#64748b', bw: '#334155', shape: 'ring' },
  ],
  physics_magnet_3d: [
    { label: 'القطب الشمالي (N)', color: '#dc2626', bw: '#475569', shape: 'square' },
    { label: 'القطب الجنوبي (S)', color: '#2563eb', bw: '#e2e8f0', shape: 'square' },
    { label: 'خطوط المجال المغناطيسي', color: '#0f172a', bw: '#0f172a', shape: 'line' },
  ],
  physics_dipole_3d: [
    { label: 'شحنة موجبة (+q)', color: '#ef4444', bw: '#334155', shape: 'dot' },
    { label: 'شحنة سالبة (−q)', color: '#2563eb', bw: '#475569', shape: 'dot' },
    { label: 'خطوط المجال الكهربائي', color: '#334155', bw: '#334155', shape: 'line' },
  ],
  mol_mnco6: [
    { label: 'منغنيز (Mn)', color: '#9333ea', bw: '#475569', shape: 'dot' },
    { label: 'كربون (C)', color: '#475569', bw: '#1e293b', shape: 'dot' },
    { label: 'أكسجين (O)', color: '#ef4444', bw: '#334155', shape: 'dot' },
  ],
  crystal_nacl: [
    { label: 'أيون الصوديوم (Na⁺)', color: '#9333ea', bw: '#475569', shape: 'dot' },
    { label: 'أيون الكلوريد (Cl⁻)', color: '#16a34a', bw: '#94a3b8', shape: 'dot' },
  ],
  mol_ch4: [
    { label: 'كربون (C)', color: '#334155', bw: '#1e293b', shape: 'dot' },
    { label: 'هيدروجين (H)', color: '#e2e8f0', bw: '#e2e8f0', shape: 'dot' },
    { label: 'زاوية الرابطة: 109.5°', color: '#64748b', bw: '#334155', shape: 'line' },
  ],
  mol_nh3: [
    { label: 'نيتروجين (N)', color: '#2563eb', bw: '#475569', shape: 'dot' },
    { label: 'هيدروجين (H)', color: '#e2e8f0', bw: '#e2e8f0', shape: 'dot' },
    { label: 'زاوية الرابطة: 107°', color: '#64748b', bw: '#334155', shape: 'line' },
  ],
  mol_h2o: [
    { label: 'أكسجين (O)', color: '#ef4444', bw: '#334155', shape: 'dot' },
    { label: 'هيدروجين (H)', color: '#e2e8f0', bw: '#e2e8f0', shape: 'dot' },
    { label: 'زاوية الرابطة: 104.5°', color: '#64748b', bw: '#334155', shape: 'line' },
  ],
  mol_co2: [
    { label: 'كربون (C)', color: '#334155', bw: '#1e293b', shape: 'dot' },
    { label: 'أكسجين (O)', color: '#ef4444', bw: '#334155', shape: 'dot' },
    { label: 'رابطة تساهمية مزدوجة (180°)', color: '#64748b', bw: '#334155', shape: 'line' },
  ],
  mol_benzene: [
    { label: 'كربون (C)', color: '#334155', bw: '#1e293b', shape: 'dot' },
    { label: 'هيدروجين (H)', color: '#e2e8f0', bw: '#e2e8f0', shape: 'dot' },
    { label: 'حلقة عطرية C₆H₆', color: '#64748b', bw: '#334155', shape: 'ring' },
  ],
  mol_ethanol: [
    { label: 'كربون (C)', color: '#334155', bw: '#1e293b', shape: 'dot' },
    { label: 'أكسجين (O)', color: '#ef4444', bw: '#334155', shape: 'dot' },
    { label: 'هيدروجين (H)', color: '#e2e8f0', bw: '#e2e8f0', shape: 'dot' },
  ],
  geo_cube: [{ label: '6 أوجه مربعة • 12 حرفاً • 8 رؤوس', color: '#3b82f6', bw: '#0f172a', shape: 'square' }],
  geo_cuboid: [{ label: '6 أوجه مستطيلة • 12 حرفاً • 8 رؤوس', color: '#3b82f6', bw: '#0f172a', shape: 'square' }],
  geo_cone: [{ label: 'مخروط قائم • قاعدة دائرية + رأس', color: '#3b82f6', bw: '#0f172a', shape: 'ring' }],
  geo_cylinder: [{ label: 'أسطوانة قائمة • قاعدتان دائريتان متوازيتان', color: '#3b82f6', bw: '#0f172a', shape: 'ring' }],
  geo_pyramid: [{ label: 'هرم رباعي • قاعدة مربعة + 4 أوجه مثلثة', color: '#3b82f6', bw: '#0f172a', shape: 'square' }],
  geo_tetrahedron: [{ label: 'رباعي الأوجه • 4 أوجه مثلثة • 6 أحرف', color: '#3b82f6', bw: '#0f172a', shape: 'square' }],
  geo_prism: [{ label: 'منشور ثلاثي • قاعدتان مثلثتان متوازيتان', color: '#3b82f6', bw: '#0f172a', shape: 'square' }],
  geo_hex_prism: [{ label: 'منشور سداسي • قاعدتان سداسيتان', color: '#3b82f6', bw: '#0f172a', shape: 'square' }],
  geo_sphere: [{ label: 'كرة • جميع نقاط السطح متساوية البُعد عن المركز', color: '#3b82f6', bw: '#0f172a', shape: 'dot' }],
  geo_torus: [{ label: 'حلقة فراغية (Torus)', color: '#3b82f6', bw: '#0f172a', shape: 'ring' }],
}

export function getModelLegend(modelKey, isBw = false, customElement = null) {
  if (modelKey === 'atom_dynamic_3d' && customElement) {
    const letters = ['K', 'L', 'M', 'N', 'O', 'P', 'Q']
    const shellText = (customElement.shells || []).map((c, i) => `${letters[i] || i + 1}=${c}`).join(' , ')
    return [
      { label: `بروتون (${customElement.number}p⁺)`, color: isBw ? '#334155' : '#ef4444', shape: 'dot' },
      { label: `نيوترون (${customElement.neutrons}n⁰)`, color: isBw ? '#cbd5e1' : '#94a3b8', shape: 'dot' },
      { label: 'إلكترون (e⁻)', color: isBw ? '#475569' : '#2563eb', shape: 'dot' },
      { label: `مستويات الطاقة: ${shellText}`, color: isBw ? '#334155' : '#64748b', shape: 'ring' },
    ]
  }
  const items = LEGEND_MAP[modelKey] || []
  return items.map((item) => ({
    label: item.label,
    color: isBw ? item.bw : item.color,
    shape: item.shape,
  }))
}

export function createTextLabelSprite(
  text,
  { color = '#0f172a', bg = '#ffffff', border = '#334155', scale = 0.28 } = {}
) {
  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d')
  const fontSize = 72
  const fontSpec = `700 ${fontSize}px Tajawal, Arial, sans-serif`
  ctx.font = fontSpec
  const padX = 38
  const padY = 20
  const measured = ctx.measureText(text)
  const w = Math.ceil(measured.width + padX * 2)
  const h = fontSize + padY * 2 + 10
  canvas.width = w
  canvas.height = h

  ctx.font = fontSpec
  ctx.direction = 'rtl'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'

  // Crisp rounded badge
  const r = Math.min(28, h / 2)
  ctx.fillStyle = bg
  ctx.strokeStyle = border
  ctx.lineWidth = 6
  ctx.beginPath()
  ctx.moveTo(r, 4)
  ctx.lineTo(w - r, 4)
  ctx.quadraticCurveTo(w - 4, 4, w - 4, r)
  ctx.lineTo(w - 4, h - r)
  ctx.quadraticCurveTo(w - 4, h - 4, w - r, h - 4)
  ctx.lineTo(r, h - 4)
  ctx.quadraticCurveTo(4, h - 4, 4, h - r)
  ctx.lineTo(4, r)
  ctx.quadraticCurveTo(4, 4, r, 4)
  ctx.closePath()
  ctx.fill()
  ctx.stroke()

  ctx.fillStyle = color
  ctx.fillText(text, w / 2, h / 2 + 3)

  const tex = new THREE.CanvasTexture(canvas)
  tex.anisotropy = 4
  tex.needsUpdate = true
  const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false, depthWrite: false })
  const sprite = new THREE.Sprite(mat)
  const aspect = w / h
  sprite.scale.set(scale * aspect, scale, 1)
  sprite.renderOrder = 999
  return sprite
}

export function addAxesLabels(parent, len = 2.95) {
  const specs = [
    ['X', [len, 0, 0], '#dc2626'],
    ['Y', [0, len, 0], '#16a34a'],
    ['Z', [0, 0, len], '#2563eb'],
  ]
  specs.forEach(([txt, pos, color]) => {
    const s = createTextLabelSprite(txt, { color, border: color, scale: 0.34 })
    s.position.set(pos[0], pos[1], pos[2])
    parent.add(s)
  })
}

function putLabel(parent, text, pos, opts = {}) {
  const s = createTextLabelSprite(text, opts)
  s.position.set(pos[0], pos[1], pos[2])
  parent.add(s)
}

export function addModelLabels(parent, key, isBw = false, customElement = null) {
  const cRed = isBw ? '#1e293b' : '#dc2626'
  const cBlue = isBw ? '#334155' : '#1d4ed8'
  const cSlate = '#334155'
  const cPurple = isBw ? '#334155' : '#7e22ce'
  const cGreen = isBw ? '#334155' : '#15803d'

  if (key === 'atom_dynamic_3d' && customElement) {
    const letters = ['K', 'L', 'M', 'N', 'O', 'P', 'Q']
    const shells = customElement.shells || []
    putLabel(parent, `نواة ${customElement.symbol} (${customElement.number}p⁺)`, [0, 0.72, 0], { color: cRed, border: cRed, scale: 0.28 })
    const maxR = 2.4
    const minR = 1.0
    const step = shells.length > 1 ? (maxR - minR) / (shells.length - 1) : 0
    shells.forEach((cnt, idx) => {
      const r = shells.length === 1 ? 1.45 : minR + idx * step
      const side = idx % 2 === 0 ? 1 : -1
      putLabel(parent, `${letters[idx] || idx + 1} (${cnt}e⁻)`, [side * (r + 0.42), idx * 0.25 + 0.32, 0], {
        color: idx === 0 ? cBlue : cSlate,
        border: idx === 0 ? cBlue : '#475569',
        scale: 0.21,
      })
    })
  } else if (key === 'atom_bohr_3d') {
    putLabel(parent, 'النواة (p⁺ + n⁰)', [0, 0.72, 0], { color: cRed, border: cRed, scale: 0.28 })
    putLabel(parent, 'e⁻', [1.55, 1.48, 0.25], { color: cBlue, border: cBlue, scale: 0.25 })
    putLabel(parent, 'مدار إلكتروني', [-2.55, -0.35, 0.25], { color: cSlate, border: '#475569', scale: 0.25 })
  } else if (key === 'atom_carbon_3d') {
    putLabel(parent, 'نواة C-12', [0, 0.68, 0], { color: cRed, border: cRed, scale: 0.27 })
    putLabel(parent, 'مستوى K', [1.35, 0.28, 0], { color: cBlue, border: cBlue, scale: 0.24 })
    putLabel(parent, 'مستوى L', [2.28, 0.28, 0], { color: cSlate, border: '#475569', scale: 0.24 })
  } else if (key === 'physics_magnet_3d') {
    putLabel(parent, 'شمالي (N)', [-0.82, 0.78, 0], { color: cRed, border: cRed, scale: 0.27 })
    putLabel(parent, 'جنوبي (S)', [0.82, 0.78, 0], { color: cBlue, border: cBlue, scale: 0.27 })
  } else if (key === 'physics_dipole_3d') {
    putLabel(parent, '+q', [-1.35, 0.78, 0], { color: cRed, border: cRed, scale: 0.38 })
    putLabel(parent, '−q', [1.35, 0.78, 0], { color: cBlue, border: cBlue, scale: 0.38 })
  } else if (key === 'mol_mnco6') {
    putLabel(parent, 'Mn', [0, 0.72, 0], { color: cPurple, border: cPurple, scale: 0.36 })
    putLabel(parent, 'C', [1.15, 0.56, 0], { color: cSlate, border: cSlate, scale: 0.32 })
    putLabel(parent, 'O', [1.92, 0.6, 0], { color: cRed, border: cRed, scale: 0.32 })
  } else if (key === 'crystal_nacl') {
    putLabel(parent, 'Na⁺', [1.05, 1.55, 1.05], { color: cPurple, border: cPurple, scale: 0.36 })
    putLabel(parent, 'Cl⁻', [0, 1.55, 1.05], { color: cGreen, border: cGreen, scale: 0.36 })
  } else if (key === 'mol_ch4') {
    putLabel(parent, 'C', [0, 0.68, 0], { color: cSlate, border: cSlate, scale: 0.34 })
    putLabel(parent, 'H', [1.08, 1.28, 1.08], { color: cSlate, border: '#64748b', scale: 0.32 })
    putLabel(parent, 'H', [-1.08, 1.28, -1.08], { color: cSlate, border: '#64748b', scale: 0.32 })
  } else if (key === 'mol_nh3') {
    putLabel(parent, 'N', [0, 1.08, 0], { color: cBlue, border: cBlue, scale: 0.36 })
    putLabel(parent, 'H', [1.28, -0.78, 0], { color: cSlate, border: '#64748b', scale: 0.32 })
    putLabel(parent, 'H', [-0.65, -0.78, 1.15], { color: cSlate, border: '#64748b', scale: 0.32 })
  } else if (key === 'mol_h2o') {
    putLabel(parent, 'O', [0, 0.98, 0], { color: cRed, border: cRed, scale: 0.36 })
    putLabel(parent, 'H', [-1.15, -0.98, 0], { color: cSlate, border: '#64748b', scale: 0.34 })
    putLabel(parent, 'H', [1.15, -0.98, 0], { color: cSlate, border: '#64748b', scale: 0.34 })
  } else if (key === 'mol_co2') {
    putLabel(parent, 'O', [-1.45, 0.68, 0], { color: cRed, border: cRed, scale: 0.36 })
    putLabel(parent, 'C', [0, 0.72, 0], { color: cSlate, border: cSlate, scale: 0.36 })
    putLabel(parent, 'O', [1.45, 0.68, 0], { color: cRed, border: cRed, scale: 0.36 })
  } else if (key === 'mol_benzene') {
    putLabel(parent, 'C', [1.25, 0.56, 0], { color: cSlate, border: cSlate, scale: 0.32 })
    putLabel(parent, 'H', [2.15, 0.48, 0], { color: cSlate, border: '#64748b', scale: 0.32 })
  } else if (key === 'mol_ethanol') {
    putLabel(parent, 'C', [-1.1, 0.38, 0], { color: cSlate, border: cSlate, scale: 0.32 })
    putLabel(parent, 'C', [0.2, 0.92, 0], { color: cSlate, border: cSlate, scale: 0.32 })
    putLabel(parent, 'O', [1.35, -0.98, 0], { color: cRed, border: cRed, scale: 0.32 })
    putLabel(parent, 'H', [2.25, 0.58, 0], { color: cSlate, border: '#64748b', scale: 0.32 })
  } else if (key === 'geo_cone' || key === 'geo_pyramid') {
    putLabel(parent, 'القمة', [0, 1.55, 0], { color: cSlate, border: cSlate, scale: 0.32 })
    putLabel(parent, 'القاعدة', [0, -1.55, 0], { color: cSlate, border: cSlate, scale: 0.32 })
  } else if (key === 'geo_cylinder') {
    putLabel(parent, 'القاعدة العليا', [0, 1.55, 0], { color: cSlate, border: cSlate, scale: 0.32 })
    putLabel(parent, 'الارتفاع h', [1.55, 0, 0], { color: cSlate, border: cSlate, scale: 0.32 })
  } else if (key === 'geo_sphere') {
    putLabel(parent, 'المركز O', [0, 0, 0], { color: cSlate, border: cSlate, scale: 0.32 })
    putLabel(parent, 'r', [0.95, 0.45, 0], { color: cBlue, border: cBlue, scale: 0.3 })
  }
}

/**
 * Composites the high-resolution WebGL render with an optional crisp bottom Legend bar
 * so the exported 300 DPI PNG is 100% print-ready for official exams.
 */
export async function composite300DpiWithLegend(webglCanvas, { legendItems = [], showLegend = true } = {}) {
  const width = 1800
  const sceneHeight = 1200
  const legendHeight = showLegend && legendItems.length ? 116 : 0

  const out = document.createElement('canvas')
  out.width = width
  out.height = sceneHeight + legendHeight
  const ctx = out.getContext('2d')

  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, out.width, out.height)
  ctx.drawImage(webglCanvas, 0, 0, width, sceneHeight)

  if (legendHeight > 0) {
    ctx.strokeStyle = '#cbd5e1'
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.moveTo(48, sceneHeight + 1)
    ctx.lineTo(width - 48, sceneHeight + 1)
    ctx.stroke()

    ctx.direction = 'rtl'
    ctx.textBaseline = 'middle'
    ctx.font = '700 28px Tajawal, Arial, sans-serif'
    const cy = sceneHeight + legendHeight / 2

    const itemWidths = legendItems.map((it) => ctx.measureText(it.label).width + 66)
    const totalW = itemWidths.reduce((a, b) => a + b, 0) + (legendItems.length - 1) * 34
    let cursorX = (width + totalW) / 2

    legendItems.forEach((it, idx) => {
      const swatchX = cursorX - 18
      ctx.fillStyle = it.color
      ctx.strokeStyle = '#0f172a'
      ctx.lineWidth = 2.5

      if (it.shape === 'dot') {
        ctx.beginPath()
        ctx.arc(swatchX, cy, 13, 0, Math.PI * 2)
        ctx.fill()
        ctx.stroke()
      } else if (it.shape === 'square') {
        ctx.fillRect(swatchX - 12, cy - 12, 24, 24)
        ctx.strokeRect(swatchX - 12, cy - 12, 24, 24)
      } else if (it.shape === 'ring') {
        ctx.strokeStyle = it.color
        ctx.lineWidth = 4
        ctx.beginPath()
        ctx.arc(swatchX, cy, 12, 0, Math.PI * 2)
        ctx.stroke()
      } else {
        ctx.strokeStyle = it.color
        ctx.lineWidth = 4
        ctx.beginPath()
        ctx.moveTo(swatchX - 16, cy)
        ctx.lineTo(swatchX + 16, cy)
        ctx.stroke()
      }

      ctx.fillStyle = '#0f172a'
      ctx.textAlign = 'right'
      ctx.fillText(it.label, swatchX - 24, cy + 2)
      cursorX -= itemWidths[idx] + 34
    })
  }

  return new Promise((resolve) => out.toBlob(resolve, 'image/png', 1.0))
}
