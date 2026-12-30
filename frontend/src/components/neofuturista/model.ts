import * as THREE from 'three'

// Original parametric model. Transverse sections ordered from crown to sole,
// with lateral offset, depth, half-width and half-depth in local coordinates.
type Section = [
  height: number,
  x: number,
  z: number,
  width: number,
  depth: number,
]
type Surface = (height: number, angle: number) => string
const torso: Section[] = [
  [3.93, 0, 0, 0.32, 0.35],
  [3.65, 0, 0, 0.34, 0.36],
  [3.5, 0, 0, 0.53, 0.38],
  [3.35, 0, 0, 0.97, 0.42],
  [3.15, 0, 0, 1.25, 0.52],
  [2.85, 0, 0, 1.21, 0.61],
  [2.55, 0, 0, 1.07, 0.54],
  [2.12, 0, 0, 0.96, 0.51],
  [1.65, 0, 0, 0.83, 0.46],
  [1.27, 0, 0, 0.78, 0.45],
  [0.94, 0, 0, 0.82, 0.46],
  [0.55, 0, 0, 0.95, 0.5],
  [0.12, 0, 0, 1.02, 0.56],
  [-0.28, 0, 0, 0.99, 0.58],
  [-0.56, 0, 0, 0.83, 0.49],
  [-0.78, 0, 0, 0.35, 0.34],
  [-0.85, 0, 0, 0.01, 0.02],
]
const arm: Section[] = [
  [3.25, 1.22, 0, 0.1, 0.14],
  [3.17, 1.25, 0, 0.31, 0.36],
  [2.91, 1.32, 0, 0.39, 0.43],
  [2.61, 1.38, 0, 0.34, 0.36],
  [2.29, 1.43, 0, 0.29, 0.32],
  [2.04, 1.5, 0, 0.3, 0.33],
  [1.61, 1.56, 0, 0.22, 0.25],
  [1.41, 1.58, 0, 0.22, 0.24],
  [1.19, 1.62, 0, 0.25, 0.28],
  [0.87, 1.69, 0.02, 0.24, 0.26],
  [0.35, 1.78, 0.06, 0.17, 0.19],
  [0.09, 1.82, 0.07, 0.14, 0.15],
  [-0.11, 1.85, 0.1, 0.19, 0.16],
  [-0.37, 1.9, 0.1, 0.22, 0.15],
  [-0.53, 1.94, 0.11, 0.19, 0.11],
]
const leg: Section[] = [
  [0.55, 0.54, 0, 0.21, 0.3],
  [0.27, 0.55, 0, 0.43, 0.48],
  [-0.15, 0.56, 0, 0.5, 0.56],
  [-0.65, 0.56, 0.02, 0.5, 0.58],
  [-1.25, 0.54, 0.03, 0.46, 0.57],
  [-1.82, 0.52, 0.03, 0.4, 0.51],
  [-2.32, 0.51, 0.04, 0.33, 0.4],
  [-2.66, 0.51, 0.04, 0.27, 0.32],
  [-2.85, 0.51, 0.08, 0.28, 0.34],
  [-3.08, 0.51, 0.06, 0.24, 0.28],
  [-3.26, 0.52, 0.01, 0.23, 0.26],
  [-3.6, 0.55, -0.04, 0.29, 0.35],
  [-3.94, 0.56, -0.07, 0.31, 0.38],
  [-4.25, 0.55, -0.05, 0.27, 0.33],
  [-4.61, 0.54, 0, 0.21, 0.26],
  [-5.06, 0.53, 0.01, 0.16, 0.2],
  [-5.31, 0.53, 0.03, 0.17, 0.23],
  [-5.45, 0.53, 0.1, 0.19, 0.31],
  [-5.57, 0.53, 0.21, 0.22, 0.47],
  [-5.68, 0.53, 0.26, 0.23, 0.54],
  [-5.78, 0.53, 0.26, 0.22, 0.53],
  [-5.8, 0.53, 0.26, 0.05, 0.12],
]
const skull: Section[] = [
  [5.23, 0, 0, 0.02, 0.06],
  [5.17, 0, 0, 0.24, 0.28],
  [5.06, 0, 0, 0.36, 0.41],
  [4.82, 0, 0, 0.415, 0.49],
  [4.56, 0, 0, 0.42, 0.5],
  [4.43, 0, 0, 0.39, 0.48],
  [4.3, 0, 0, 0.4, 0.49],
  [4.16, 0, 0.02, 0.345, 0.46],
  [4, 0, 0.07, 0.28, 0.38],
  [3.9, 0, 0.14, 0.19, 0.31],
  [3.86, 0, 0.2, 0.06, 0.1],
]
const pi = Math.PI
function torsoTarget(y: number, a: number) {
  const f = Math.abs(a)
  if (y > 3.5) return f > 1.6 ? 'levator scapulae' : ''
  if (y < 0.48) return f > 1.62 ? 'glutes' : ''
  if (f > 2.7 && y < 2.5) return 'spine'
  if (f > 1.65) return y > 3.02 ? 'traps' : y > 2.3 ? 'upper back' : 'lats'
  if (y > 3.3) return 'traps'
  if (y > 2.5 + 0.21 * Math.sin(2 * f)) return f < 0.06 ? '' : 'pectorals'
  if (f < 0.56) return 'abs'
  return y > 1.9 ? 'serratus anterior' : 'obliques'
}
function legTarget(y: number, a: number) {
  if (y > -0.42) return Math.abs(a) > 1.6 ? 'glutes' : 'abductors'
  if (y > -2.64) {
    if (a < -0.67 && a > -2.6) return 'adductors'
    if (Math.abs(a) > 1.54) return 'hamstrings'
    return a > 1.12 ? 'abductors' : 'quads'
  }
  if (y < -3.12 && y > -4.95 && Math.abs(a) > 0.75) return 'calves'
  return ''
}
function armTarget(y: number, a: number) {
  if (y > 2.43 + 0.26 * Math.cos(a)) return 'delts'
  if (y > 1.52) return Math.abs(a) < 1.4 ? 'biceps' : 'triceps'
  return y > 0.18 ? 'forearms' : ''
}
const bump = (v: number) => Math.exp(-v * v)
function sculpt(target: string, y: number, a: number) {
  const f = Math.abs(a)
  if (target === 'abs')
    return 0.055 * (1 - Math.cos(12 * (y - 0.45))) * Math.sin(f * 5.4)
  if (target === 'pectorals')
    return 0.14 * bump((f - 0.54) / 0.55) * bump((y - 2.97) / 0.31)
  if (target === 'quads')
    return 0.055 * bump((y + 1.6) / 0.84) * Math.cos(8 * a + y)
  if (target === 'glutes')
    return 0.13 * bump((y + 0.18) / 0.4) * bump((f - 2.52) / 0.56)
  if (target === 'lats') return 0.08 * bump((f - 1.95) / 0.55)
  if (target === 'biceps' || target === 'triceps')
    return 0.045 * bump((y - 2.02) / 0.34) * Math.cos(a * 3)
  if (target === 'calves')
    return 0.04 * bump((y + 3.85) / 0.5) * Math.cos(a * 4)
  if (target === '') return 0
  return 0.02 * Math.cos(a * 6)
}
function face(x: number, y: number, z: number) {
  if (z < 0) return 0
  const eye = bump((Math.abs(x) - 0.17) / 0.09) * bump((y - 4.47) / 0.055)
  const nose = bump(x / 0.075) * bump((y - 4.33) / 0.14)
  const mouth = bump(x / 0.135) * bump((y - 4.13) / 0.024)
  return -0.055 * eye + 0.15 * nose - 0.022 * mouth
}
function interpolate(sections: Section[], y: number) {
  const i = sections.findIndex((row) => row[0] <= y)
  if (i < 0) return sections[sections.length - 1]
  const high = sections[Math.max(0, i - 1)],
    low = sections[i]
  const t = i === 0 ? 0 : (high[0] - y) / (high[0] - low[0])
  return high.map((v, k) => v + (low[k] - v) * t)
}
export function createModel(shade: (key: string) => string) {
  const model = new THREE.Group()
  const material = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.7,
  })
  const skin = new THREE.Color('#e0cfc3')
  const colors = new Map<string, THREE.Color>()
  function surface(
    rows: Section[],
    side: number,
    target: Surface,
    detail = false,
  ) {
    const positions: number[] = [],
      tints: number[] = [],
      indices: number[] = []
    const targets: string[] = []
    const top = rows[0][0],
      bottom = rows[rows.length - 1][0]
    const rings = Math.ceil((top - bottom) * (detail ? 35 : 9))
    const steps = detail ? 72 : 16
    for (let i = 0; i <= rings; i++) {
      const y = top - ((top - bottom) * i) / rings
      const [, x, z, w, d] = interpolate(rows, y)
      for (let j = 0; j < steps; j++) {
        const a = (2 * pi * j) / steps - pi
        const key = target(y, a)
        const radial = sculpt(key, y, a)
        const px = (x + Math.sin(a) * (w + radial)) * side
        const pz = z + Math.cos(a) * (d + radial)
        const isHead = rows === skull
        positions.push(px, y, pz + (isHead ? face(px, y, pz) : 0))
        if (!colors.has(key))
          colors.set(key, key ? new THREE.Color(shade(key)) : skin)
        const base = colors.get(key)!
        const fiber = key ? 1 + 0.035 * Math.cos(a * 47 + y * 4) : 1
        const crease =
          isHead && pz > 0
            ? 1 -
              0.6 *
                bump((Math.abs(px) - 0.165) / 0.115) *
                bump((y - 4.47) / 0.022) -
              0.28 * bump(px / 0.135) * bump((y - 4.13) / 0.017)
            : 1
        const factor = fiber * crease
        tints.push(base.r * factor, base.g * factor, base.b * factor)
        if (i === rings) continue
        const q = i * steps + j,
          r = i * steps + ((j + 1) % steps)
        const t = q + steps,
          u = r + steps
        indices.push(...(side > 0 ? [q, t, r, r, t, u] : [q, r, t, r, u, t]))
        targets.push(key, key)
      }
    }
    const geometry = new THREE.BufferGeometry()
    geometry.setAttribute(
      'position',
      new THREE.Float32BufferAttribute(positions, 3),
    )
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(tints, 3))
    geometry.setIndex(indices)
    geometry.computeVertexNormals()
    const mesh = new THREE.Mesh(geometry, material)
    mesh.userData.targets = targets
    model.add(mesh)
  }
  const plain = () => ''
  surface(torso, 1, torsoTarget, true)
  surface(skull, 1, plain, true)
  for (const side of [-1, 1]) {
    surface(arm, side, armTarget, true)
    surface(leg, side, legTarget, true)
    surface(
      [
        [4.51, 0.39, 0, 0.01, 0.02],
        [4.42, 0.42, 0.02, 0.068, 0.09],
        [4.22, 0.41, 0.04, 0.04, 0.06],
        [4.17, 0.39, 0.04, 0.01, 0.03],
      ],
      side,
      plain,
    )
    for (let finger = 0; finger < 5; finger++) {
      const thumb = finger === 0
      const x = 1.78 + (finger - 1) * 0.105
      const tip = thumb ? -0.61 : -0.97 + Math.abs(2 - finger) * 0.085
      const end = thumb ? 1.57 : x + (finger - 2) * 0.035
      surface(
        [
          [-0.33, x, 0.11, 0.045, 0.05],
          [-0.49, x, 0.11, 0.051, 0.06],
          [tip + 0.06, end, 0.15, 0.043, 0.05],
          [tip, end, 0.16, 0.012, 0.02],
        ],
        side,
        plain,
      )
    }
  }
  model.position.y = 0.28
  return model
}
