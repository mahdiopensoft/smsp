/**
 * Three.js Geometry & Model Builder for the 3D Science Studio (100% Offline).
 */
import * as THREE from 'three'
import { addAxesLabels, addModelLabels } from '@/utils/studio3dLabels'

function bwTone(colorHex) {
  if (colorHex === 0xef4444 || colorHex === 0xdc2626) return 0x334155
  if (colorHex === 0x2563eb || colorHex === 0x1d4ed8 || colorHex === 0x9333ea) return 0x475569
  if (colorHex === 0x16a34a || colorHex === 0x22c55e) return 0x94a3b8
  if (colorHex === 0x334155 || colorHex === 0x475569) return 0x1e293b
  return 0xe2e8f0
}

function addAtom(parent, pos, radius, colorHex, isBw) {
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

function addBond(parent, p1, p2, isBw, radius = 0.08) {
  const v1 = new THREE.Vector3(...p1)
  const v2 = new THREE.Vector3(...p2)
  const dir = new THREE.Vector3().subVectors(v2, v1)
  const geom = new THREE.CylinderGeometry(radius, radius, dir.length(), 16)
  const mat = new THREE.MeshStandardMaterial({ color: isBw ? 0x1e293b : 0x64748b, roughness: 0.4 })
  const mesh = new THREE.Mesh(geom, mat)
  mesh.position.copy(v1).add(v2).multiplyScalar(0.5)
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize())
  parent.add(mesh)
}

function addDoubleBond(parent, p1, p2, isBw, offset = 0.11, radius = 0.06) {
  const v1 = new THREE.Vector3(...p1)
  const v2 = new THREE.Vector3(...p2)
  const dir = new THREE.Vector3().subVectors(v2, v1).normalize()
  const perp = new THREE.Vector3(0, 1, 0)
  if (Math.abs(dir.dot(perp)) > 0.9) perp.set(1, 0, 0)
  perp.cross(dir).normalize().multiplyScalar(offset)
  addBond(parent, v1.clone().add(perp).toArray(), v2.clone().add(perp).toArray(), isBw, radius)
  addBond(parent, v1.clone().sub(perp).toArray(), v2.clone().sub(perp).toArray(), isBw, radius)
}

function addOrbitalRing(parent, radius, rotX, rotY, rotZ, electronAngles, isBw) {
  const group = new THREE.Group()
  group.rotation.set(rotX, rotY, rotZ)
  const ringMat = new THREE.MeshBasicMaterial({ color: isBw ? 0x334155 : 0x64748b })
  group.add(new THREE.Mesh(new THREE.TorusGeometry(radius, 0.024, 12, 80), ringMat))
  electronAngles.forEach((ang) => {
    addAtom(group, [Math.cos(ang) * radius, Math.sin(ang) * radius, 0], 0.15, 0x2563eb, isBw)
  })
  parent.add(group)
}

function addGeometryMesh(parent, geometry, isBw, showWireframeEdges) {
  const mat = isBw
    ? new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.85, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 })
    : new THREE.MeshStandardMaterial({ color: 0x3b82f6, opacity: 0.82, transparent: true, roughness: 0.35 })
  parent.add(new THREE.Mesh(geometry, mat))
  if (showWireframeEdges) {
    const edges = new THREE.EdgesGeometry(geometry, 15)
    parent.add(new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color: 0x0f172a })))
  }
}

export function buildStudio3DScene(rootGroup, key, { isBw, showAxes, showLabels, fullLabels = false, showWireframeEdges, customElement = null }) {
  if (showAxes) {
    rootGroup.add(new THREE.AxesHelper(2.7))
    if (showLabels) addAxesLabels(rootGroup, 2.95)
  }
  if (showLabels) {
    addModelLabels(rootGroup, key, isBw, customElement, fullLabels)
  }

  // ── 0. DYNAMIC ELEMENT ATOM 3D (Any of the 118 Periodic Table Elements) ──
  if (key === 'atom_dynamic_3d' && customElement) {
    const nucCount = Math.min(12, Math.max(2, customElement.number))
    for (let i = 0; i < nucCount; i++) {
      const ang = (Math.PI * 2 * i) / nucCount
      const zOff = (i % 3 - 1) * 0.14
      const rad = i < 4 ? 0.12 : 0.24
      addAtom(rootGroup, [Math.cos(ang) * rad, Math.sin(ang) * rad, zOff], 0.19, i % 2 === 0 ? 0xef4444 : 0x94a3b8, isBw)
    }
    const shells = customElement.shells || []
    const maxR = 2.4
    const minR = 1.0
    const step = shells.length > 1 ? (maxR - minR) / (shells.length - 1) : 0
    shells.forEach((count, sIdx) => {
      const r = shells.length === 1 ? 1.45 : minR + sIdx * step
      const angles = Array.from({ length: count }, (_, k) => (Math.PI * 2 * k) / Math.max(1, count))
      addOrbitalRing(rootGroup, r, Math.PI / 2, 0, 0, angles, isBw)
    })
  // ── 1. ATOMS, PARTICLES & PHYSICS 3D ──
  } else if (key === 'atom_bohr_3d') {
    const nucOffsets = [
      [0.18, 0.12, 0.1], [-0.18, -0.1, 0.14], [0.1, -0.18, -0.12],
      [-0.14, 0.18, -0.12], [0, 0.02, 0.22], [0.02, -0.02, -0.22],
      [0.24, -0.08, 0.02], [-0.24, 0.08, 0.02],
    ]
    nucOffsets.forEach((p, idx) => addAtom(rootGroup, p, 0.22, idx % 2 === 0 ? 0xef4444 : 0x94a3b8, isBw))
    addOrbitalRing(rootGroup, 1.45, Math.PI / 3, 0.2, 0, [0.4, Math.PI + 0.4], isBw)
    addOrbitalRing(rootGroup, 1.85, -Math.PI / 3, 0.5, 0.3, [1.2, 3.4], isBw)
    addOrbitalRing(rootGroup, 2.2, Math.PI / 2.2, -0.6, 0.8, [2.1, 5.2], isBw)
  } else if (key === 'atom_carbon_3d') {
    const nucPts = [
      [0.18, 0.15, 0.1], [-0.18, 0.15, -0.1], [0.15, -0.18, -0.12],
      [-0.15, -0.18, 0.12], [0, 0.24, 0], [0, -0.24, 0],
      [0.24, 0, 0], [-0.24, 0, 0], [0, 0, 0.24], [0, 0, -0.24],
    ]
    nucPts.forEach((p, idx) => addAtom(rootGroup, p, 0.2, idx % 2 === 0 ? 0xef4444 : 0x94a3b8, isBw))
    addOrbitalRing(rootGroup, 1.2, Math.PI / 2, 0, 0, [0, Math.PI], isBw)
    addOrbitalRing(rootGroup, 2.05, Math.PI / 2, 0, 0, [0, Math.PI / 2, Math.PI, (3 * Math.PI) / 2], isBw)
  } else if (key === 'physics_magnet_3d') {
    const nBox = new THREE.Mesh(
      new THREE.BoxGeometry(1.4, 0.65, 0.65),
      new THREE.MeshStandardMaterial({ color: isBw ? 0x475569 : 0xdc2626, roughness: 0.4 })
    )
    nBox.position.set(-0.7, 0, 0)
    const sBox = new THREE.Mesh(
      new THREE.BoxGeometry(1.4, 0.65, 0.65),
      new THREE.MeshStandardMaterial({ color: isBw ? 0xe2e8f0 : 0x2563eb, roughness: 0.4 })
    )
    sBox.position.set(0.7, 0, 0)
    rootGroup.add(nBox, sBox)
    if (showWireframeEdges) {
      rootGroup.add(new THREE.LineSegments(
        new THREE.EdgesGeometry(new THREE.BoxGeometry(2.8, 0.65, 0.65)),
        new THREE.LineBasicMaterial({ color: 0x0f172a })
      ))
    }
    const loopAngles = [0, Math.PI / 3, (2 * Math.PI) / 3, Math.PI, (4 * Math.PI) / 3, (5 * Math.PI) / 3]
    loopAngles.forEach((rotX) => {
      [1.35, 2.1].forEach((amp) => {
        const curve = new THREE.CubicBezierCurve3(
          new THREE.Vector3(-1.35, 0.1, 0),
          new THREE.Vector3(-1.8, amp, 0),
          new THREE.Vector3(1.8, amp, 0),
          new THREE.Vector3(1.35, 0.1, 0)
        )
        const mesh = new THREE.Mesh(
          new THREE.TubeGeometry(curve, 36, 0.022, 8, false),
          new THREE.MeshBasicMaterial({ color: 0x0f172a })
        )
        mesh.rotation.x = rotX
        rootGroup.add(mesh)
      })
    })
  } else if (key === 'physics_dipole_3d') {
    addAtom(rootGroup, [-1.35, 0, 0], 0.42, 0xef4444, isBw)
    addAtom(rootGroup, [1.35, 0, 0], 0.42, 0x2563eb, isBw)
    addBond(rootGroup, [-1.35, 0, 0], [1.35, 0, 0], isBw, 0.03)
    for (let k = 0; k < 8; k++) {
      const curve = new THREE.CubicBezierCurve3(
        new THREE.Vector3(-1.35, 0, 0),
        new THREE.Vector3(-0.7, 1.55, 0),
        new THREE.Vector3(0.7, 1.55, 0),
        new THREE.Vector3(1.35, 0, 0)
      )
      const mesh = new THREE.Mesh(
        new THREE.TubeGeometry(curve, 32, 0.02, 8, false),
        new THREE.MeshBasicMaterial({ color: 0x334155 })
      )
      mesh.rotation.x = (Math.PI * k) / 4
      rootGroup.add(mesh)
    }

  // ── 2. MOLECULES & CRYSTALS 3D ──
  } else if (key === 'mol_mnco6') {
    addAtom(rootGroup, [0, 0, 0], 0.44, 0x9333ea, isBw)
    const dirs = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]
    dirs.forEach(([dx, dy, dz]) => {
      const cPos = [dx * 1.15, dy * 1.15, dz * 1.15]
      const oPos = [dx * 1.92, dy * 1.92, dz * 1.92]
      addAtom(rootGroup, cPos, 0.28, 0x475569, isBw)
      addAtom(rootGroup, oPos, 0.31, 0xef4444, isBw)
      addBond(rootGroup, [0, 0, 0], cPos, isBw, 0.085)
      addBond(rootGroup, cPos, oPos, isBw, 0.11)
    })
  } else if (key === 'crystal_nacl') {
    const step = 1.05
    for (let x = -1; x <= 1; x++) {
      for (let y = -1; y <= 1; y++) {
        for (let z = -1; z <= 1; z++) {
          const isNa = (x + y + z + 6) % 2 === 0
          const p = [x * step, y * step, z * step]
          addAtom(rootGroup, p, isNa ? 0.22 : 0.34, isNa ? 0x9333ea : 0x16a34a, isBw)
          if (x < 1) addBond(rootGroup, p, [(x + 1) * step, y * step, z * step], isBw, 0.04)
          if (y < 1) addBond(rootGroup, p, [x * step, (y + 1) * step, z * step], isBw, 0.04)
          if (z < 1) addBond(rootGroup, p, [x * step, y * step, (z + 1) * step], isBw, 0.04)
        }
      }
    }
  } else if (key === 'mol_ch4') {
    addAtom(rootGroup, [0, 0, 0], 0.42, 0x334155, isBw)
    ;[[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]].forEach(([x, y, z]) => {
      const p = [x * 0.92, y * 0.92, z * 0.92]
      addAtom(rootGroup, p, 0.28, 0xe2e8f0, isBw)
      addBond(rootGroup, [0, 0, 0], p, isBw)
    })
  } else if (key === 'mol_nh3') {
    const nPos = [0, 0.45, 0]
    addAtom(rootGroup, nPos, 0.42, 0x2563eb, isBw)
    for (let i = 0; i < 3; i++) {
      const ang = (Math.PI * 2 * i) / 3
      const hPos = [Math.cos(ang) * 1.15, -0.35, Math.sin(ang) * 1.15]
      addAtom(rootGroup, hPos, 0.27, 0xe2e8f0, isBw)
      addBond(rootGroup, nPos, hPos, isBw)
    }
  } else if (key === 'mol_h2o') {
    addAtom(rootGroup, [0, 0.3, 0], 0.46, 0xef4444, isBw)
    const h1 = [-1.05, -0.45, 0]
    const h2 = [1.05, -0.45, 0]
    addAtom(rootGroup, h1, 0.3, 0xe2e8f0, isBw)
    addAtom(rootGroup, h2, 0.3, 0xe2e8f0, isBw)
    addBond(rootGroup, [0, 0.3, 0], h1, isBw)
    addBond(rootGroup, [0, 0.3, 0], h2, isBw)
  } else if (key === 'mol_co2') {
    const c = [0, 0, 0]
    const o1 = [-1.45, 0, 0]
    const o2 = [1.45, 0, 0]
    addAtom(rootGroup, c, 0.4, 0x334155, isBw)
    addAtom(rootGroup, o1, 0.38, 0xef4444, isBw)
    addAtom(rootGroup, o2, 0.38, 0xef4444, isBw)
    addDoubleBond(rootGroup, c, o1, isBw)
    addDoubleBond(rootGroup, c, o2, isBw)
  } else if (key === 'mol_benzene') {
    const cPts = []
    for (let i = 0; i < 6; i++) {
      const ang = (Math.PI * 2 * i) / 6
      const c = [Math.cos(ang) * 1.25, 0, Math.sin(ang) * 1.25]
      const h = [Math.cos(ang) * 2.1, 0, Math.sin(ang) * 2.1]
      cPts.push(c)
      addAtom(rootGroup, c, 0.3, 0x334155, isBw)
      addAtom(rootGroup, h, 0.21, 0xe2e8f0, isBw)
      addBond(rootGroup, c, h, isBw, 0.065)
    }
    for (let i = 0; i < 6; i++) {
      if (i % 2 === 0) addDoubleBond(rootGroup, cPts[i], cPts[(i + 1) % 6], isBw, 0.08, 0.055)
      else addBond(rootGroup, cPts[i], cPts[(i + 1) % 6], isBw, 0.08)
    }
  } else if (key === 'mol_ethanol') {
    const c1 = [-1.1, -0.25, 0]
    const c2 = [0.2, 0.3, 0]
    const o = [1.35, -0.35, 0]
    const ho = [2.05, 0.2, 0]
    addAtom(rootGroup, c1, 0.38, 0x334155, isBw)
    addAtom(rootGroup, c2, 0.38, 0x334155, isBw)
    addAtom(rootGroup, o, 0.36, 0xef4444, isBw)
    addAtom(rootGroup, ho, 0.24, 0xe2e8f0, isBw)
    addBond(rootGroup, c1, c2, isBw)
    addBond(rootGroup, c2, o, isBw)
    addBond(rootGroup, o, ho, isBw)
    ;[[-1.95, 0.2, 0], [-1.15, -0.95, 0.72], [-1.15, -0.95, -0.72]].forEach((h) => {
      addAtom(rootGroup, h, 0.24, 0xe2e8f0, isBw)
      addBond(rootGroup, c1, h, isBw, 0.065)
    })
    ;[[0.25, 1.0, 0.72], [0.25, 1.0, -0.72]].forEach((h) => {
      addAtom(rootGroup, h, 0.24, 0xe2e8f0, isBw)
      addBond(rootGroup, c2, h, isBw, 0.065)
    })

  // ── 3. SPATIAL GEOMETRY SOLIDS 3D ──
  } else if (key === 'geo_cube') {
    addGeometryMesh(rootGroup, new THREE.BoxGeometry(2.1, 2.1, 2.1), isBw, showWireframeEdges)
  } else if (key === 'geo_cuboid') {
    addGeometryMesh(rootGroup, new THREE.BoxGeometry(2.8, 1.5, 1.8), isBw, showWireframeEdges)
  } else if (key === 'geo_cone') {
    addGeometryMesh(rootGroup, new THREE.ConeGeometry(1.3, 2.5, 40), isBw, showWireframeEdges)
  } else if (key === 'geo_cylinder') {
    addGeometryMesh(rootGroup, new THREE.CylinderGeometry(1.1, 1.1, 2.4, 40), isBw, showWireframeEdges)
  } else if (key === 'geo_pyramid') {
    addGeometryMesh(rootGroup, new THREE.ConeGeometry(1.5, 2.3, 4), isBw, showWireframeEdges)
  } else if (key === 'geo_tetrahedron') {
    addGeometryMesh(rootGroup, new THREE.TetrahedronGeometry(1.75), isBw, showWireframeEdges)
  } else if (key === 'geo_prism') {
    addGeometryMesh(rootGroup, new THREE.CylinderGeometry(1.25, 1.25, 2.4, 3), isBw, showWireframeEdges)
  } else if (key === 'geo_hex_prism') {
    addGeometryMesh(rootGroup, new THREE.CylinderGeometry(1.25, 1.25, 2.3, 6), isBw, showWireframeEdges)
  } else if (key === 'geo_sphere') {
    addGeometryMesh(rootGroup, new THREE.SphereGeometry(1.45, 28, 20), isBw, showWireframeEdges)
  } else if (key === 'geo_torus') {
    addGeometryMesh(rootGroup, new THREE.TorusGeometry(1.2, 0.45, 20, 48), isBw, showWireframeEdges)
  }
}

export function clearGroupResources(group) {
  if (!group) return
  group.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose()
    if (obj.material) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material]
      mats.forEach((m) => {
        if (m.map) m.map.dispose()
        m.dispose()
      })
    }
  })
}
