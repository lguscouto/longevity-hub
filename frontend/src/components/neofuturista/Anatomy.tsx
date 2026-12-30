import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { Button, Select, Input } from '../ui'
import { formatDate, number, type Muscle } from './data'

import { createModel } from './model'

const names: Record<string, string> = {
  abs: 'Abdômen',
  abductors: 'Abdutores',
  adductors: 'Adutores',
  biceps: 'Bíceps',
  calves: 'Panturrilhas',
  delts: 'Deltoides',
  forearms: 'Antebraços',
  glutes: 'Glúteos',
  hamstrings: 'Posteriores de coxa',
  lats: 'Dorsais',
  'levator scapulae': 'Levantador da escápula',
  pectorals: 'Peitorais',
  quads: 'Quadríceps',
  'serratus anterior': 'Serrátil anterior',
  spine: 'Eretores da espinha',
  traps: 'Trapézio',
  triceps: 'Tríceps',
  'upper back': 'Costas superiores',
  obliques: 'Oblíquos',
}
const palette = ['#c7b3a8', '#65bca5', '#ffad65', '#ff6841']
function shade(count: number, max: number) {
  return palette[count === 0 ? 0 : Math.ceil((3 * count) / max)]
}
function Body({
  groups,
  angle,
  select,
  rotate,
}: {
  groups: Muscle[]
  angle: number
  select: (target: string) => void
  rotate: (angle: number) => void
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const render = useRef<(angle: number) => void>(() => {})
  const [fallback, setFallback] = useState(false)
  const drag = useRef<{ x: number; angle: number; moved: boolean } | null>(null)
  useEffect(() => {
    const element = canvas.current!
    const context = element.getContext('webgl2', {
      alpha: true,
      antialias: true,
    })
    if (!context) {
      setFallback(true)
      return
    }
    const renderer = new THREE.WebGLRenderer({
      canvas: element,
      context,
      alpha: true,
      antialias: true,
    })
    renderer.setPixelRatio(Math.min(2, devicePixelRatio))
    const scene = new THREE.Scene()
    const peak = Math.max(
      0,
      ...groups.filter((g) => g.target in names).map((g) => g.count),
    )
    const body = createModel((key) => {
      const count = groups.find((g) => g.target === key)?.count ?? 0
      return shade(count, peak)
    })
    const camera = new THREE.OrthographicCamera(-6, 6, 6, -6, 0.1, 60)
    camera.position.z = 20
    const light = new THREE.DirectionalLight(0xffe9d2, 2.6)
    light.position.set(-4, 6, 7)
    const rim = new THREE.DirectionalLight(0xff8754, 3)
    rim.position.set(3, 1, -4)
    scene.add(
      body,
      light,
      rim,
      new THREE.HemisphereLight(0xfffaff, 0xb28c87, 1.6),
    )
    render.current = (degrees) => {
      body.rotation.y = (degrees * Math.PI) / 180
      renderer.render(scene, camera)
    }
    const resize = () => {
      renderer.setSize(element.clientWidth, element.clientHeight, false)
      renderer.render(scene, camera)
    }
    const observer = new ResizeObserver(resize)
    observer.observe(element)
    const ray = new THREE.Raycaster()
    const pick = (event: MouseEvent) => {
      const rect = element.getBoundingClientRect()
      ray.setFromCamera(
        new THREE.Vector2(
          (2 * (event.clientX - rect.left)) / rect.width - 1,
          1 - (2 * (event.clientY - rect.top)) / rect.height,
        ),
        camera,
      )
      const hit = ray.intersectObjects(body.children)[0]
      const target = hit?.object.userData.targets[hit.faceIndex!]
      if (target) select(target)
    }
    element.addEventListener('click', pick)
    return () => {
      observer.disconnect()
      element.removeEventListener('click', pick)
      const material = (
        body.children[0] as THREE.Mesh<THREE.BufferGeometry, THREE.Material>
      ).material
      body.children.forEach((mesh) => (mesh as THREE.Mesh).geometry.dispose())
      material.dispose()
      renderer.dispose()
    }
  }, [groups, select])
  useEffect(() => render.current(angle), [angle, groups])
  return fallback ? (
    <p>Visualização 3D indisponível. Selecione pela lista.</p>
  ) : (
    <canvas
      ref={canvas}
      aria-label="Mapa muscular"
      onPointerDown={(event) => {
        event.currentTarget.setPointerCapture(event.pointerId)
        drag.current = { x: event.clientX, angle, moved: false }
      }}
      onPointerMove={(event) => {
        const pointer = drag.current
        if (!pointer) return
        const dx = event.clientX - pointer.x
        if (Math.abs(dx) > 4) pointer.moved = true
        if (pointer.moved)
          rotate((pointer.angle + (Math.round(dx * 1.3) % 360) + 360) % 360)
      }}
      onPointerCancel={() => {
        drag.current = null
      }}
      onPointerUp={() => {
        if (drag.current && !drag.current.moved) drag.current = null
      }}
      onClickCapture={(event) => {
        if (drag.current?.moved) {
          event.stopPropagation()
          drag.current = null
        }
      }}
    />
  )
}
export default function Anatomy({ groups }: { groups: Muscle[] }) {
  const [angle, setAngle] = useState(0)
  const [target, setTarget] = useState('')
  const group = groups.find((g) => g.target === target)
  const peak = groups.find((g) => g.target in names)?.count
  return (
    <article className="nf-card nf-anatomy">
      <div className="nf-between">
        <div>
          <h2>Carga muscular recente</h2>
          <small>Séries por músculo · últimos 7 dias</small>
        </div>
        <div className="nf-row">
          <Button aria-pressed={angle === 0} onClick={() => setAngle(0)}>
            Frente
          </Button>
          <Button aria-pressed={angle === 180} onClick={() => setAngle(180)}>
            Costas
          </Button>
        </div>
      </div>
      <div className="nf-body">
        <Body
          groups={groups}
          angle={angle}
          select={setTarget}
          rotate={setAngle}
        />
      </div>
      <Input
        type="range"
        aria-label="Rotação do corpo"
        value={angle}
        max={360}
        onChange={(e) => setAngle(Number(e.target.value))}
      />
      <div className="nf-legend">
        {['Sem séries', 'Até ⅓', 'Até ⅔', 'Acima de ⅔'].map((label, i) => (
          <span key={label}>
            <i style={{ background: palette[i] }} />
            {label}
          </span>
        ))}
      </div>
      <small>
        {peak
          ? 'Pico registrado · ' + peak + ' séries'
          : 'Sem séries identificadas no mapa'}
      </small>
      <Select
        aria-label="Músculo"
        value={target}
        onChange={(e) => setTarget(e.target.value)}
      >
        <option value="">Selecionar músculo</option>
        {Object.entries(names).map(([key, name]) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
        {groups.some((g) => g.target === 'unmapped') && (
          <option value="unmapped">Sem classificação</option>
        )}
      </Select>
      {target && (
        <div className="nf-muscle">
          <b>{group?.name ?? names[target]}</b>
          {group ? (
            <>
              <p>
                {group.count} séries · {number(group.volume)} kg
              </p>
              <small>Último treino · {formatDate(group.last)}</small>
              <p>{[...group.exercises].join(' · ')}</p>
            </>
          ) : (
            <p>Sem séries no período</p>
          )}
          <Button onClick={() => setTarget('')}>Fechar</Button>
        </div>
      )}
    </article>
  )
}
