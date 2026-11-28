import React from 'react'

interface HelixRung {
  id: number
  y: number
  xLeft: number
  xRight: number
  delaySec: string
  swapped: boolean
}

const CENTER_X = 605
const CENTER_Y = 400
const HELIX_AMPLITUDE = 34
const HELIX_START_Y = 140
const HALF_WAVE_HEIGHT = 130
const ORBIT_ORIGIN = { transformOrigin: `${CENTER_X}px ${CENTER_Y}px` }

const HELIX_RUNGS: HelixRung[] = Array.from({ length: 4 }, (_, waveIdx) =>
  [0.25, 0.5, 0.75].map((fraction, stepIdx) => {
    const y = Math.round(HELIX_START_Y + (waveIdx + fraction) * HALF_WAVE_HEIGHT)
    const offset = Math.round(HELIX_AMPLITUDE * Math.sin(Math.PI * fraction))
    const idx = waveIdx * 3 + stepIdx
    return {
      id: idx,
      y,
      xLeft: CENTER_X - offset,
      xRight: CENTER_X + offset,
      delaySec: `${(idx * 0.35).toFixed(2)}s`,
      swapped: waveIdx % 2 === 1,
    }
  }),
).flat()

const HELIX_STRAND_PRIMARY =
  'M 605 140 C 650 195, 650 215, 605 270 S 560 345, 605 400 S 650 475, 605 530 S 560 605, 605 660'
const HELIX_STRAND_SECONDARY =
  'M 605 140 C 560 195, 560 215, 605 270 S 650 345, 605 400 S 560 475, 605 530 S 650 605, 605 660'

const ECG_PULSE_PATH =
  'M 160 400 L 405 400 Q 418 389 430 400 L 452 400 L 461 414 L 474 344 L 486 438 L 497 393 Q 511 378 527 400 L 580 400 L 664 400 Q 676 389 688 400 L 706 400 L 714 413 L 726 350 L 738 434 L 748 394 Q 761 380 776 400 L 820 400'

/**
 * Fundo animado decorativo posicionado à direita da tela de login.
 * Combina anéis orbitais de telemetria, dupla hélice de longevidade e onda ECG/HRV
 * usando tokens semânticos do Design System e respeitando `prefers-reduced-motion`.
 */
export const LoginBackgroundAnimation: React.FC = () => {
  return (
    <div
      aria-hidden="true"
      data-testid="login-background-animation"
      className="fixed inset-0 z-base pointer-events-none overflow-hidden select-none"
    >
      <div className="login-bg-stage absolute inset-y-0 right-0 w-full md:w-[72vw] max-w-[920px] opacity-45 sm:opacity-75 lg:opacity-100 transition-opacity duration-300">
        <svg
          viewBox="0 0 800 800"
          preserveAspectRatio="xMaxYMid slice"
          className="h-full w-full"
        >
          <defs>
            <linearGradient id="login-stage-fade-grad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="white" stopOpacity="0" />
              <stop offset="24%" stopColor="white" stopOpacity="0.16" />
              <stop offset="52%" stopColor="white" stopOpacity="0.88" />
              <stop offset="100%" stopColor="white" stopOpacity="1" />
            </linearGradient>

            <linearGradient id="login-stage-fade-v" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="white" stopOpacity="0.22" />
              <stop offset="12%" stopColor="white" stopOpacity="1" />
              <stop offset="82%" stopColor="white" stopOpacity="1" />
              <stop offset="96%" stopColor="white" stopOpacity="0.08" />
              <stop offset="100%" stopColor="white" stopOpacity="0" />
            </linearGradient>

            <mask id="login-stage-mask-v">
              <rect x="0" y="0" width="800" height="800" fill="url(#login-stage-fade-v)" />
            </mask>

            <mask id="login-stage-mask">
              <rect
                x="0"
                y="0"
                width="800"
                height="800"
                fill="url(#login-stage-fade-grad)"
                mask="url(#login-stage-mask-v)"
              />
            </mask>

            <radialGradient id="login-halo-emerald" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="var(--data-observed)" stopOpacity="0.22" />
              <stop offset="48%" stopColor="var(--data-observed)" stopOpacity="0.08" />
              <stop offset="100%" stopColor="var(--data-observed)" stopOpacity="0" />
            </radialGradient>

            <radialGradient id="login-halo-cyan" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="var(--data-derived)" stopOpacity="0.20" />
              <stop offset="50%" stopColor="var(--data-derived)" stopOpacity="0.06" />
              <stop offset="100%" stopColor="var(--data-derived)" stopOpacity="0" />
            </radialGradient>

            <linearGradient id="login-strand-a" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="var(--data-observed)" stopOpacity="0.15" />
              <stop offset="28%" stopColor="var(--data-observed)" stopOpacity="0.65" />
              <stop offset="72%" stopColor="var(--data-derived)" stopOpacity="0.65" />
              <stop offset="100%" stopColor="var(--data-derived)" stopOpacity="0.15" />
            </linearGradient>

            <linearGradient id="login-strand-b" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="var(--data-derived)" stopOpacity="0.15" />
              <stop offset="30%" stopColor="var(--data-derived)" stopOpacity="0.60" />
              <stop offset="72%" stopColor="var(--data-model)" stopOpacity="0.45" />
              <stop offset="100%" stopColor="var(--data-model)" stopOpacity="0.10" />
            </linearGradient>

            <linearGradient id="login-ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="var(--data-observed)" stopOpacity="0.65" />
              <stop offset="100%" stopColor="var(--data-derived)" stopOpacity="0.30" />
            </linearGradient>

            <linearGradient id="login-pulse-grad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="var(--data-observed)" stopOpacity="0.15" />
              <stop offset="45%" stopColor="var(--data-observed)" stopOpacity="0.95" />
              <stop offset="85%" stopColor="var(--data-derived)" stopOpacity="0.95" />
              <stop offset="100%" stopColor="var(--data-derived)" stopOpacity="0.25" />
            </linearGradient>

            <pattern id="login-grid-dot" width="28" height="28" patternUnits="userSpaceOnUse">
              <circle cx="14" cy="14" r="0.95" fill="var(--data-observed)" opacity="0.14" />
            </pattern>
          </defs>

          {/* Halos atmosféricos suaves ancorados à direita */}
          <circle
            cx="630"
            cy="270"
            r="340"
            fill="url(#login-halo-emerald)"
            className="login-bg-breath"
          />
          <circle
            cx="575"
            cy="535"
            r="310"
            fill="url(#login-halo-cyan)"
            className="login-bg-breath-delayed"
          />

          {/* Camada vetorial principal com fade suave para a esquerda */}
          <g mask="url(#login-stage-mask)">
            {/* Grade sutil de telemetria */}
            <rect
              x="220"
              y="0"
              width="580"
              height="800"
              fill="url(#login-grid-dot)"
            />

            {/* Linha de referência estrutural */}
            <circle
              cx={CENTER_X}
              cy={CENTER_Y}
              r="282"
              fill="none"
              stroke="currentColor"
              strokeWidth="1"
              className="text-slate-400/25 dark:text-slate-500/20"
            />

            {/* Anel orbital externo (sentido horário) */}
            <g className="login-bg-orbit-cw" style={ORBIT_ORIGIN}>
              <circle
                cx={CENTER_X}
                cy={CENTER_Y}
                r="236"
                fill="none"
                stroke="url(#login-ring-grad)"
                strokeWidth="1.25"
                strokeDasharray="6 14"
              />
              <circle cx={CENTER_X} cy="164" r="4" fill="var(--data-observed)" opacity="0.85" />
              <circle cx={CENTER_X} cy="164" r="9" fill="none" stroke="var(--data-observed)" strokeWidth="1" opacity="0.35" />
              <circle cx={CENTER_X} cy="636" r="3" fill="var(--data-derived)" opacity="0.7" />
            </g>

            {/* Anel de telemetria intermediário (sentido anti-horário) */}
            <g className="login-bg-orbit-ccw" style={ORBIT_ORIGIN}>
              <circle
                cx={CENTER_X}
                cy={CENTER_Y}
                r="186"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeDasharray="48 18 10 24 85 28"
                strokeLinecap="round"
                className="text-cyan-600/35 dark:text-cyan-400/35"
              />
              <circle cx="736.5" cy="268.5" r="3.5" fill="var(--data-derived)" opacity="0.85" />
              <circle cx="473.5" cy="531.5" r="3" fill="var(--data-observed)" opacity="0.7" />
            </g>

            {/* Anel circadiano interno graduado */}
            <g
              className="login-bg-orbit-cw"
              style={{ ...ORBIT_ORIGIN, animationDuration: '32s' }}
            >
              <circle
                cx={CENTER_X}
                cy={CENTER_Y}
                r="134"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.4"
                strokeDasharray="2 11"
                className="text-emerald-600/40 dark:text-emerald-400/40"
              />
              <circle cx="510" cy="305" r="3" fill="var(--data-model)" opacity="0.65" />
            </g>

            {/* Dupla hélice biométrica de longevidade */}
            <g className="login-bg-float">
              {HELIX_RUNGS.map((rung) => (
                <g
                  key={rung.id}
                  className="login-bg-rung-pulse"
                  style={{ animationDelay: rung.delaySec }}
                >
                  <line
                    x1={rung.xLeft}
                    y1={rung.y}
                    x2={rung.xRight}
                    y2={rung.y}
                    stroke="currentColor"
                    strokeWidth="1.2"
                    strokeLinecap="round"
                    className="text-cyan-600/35 dark:text-cyan-300/35"
                  />
                  <circle
                    cx={rung.xLeft}
                    cy={rung.y}
                    r="2.4"
                    fill={rung.swapped ? 'var(--data-derived)' : 'var(--data-observed)'}
                    opacity="0.72"
                  />
                  <circle
                    cx={rung.xRight}
                    cy={rung.y}
                    r="2.4"
                    fill={rung.swapped ? 'var(--data-observed)' : 'var(--data-derived)'}
                    opacity="0.72"
                  />
                </g>
              ))}

              <path
                d={HELIX_STRAND_PRIMARY}
                fill="none"
                stroke="url(#login-strand-a)"
                strokeWidth="2.1"
                strokeLinecap="round"
              />
              <path
                d={HELIX_STRAND_SECONDARY}
                fill="none"
                stroke="url(#login-strand-b)"
                strokeWidth="1.9"
                strokeLinecap="round"
              />
            </g>

            {/* Eixo horizontal sutil e onda contínua ECG/HRV */}
            <line
              x1="180"
              y1={CENTER_Y}
              x2="800"
              y2={CENTER_Y}
              stroke="currentColor"
              strokeWidth="1"
              strokeDasharray="4 8"
              className="text-emerald-700/20 dark:text-emerald-400/20"
            />
            <path
              d={ECG_PULSE_PATH}
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinejoin="round"
              strokeLinecap="round"
              className="text-emerald-600/30 dark:text-emerald-400/28"
            />
            <path
              d={ECG_PULSE_PATH}
              pathLength={1000}
              fill="none"
              stroke="url(#login-pulse-grad)"
              strokeWidth="2.5"
              strokeLinejoin="round"
              strokeLinecap="round"
              strokeDasharray="280 720"
              strokeDashoffset={-380}
              style={{ animationDelay: '-2.2s' }}
              className="login-bg-pulse-sweep"
            />

            {/* Nódulo central de pulso no coração dos anéis */}
            <circle cx={CENTER_X} cy={CENTER_Y} r="4.5" fill="var(--data-observed)" opacity="0.8" />
            <circle cx={CENTER_X} cy={CENTER_Y} r="11" fill="none" stroke="var(--data-derived)" strokeWidth="1" opacity="0.4" />
          </g>
        </svg>
      </div>
    </div>
  )
}
