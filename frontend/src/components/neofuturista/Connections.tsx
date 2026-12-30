import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { Minus, Plus, RotateCcw, Move } from 'lucide-react'
import { Button, Select } from '../ui'
import {
  activityGroups,
  color,
  duration,
  formatDate,
  monday,
  title,
  type Session,
} from './data'

function makeNetwork(rows: Session[]) {
  const positions = rows.map((_, i) => {
    const y = 1 - (2 * (i + 0.5)) / rows.length
    const radius = Math.sqrt(1 - y * y)
    const angle = i * Math.PI * (3 - Math.sqrt(5))
    return new THREE.Vector3(
      radius * Math.cos(angle),
      y,
      radius * Math.sin(angle),
    )
  })
  const pairs: number[][] = []
  const previous = new Map<string, number[]>()
  rows.forEach((s, i) => {
    const week = monday(s.workout_date)
    const last = previous.get(week)
    if (last) {
      for (const other of last) pairs.push([other, i])
      last.push(i)
    } else previous.set(week, [i])
  })
  return { positions, pairs }
}
function renderNetwork(element: HTMLCanvasElement, rows: Session[]) {
  const { positions, pairs } = makeNetwork(rows)
  const gl = element.getContext('webgl2', { alpha: true, antialias: true })
  const renderer = gl
    ? new THREE.WebGLRenderer({
        canvas: element,
        context: gl,
        alpha: true,
        antialias: true,
      })
    : null
  const ctx = gl ? null : element.getContext('2d')
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100)
  const scene = new THREE.Scene()
  const globe = new THREE.Group()
  scene.add(globe)
  // Reference meridians give the globe depth even when only a few sessions exist.
  const guides: THREE.Vector3[] = []
  for (let axis = 0; axis < 3; axis++) {
    for (let step = 0; step < 128; step++) {
      for (const n of [step, step + 1]) {
        const theta = (Math.PI * n) / 64
        const p = new THREE.Vector3(Math.cos(theta), Math.sin(theta), 0)
        if (axis === 1)
          p.applyAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 2)
        if (axis === 2)
          p.applyAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2)
        guides.push(p)
      }
    }
  }
  const orbit = new THREE.LineSegments(
    new THREE.BufferGeometry().setFromPoints(guides),
    new THREE.LineBasicMaterial({
      color: 0xffd6bc,
      opacity: 0.23,
      transparent: true,
    }),
  )
  globe.add(orbit)
  const geometry = new THREE.SphereGeometry(0.019, 10, 8)
  const halo = new THREE.SphereGeometry(0.048, 10, 8)
  const haloMaterials = new Map<string, THREE.MeshBasicMaterial>()
  const materials = new Map<string, THREE.MeshBasicMaterial>()
  const lines = new THREE.LineSegments(
    new THREE.BufferGeometry().setFromPoints(
      pairs.flatMap((pair) => pair.map((i) => positions[i])),
    ),
    new THREE.LineBasicMaterial({
      color: 0xd0b9ae,
      transparent: true,
      opacity: 0.4,
    }),
  )
  globe.add(lines)
  if (renderer) {
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
    rows.forEach((s, i) => {
      const tint = color(s.category)
      const material =
        materials.get(tint) ?? new THREE.MeshBasicMaterial({ color: tint })
      materials.set(tint, material)
      const point = new THREE.Mesh(geometry, material)
      point.position.copy(positions[i])
      const haloMaterial =
        haloMaterials.get(tint) ??
        new THREE.MeshBasicMaterial({
          color: tint,
          transparent: true,
          opacity: 0.2,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
        })
      haloMaterials.set(tint, haloMaterial)
      const light = new THREE.Mesh(halo, haloMaterial)
      light.position.copy(point.position)
      globe.add(point, light)
    })
  }
  let width = 0,
    height = 0
  let projected: THREE.Vector3[] = []
  const draw = () => {
    const w = element.clientWidth,
      h = element.clientHeight
    if (!w || !h) return
    if (width !== w || height !== h) {
      if (!width) camera.position.z = 3.12 * Math.max(1, h / w)
      width = w
      height = h
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer?.setSize(w, h, false)
      if (ctx) {
        element.width = w
        element.height = h
      }
    }
    camera.updateMatrixWorld()
    globe.updateMatrixWorld()
    projected = positions.map((p) => {
      const v = p.clone().applyMatrix4(globe.matrixWorld).project(camera)
      return new THREE.Vector3(((v.x + 1) * w) / 2, ((1 - v.y) * h) / 2, v.z)
    })
    if (renderer) renderer.render(scene, camera)
    if (ctx) {
      ctx.clearRect(0, 0, w, h)
      ctx.strokeStyle = '#c6ada933'
      ctx.beginPath()
      for (let i = 0; i < guides.length; i += 2) {
        const a = guides[i]
          .clone()
          .applyMatrix4(globe.matrixWorld)
          .project(camera)
        const b = guides[i + 1]
          .clone()
          .applyMatrix4(globe.matrixWorld)
          .project(camera)
        ctx.moveTo(((a.x + 1) * w) / 2, ((1 - a.y) * h) / 2)
        ctx.lineTo(((b.x + 1) * w) / 2, ((1 - b.y) * h) / 2)
      }
      ctx.stroke()
      ctx.strokeStyle = '#c6ada966'
      for (const [a, b] of pairs) {
        ctx.beginPath()
        ctx.moveTo(projected[a].x, projected[a].y)
        ctx.lineTo(projected[b].x, projected[b].y)
        ctx.stroke()
      }
      projected.forEach((p, i) => {
        ctx.beginPath()
        ctx.fillStyle = color(rows[i].category)
        ctx.arc(p.x, p.y, 4, 0, 2 * Math.PI)
        ctx.fill()
      })
    }
  }
  function pick(x: number, y: number) {
    let closest = 14
    let result: Session | undefined
    projected.forEach((p, i) => {
      const distance = Math.hypot(p.x - x, p.y - y)
      if (distance < closest) {
        closest = distance
        result = rows[i]
      }
    })
    return result
  }
  function reset() {
    globe.rotation.set(0.25, 0, 0)
    camera.position.set(
      0,
      0,
      width && width < height ? (3.12 * height) / width : 3.12,
    )
    draw()
  }
  reset()
  const observer = new ResizeObserver(draw)
  observer.observe(element)
  return {
    draw,
    reset,
    pick,
    globe,
    camera,
    dispose() {
      observer.disconnect()
      geometry.dispose()
      halo.dispose()
      haloMaterials.forEach((m) => m.dispose())
      orbit.geometry.dispose()
      orbit.material.dispose()
      lines.geometry.dispose()
      lines.material.dispose()
      materials.forEach((m) => m.dispose())
      renderer?.dispose()
    },
  }
}
export default function Connections({
  rows,
  select,
}: {
  rows: Session[]
  select: (s: Session) => void
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const network = useRef<ReturnType<typeof renderNetwork> | null>(null)
  const [hover, setHover] = useState<Session>()
  const [pointerPosition, setPointerPosition] = useState({ x: 0, y: 0 })
  const [pan, setPan] = useState(false)
  const [pause, setPause] = useState(
    () => matchMedia('(prefers-reduced-motion: reduce)').matches,
  )
  const drag = useRef<{ x: number; y: number; distance: number } | null>(null)
  useEffect(() => {
    if (!rows.length) return
    setHover(undefined)
    const view = renderNetwork(canvas.current!, rows)
    network.current = view
    return () => {
      view.dispose()
      network.current = null
    }
  }, [rows])
  useEffect(() => {
    if (pause || hover) return
    let frame: number
    let previous = performance.now()
    function tick(now: number) {
      const view = network.current
      if (view && !drag.current) {
        view.globe.rotation.y += Math.min(50, now - previous) * 0.00015
        view.draw()
      }
      previous = now
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [pause, hover])
  function zoom(amount: number) {
    const view = network.current
    if (!view) return
    view.camera.position.z = Math.max(
      1.6,
      Math.min(8, view.camera.position.z + amount),
    )
    view.draw()
  }
  if (!rows.length) return <p>Sem atividades neste período.</p>
  return (
    <article className="nf-card nf-network">
      <div className="nf-between">
        <small>
          Cada ponto representa uma sessão. As linhas ligam treinos da mesma
          semana.
        </small>
        <Button onClick={() => setPause(!pause)}>
          {pause ? 'Girar' : 'Pausar'}
        </Button>
      </div>
      <div className="nf-legend">
        {activityGroups(rows).map((g) => (
          <span key={g.name}>
            <i style={{ background: g.fill }} />
            {g.name}
          </span>
        ))}
      </div>
      <div className="nf-globe">
        <canvas
          ref={canvas}
          aria-label="Esfera de treinos"
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId)
            drag.current = { x: e.clientX, y: e.clientY, distance: 0 }
          }}
          onPointerMove={(e) => {
            const view = network.current
            if (!view) return
            const pointer = drag.current
            if (!pointer) {
              const session = view.pick(
                e.nativeEvent.offsetX,
                e.nativeEvent.offsetY,
              )
              setHover(session)
              if (session)
                setPointerPosition({
                  x: e.nativeEvent.offsetX,
                  y: e.nativeEvent.offsetY,
                })
              return
            }
            const dx = e.clientX - pointer.x,
              dy = e.clientY - pointer.y
            pointer.distance += Math.hypot(dx, dy)
            pointer.x = e.clientX
            pointer.y = e.clientY
            if (pan) {
              view.camera.position.x -= dx / 160
              view.camera.position.y += dy / 160
            } else {
              view.globe.rotation.y += dx * 0.01
              view.globe.rotation.x += dy * 0.01
            }
            view.draw()
          }}
          onPointerLeave={() => setHover(undefined)}
          onPointerCancel={() => {
            drag.current = null
          }}
          onPointerUp={(e) => {
            const view = network.current
            if (view && drag.current && drag.current.distance < 6) {
              const s = view.pick(e.nativeEvent.offsetX, e.nativeEvent.offsetY)
              if (s) select(s)
            }
            drag.current = null
          }}
        />
        {hover && (
          <div
            className="nf-tooltip"
            style={{ left: pointerPosition.x, top: pointerPosition.y }}
          >
            <b>{title(hover)}</b>
            <small>
              {formatDate(hover.workout_date)} · {duration(hover.duration_min)}
            </small>
          </div>
        )}
      </div>
      <div className="nf-between">
        <small>
          {hover
            ? formatDate(hover.workout_date) +
              ' · ' +
              title(hover) +
              ' · ' +
              duration(hover.duration_min)
            : 'Arraste para girar e selecione uma sessão.'}
        </small>
        <div className="nf-row">
          <Button
            aria-label="Reposicionar"
            aria-pressed={pan}
            onClick={() => setPan(!pan)}
          >
            <Move size={18} />
          </Button>
          <Button aria-label="Ampliar" onClick={() => zoom(-0.4)}>
            <Plus size={18} />
          </Button>
          <Button aria-label="Reduzir" onClick={() => zoom(0.4)}>
            <Minus size={18} />
          </Button>
          <Button
            aria-label="Restaurar câmera"
            onClick={() => {
              network.current?.reset()
              setPan(false)
            }}
          >
            <RotateCcw size={18} />
          </Button>
        </div>
      </div>
      <Select
        aria-label="Selecionar sessão"
        value=""
        onChange={(e) => {
          const s = rows.find((item) => item.id === e.target.value)
          if (s) select(s)
        }}
      >
        <option value="">Selecionar sessão</option>
        {rows.map((s) => (
          <option key={s.id} value={s.id}>
            {formatDate(s.workout_date)} · {title(s)} · {s.workout_time}
          </option>
        ))}
      </Select>
    </article>
  )
}
