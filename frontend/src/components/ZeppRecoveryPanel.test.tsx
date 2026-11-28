import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ZeppRecoveryPanel } from './ZeppRecoveryPanel'

const { requestJsonMock } = vi.hoisted(() => ({ requestJsonMock: vi.fn() }))

vi.mock('../lib/api', () => ({ requestJson: requestJsonMock }))

describe('ZeppRecoveryPanel', () => {
  beforeEach(() => {
    requestJsonMock.mockReset()
    requestJsonMock.mockImplementation((url: string) => {
      if (url.includes('/api/zepp/capabilities')) return Promise.resolve({ streams: [{
        stream: 'food', status: 'disabled', received_count: 0, accepted_count: 0,
        rejected_count: 0, duplicate_count: 0, error_code: 'not_enabled',
      }] })
      if (url.includes('/api/zepp/daily')) return Promise.resolve({
        metrics: { sleep_score: 88 },
        quality: [],
        sleep_episodes: [{
          stages: [
            { stage: 'deep', start_time: '2026-11-12T22:00:00-03:00', end_time: '2026-11-12T22:30:00-03:00' },
            { stage: 'unknown', raw_mode: 99, start_time: '2026-11-12T22:30:00-03:00', end_time: '2026-11-12T22:45:00-03:00' },
          ],
        }],
        oxygen_events: [],
        lactate_threshold: [],
        charge_insights: [],
      })
      if (url.includes('/api/zepp/nutrition')) return Promise.resolve({ items: [], totals: { items_count: 0 } })
      if (url.includes('data_type=hrv_rmssd.value')) return Promise.resolve({ points: [
        { timestamp: '2026-11-12T22:00:00-03:00', value: 40 },
        { timestamp: '2026-11-12T22:30:00-03:00', value: 50 },
      ] })
      if (url.includes('data_type=heart_rate_band.value')) return Promise.resolve({ points: [
        { timestamp: '2026-11-12T10:00:00-03:00', value: 70 },
        { timestamp: '2026-11-12T14:00:00-03:00', value: 75 },
      ] })
      return Promise.resolve({ points: [] })
    })
  })

  it('mostra estágios de sono desconhecidos sem atribuir uma categoria e preserva lacunas nas curvas', async () => {
    const { container } = render(<ZeppRecoveryPanel />)
    fireEvent.click(screen.getByText('Séries e indicadores do Zepp'))

    expect(await screen.findByRole('img', { name: 'Hipnograma com 2 intervalos de estágio' })).toBeInTheDocument()
    expect(screen.getByText('Desconhecido')).toBeInTheDocument()
    expect([...container.querySelectorAll('title')].some((title) => title.textContent?.includes('código 99'))).toBe(true)

    const heartRateChart = screen.getByRole('img', { name: 'FC por minuto (band_data), 2 amostras' })
    expect(heartRateChart.querySelectorAll('line')).toHaveLength(0)
    expect(screen.getByRole('img', { name: 'HRV RMSSD, 2 amostras' }).querySelectorAll('line')).toHaveLength(1)

    fireEvent.click(screen.getByText('Disponibilidade dos fluxos'))
    expect(screen.getByText(/não habilitado/)).toBeInTheDocument()
    expect(screen.getByText(/coletor opcional desativado/)).toBeInTheDocument()
  })

  it('exibe eficiência do sono, cochilos, passos horários e modalidade de VO2 Max', async () => {
    requestJsonMock.mockImplementation((url: string) => {
      if (url.includes('/api/zepp/capabilities')) return Promise.resolve({ streams: [] })
      if (url.includes('/api/zepp/daily')) return Promise.resolve({
        metrics: {
          sleep_score: 90,
          sleep_minutes: 420,
          sleep_time_in_bed_min: 475,
          sleep_latency_min: 10,
          sleep_lingering_min: 15,
          sleep_efficiency_pct: 88.4,
          nap_minutes: 30,
          nap_count: 1,
          daily_distance_m: 3450,
          vo2_max: 46,
          vo2_max_modality: 'run',
          vo2_max_measured_at: '2026-11-20',
          hourly_steps: {
            hourly: Array.from({ length: 24 }, (_, h) => (h === 8 ? 1200 : 0)),
            total_steps: 1200,
            active_minutes: 15,
            sedentary_minutes: 1425,
          },
        },
        quality: [],
        sleep_episodes: [],
        oxygen_events: [],
        lactate_threshold: [],
        charge_insights: [],
      })
      if (url.includes('/api/zepp/nutrition')) return Promise.resolve({ items: [], totals: { items_count: 0 } })
      return Promise.resolve({ points: [] })
    })

    render(<ZeppRecoveryPanel />)
    fireEvent.click(screen.getByText('Séries e indicadores do Zepp'))

    expect(await screen.findByText('88.4%')).toBeInTheDocument()
    expect(screen.getByText('10 min')).toBeInTheDocument()
    expect(screen.getByText('7h 55m')).toBeInTheDocument()
    expect(screen.getByText('1× · 30 min')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Passos por hora nas 24 horas do dia' })).toBeInTheDocument()
    expect(screen.getByText('3.45 km')).toBeInTheDocument()
    expect(screen.getByText(/Corrida · 2026-11-20/)).toBeInTheDocument()
  })

  it('permite navegar por datas históricas e exibe VO2 por modalidade e horários de cochilos', async () => {
    requestJsonMock.mockImplementation((url: string) => {
      if (url.includes('/api/zepp/capabilities')) return Promise.resolve({ streams: [] })
      if (url.includes('/api/zepp/nutrition')) return Promise.resolve({ items: [], totals: { items_count: 0 } })
      if (url.includes('/api/zepp/daily')) {
        const isPast = url.includes('date=2026-11-10')
        return Promise.resolve({
          metrics: {
            sleep_score: isPast ? 79 : 91,
            sleep_minutes: 400,
            vo2_max: isPast ? 44 : 46,
            vo2_max_modality: 'run',
            vo2_max_run: isPast ? 44 : 46,
            vo2_max_walking: isPast ? 40 : 41,
            nap_minutes: 25,
            nap_count: 1,
          },
          quality: [],
          sleep_episodes: [
            {
              naps: [
                {
                  start_time: '2026-11-10T14:10:00-03:00',
                  end_time: '2026-11-10T14:35:00-03:00',
                  duration_minutes: 25,
                },
              ],
            },
          ],
          oxygen_events: [],
          lactate_threshold: [],
          charge_insights: [],
        })
      }
      return Promise.resolve({ points: [] })
    })

    render(<ZeppRecoveryPanel />)
    fireEvent.click(screen.getByText('Séries e indicadores do Zepp'))

    expect(await screen.findByText('91')).toBeInTheDocument()
    expect(screen.getByText('46 mL/kg/min')).toBeInTheDocument()
    expect(screen.getByText('41 mL/kg/min')).toBeInTheDocument()
    expect(screen.getByText(/Horários dos cochilos:/)).toBeInTheDocument()
    expect(screen.getByText(/\(25 min\)/)).toBeInTheDocument()

    const dateInput = screen.getByLabelText('Data dos indicadores do Zepp')
    fireEvent.change(dateInput, { target: { value: '2026-11-10' } })

    expect(await screen.findByText('Resumo de sono — 10/11/2026')).toBeInTheDocument()
    expect(screen.getByText('79')).toBeInTheDocument()
    expect(screen.getByText('44 mL/kg/min')).toBeInTheDocument()
    expect(screen.getByText('40 mL/kg/min')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Hoje' })).toBeInTheDocument()
  })
})
