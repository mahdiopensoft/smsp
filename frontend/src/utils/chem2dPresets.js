/**
 * Chemically Accurate 2D Structural Presets (100% Offline — ACS-Inspired Bond Angles).
 * Aromatic rings use EITHER clean single-bond hexagon + solid inscribed ring OR alternating Kekulé bonds — NEVER both.
 */

export const CHEM_ATOM_PALETTE = [
  'C', 'H', 'O', 'N', 'S', 'P', 'Cl', 'Br', 'F', 'OH', 'CH₃', 'CH₂', 'COOH', 'NH₂', 'NO₂', 'CHO', 'CN', 'SO₃H',
]

export const CHEM_PRESET_OPTIONS = [
  { text: 'البنزين — C₆H₆', value: 'benzene' },
  { text: 'الفينول — C₆H₅OH', value: 'phenol' },
  { text: 'الطولوين — C₆H₅CH₃', value: 'toluene' },
  { text: 'حمض البنزويك — C₆H₅COOH', value: 'benzoic_acid' },
  { text: 'الأنيلين — C₆H₅NH₂', value: 'aniline' },
  { text: 'النيتروبنزين — C₆H₅NO₂', value: 'nitrobenzene' },
  { text: 'حمض الأسيتيك — CH₃COOH', value: 'acetic_acid' },
  { text: 'الإيثانول — CH₃CH₂OH', value: 'ethanol' },
  { text: 'الأسيتالدهيد — CH₃CHO', value: 'acetaldehyde' },
  { text: 'الأسيتون — CH₃COCH₃', value: 'acetone' },
  { text: 'خلات الإيثيل — CH₃COOC₂H₅', value: 'ethyl_acetate' },
  { text: 'الإيثين — H₂C=CH₂', value: 'ethene' },
  { text: 'الأسيتيلين — H-C≡C-H', value: 'acetylene' },
  { text: 'حمض الكبريتيك — H₂SO₄', value: 'h2so4' },
  { text: 'حلقة الجلوكوز — C₆H₁₂O₆', value: 'glucose_ring' },
  { text: 'الماء — H₂O', value: 'water' },
  { text: 'ثاني أكسيد الكربون — CO₂', value: 'co2' },
]

export function getAtomColor(lbl, isBw = false) {
  if (isBw) return '#0f172a'
  if (lbl.startsWith('O')) return '#b91c1c'
  if (lbl.startsWith('N')) return '#1d4ed8'
  if (lbl === 'Cl' || lbl === 'Br' || lbl === 'F') return '#047857'
  if (lbl === 'S' || lbl === 'SO₃H') return '#b45309'
  if (lbl === 'P') return '#7c2d12'
  return '#0f172a'
}

export function buildRingGeometry(sides, { aromatic = false, kekule = false, cx = 350, cy = 205, radius = 68, nextId }) {
  const atoms = []
  const bonds = []
  const ringCircles = []
  const ids = []
  for (let i = 0; i < sides; i++) {
    const ang = (Math.PI * 2 * i) / sides - Math.PI / 2
    const id = nextId()
    atoms.push({
      id,
      label: 'C',
      hideLabel: true,
      charge: '',
      x: Math.round(cx + Math.cos(ang) * radius),
      y: Math.round(cy + Math.sin(ang) * radius),
    })
    ids.push(id)
  }
  for (let i = 0; i < sides; i++) {
    bonds.push({
      id: nextId(),
      from: ids[i],
      to: ids[(i + 1) % sides],
      // Never draw BOTH alternating double bonds AND an inscribed aromatic circle
      order: kekule && i % 2 === 0 ? 2 : 1,
    })
  }
  if (aromatic && !kekule) {
    ringCircles.push({ id: nextId(), atomIds: ids, cx, cy, r: Math.round(radius * 0.62) })
  }
  return { atoms, bonds, ringCircles, ids }
}

export function buildMoleculePreset(key, nextId) {
  const atoms = []
  const bonds = []
  const ringCircles = []
  const pushAtom = (label, x, y, extra = {}) => {
    const a = { id: nextId(), label, hideLabel: false, charge: '', x, y, ...extra }
    atoms.push(a)
    return a
  }
  const link = (a, b, order = 1) => bonds.push({ id: nextId(), from: a.id, to: b.id, order })

  const makeBenzeneSub = (title, subLabel) => {
    const r = buildRingGeometry(6, { aromatic: true, cx: 350, cy: 230, radius: 68, nextId })
    atoms.push(...r.atoms)
    bonds.push(...r.bonds)
    ringCircles.push(...r.ringCircles)
    const sub = pushAtom(subLabel, 350, 102)
    bonds.push({ id: nextId(), from: r.ids[0], to: sub.id, order: 1 })
    return { title, atoms, bonds, ringCircles }
  }

  if (key === 'benzene') {
    const r = buildRingGeometry(6, { aromatic: true, cx: 350, cy: 200, radius: 74, nextId })
    return { title: 'حلقة البنزين (C₆H₆)', atoms: r.atoms, bonds: r.bonds, ringCircles: r.ringCircles }
  }
  if (key === 'phenol') return makeBenzeneSub('الفينول (C₆H₅OH)', 'OH')
  if (key === 'toluene') return makeBenzeneSub('الطولوين (C₆H₅CH₃)', 'CH₃')
  if (key === 'benzoic_acid') return makeBenzeneSub('حمض البنزويك (C₆H₅COOH)', 'COOH')
  if (key === 'aniline') return makeBenzeneSub('الأنيلين (C₆H₅NH₂)', 'NH₂')
  if (key === 'nitrobenzene') return makeBenzeneSub('النيتروبنزين (C₆H₅NO₂)', 'NO₂')

  if (key === 'acetic_acid') {
    const a1 = pushAtom('CH₃', 238, 225)
    const a2 = pushAtom('C', 340, 225)
    const a3 = pushAtom('O', 340, 128)
    const a4 = pushAtom('OH', 446, 225)
    link(a1, a2, 1); link(a2, a3, 2); link(a2, a4, 1)
    return { title: 'حمض الأسيتيك (CH₃COOH)', atoms, bonds, ringCircles }
  }
  if (key === 'ethanol') {
    const a1 = pushAtom('CH₃', 226, 232)
    const a2 = pushAtom('CH₂', 344, 168)
    const a3 = pushAtom('OH', 462, 232)
    link(a1, a2, 1); link(a2, a3, 1)
    return { title: 'الإيثانول (CH₃CH₂OH)', atoms, bonds, ringCircles }
  }
  if (key === 'acetaldehyde') {
    const a1 = pushAtom('CH₃', 240, 232)
    const a2 = pushAtom('C', 350, 200)
    const a3 = pushAtom('O', 350, 108)
    const a4 = pushAtom('H', 446, 232)
    link(a1, a2, 1); link(a2, a3, 2); link(a2, a4, 1)
    return { title: 'الأسيتالدهيد / الإيثانال (CH₃CHO)', atoms, bonds, ringCircles }
  }
  if (key === 'acetone') {
    const a1 = pushAtom('CH₃', 232, 248)
    const a2 = pushAtom('C', 350, 196)
    const a3 = pushAtom('O', 350, 104)
    const a4 = pushAtom('CH₃', 468, 248)
    link(a1, a2, 1); link(a2, a3, 2); link(a2, a4, 1)
    return { title: 'الأسيتون (CH₃COCH₃)', atoms, bonds, ringCircles }
  }
  if (key === 'ethyl_acetate') {
    const a1 = pushAtom('CH₃', 152, 232)
    const a2 = pushAtom('C', 252, 200)
    const a3 = pushAtom('O', 252, 110)
    const a4 = pushAtom('O', 352, 232)
    const a5 = pushAtom('CH₂', 452, 184)
    const a6 = pushAtom('CH₃', 552, 232)
    link(a1, a2, 1); link(a2, a3, 2); link(a2, a4, 1); link(a4, a5, 1); link(a5, a6, 1)
    return { title: 'خلات الإيثيل (CH₃COOC₂H₅)', atoms, bonds, ringCircles }
  }
  if (key === 'ethene') {
    const c1 = pushAtom('C', 292, 200)
    const c2 = pushAtom('C', 408, 200)
    link(c1, c2, 2)
    link(c1, pushAtom('H', 222, 134), 1)
    link(c1, pushAtom('H', 222, 266), 1)
    link(c2, pushAtom('H', 478, 134), 1)
    link(c2, pushAtom('H', 478, 266), 1)
    return { title: 'الإيثين (H₂C=CH₂)', atoms, bonds, ringCircles }
  }
  if (key === 'acetylene') {
    const a1 = pushAtom('H', 194, 200)
    const a2 = pushAtom('C', 292, 200)
    const a3 = pushAtom('C', 408, 200)
    const a4 = pushAtom('H', 506, 200)
    link(a1, a2, 1); link(a2, a3, 3); link(a3, a4, 1)
    return { title: 'الأسيتيلين (H-C≡C-H)', atoms, bonds, ringCircles }
  }
  if (key === 'h2so4') {
    const s = pushAtom('S', 350, 200)
    link(s, pushAtom('O', 350, 102), 2)
    link(s, pushAtom('O', 350, 298), 2)
    const oL = pushAtom('OH', 240, 200)
    const oR = pushAtom('OH', 460, 200)
    link(s, oL, 1); link(s, oR, 1)
    return { title: 'حمض الكبريتيك البنائي (H₂SO₄)', atoms, bonds, ringCircles }
  }
  if (key === 'glucose_ring') {
    const r = buildRingGeometry(6, { aromatic: false, cx: 350, cy: 215, radius: 74, nextId })
    atoms.push(...r.atoms)
    bonds.push(...r.bonds)
    // Top-right vertex is pyranose Oxygen
    r.atoms[1].label = 'O'
    r.atoms[1].hideLabel = false
    const subs = [
      [r.atoms[0], 'CH₂OH', 350, 74],
      [r.atoms[2], 'OH', 488, 260],
      [r.atoms[3], 'OH', 350, 352],
      [r.atoms[4], 'OH', 212, 260],
      [r.atoms[5], 'OH', 212, 140],
    ]
    subs.forEach(([anchor, lbl, x, y]) => link(anchor, pushAtom(lbl, x, y), 1))
    return { title: 'حلقة الجلوكوز السداسية (C₆H₁₂O₆)', atoms, bonds, ringCircles }
  }
  if (key === 'water') {
    const o = pushAtom('O', 350, 175)
    link(o, pushAtom('H', 262, 246), 1)
    link(o, pushAtom('H', 438, 246), 1)
    return { title: 'جزيء الماء (H₂O — 104.5°)', atoms, bonds, ringCircles }
  }
  if (key === 'co2') {
    const c = pushAtom('C', 350, 200)
    link(c, pushAtom('O', 228, 200), 2)
    link(c, pushAtom('O', 472, 200), 2)
    return { title: 'ثاني أكسيد الكربون (O=C=O)', atoms, bonds, ringCircles }
  }
  return null
}
