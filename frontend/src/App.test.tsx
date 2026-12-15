import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import React, { Suspense } from 'react'

import App from './App'
import { ThemeProvider } from './context/ThemeContext'
import { ApiError, requestJson } from './lib/api'
import { formatLocalDateKey } from './lib/formatters'

vi.mock('./lib/api', async () => {
  const actual = await vi.importActual<typeof import('./lib/api')>('./lib/api')
  return {
    ...actual,
    requestJson: vi.fn(),
  }
})

const requestJsonMock = vi.mocked(requestJson)

function renderApp() {
  return render(
    <ThemeProvider>
      <Suspense fallback={<div>loading...</div>}>
        <App />
      </Suspense>
    </ThemeProvider>,
  )
}

describe('App', () => {
  beforeEach(() => {
    localStorage.clear()
    window.location.hash = ''
    try {
      history.replaceState(null, '', ' ')
    } catch {
      // ignore
    }
    requestJsonMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input)

      if (path.startsWith('/api/metrics?')) return []
      if (path === '/api/labs') return []
      if (path.startsWith('/api/supplements?date_ref=')) return []
      if (path.startsWith('/api/supplements/logs/')) return []
      if (path === '/api/supplements/audit-logs') return []
      if (path === '/api/ai/settings') return { active_provider: 'openrouter', selected_model: 'deepseek/deepseek-v4-flash-0731', privacy_mode: 'minimal' }
      if (path === '/api/ai/history') return []
      if (path === '/api/phenoage/history') return []
      if (path === '/api/kdm/latest') return { status: 'incomplete', missing_biomarkers: ['rhr_bpm'] }
      if (path === '/api/n-of-1') return []
      if (path === '/api/cgm/summary') return []
      if (path === '/api/profile') {
        return {
          name: 'Paciente Longevidade',
          chronological_age: 40,
          height_cm: 170,
          current_weight_kg: 72.5,
          target_weight_kg: 75,
          onboarding_completed: true,
        }
      }
      if (path.startsWith('/api/compliance/history')) return []
      if ((path.startsWith('/api/sync/all') || path === '/api/metrics/sync/zepp') && init?.method === 'POST') {
        return {
          status: 'ok',
          zepp_records_imported: 0,
          google_health_records_imported: 0,
          hevy_records_imported: 0,
          total_sources: 3,
        }
      }
      if (path === '/api/metrics' && init?.method === 'POST') {
        throw new ApiError(400, 'Não foi possível salvar o registro.')
      }
      return {}
    })
  })

  afterEach(() => {
    requestJsonMock.mockReset()
  })

  it('does not show canned clinical fallback numbers when there are no metrics', async () => {
    renderApp()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalled()
    })

    expect(screen.queryByText('4.100')).not.toBeInTheDocument()
    expect(screen.queryByText('68 bpm')).not.toBeInTheDocument()
    expect(screen.queryByText('30 ms')).not.toBeInTheDocument()
    expect(screen.queryByText(/4h\s*30m/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/41\.08/)).not.toBeInTheDocument()
    expect(await screen.findByText('Ainda não há dados para este dia')).toBeInTheDocument()
    expect(screen.getAllByText('Sem dados para a data').length).toBeGreaterThan(0)
    expect(screen.getAllByText('—').length).toBeGreaterThanOrEqual(6)
  })

  it('loads metrics for the selected civil date and reloads when navigating to another day', async () => {
    renderApp()
    const metricQueries = () => requestJsonMock.mock.calls
      .map(([url]) => String(url))
      .filter(url => url.startsWith('/api/metrics?'))
      .map(url => new URLSearchParams(url.split('?')[1] ?? ''))

    await waitFor(() => expect(metricQueries().length).toBeGreaterThan(0))
    const initialCount = metricQueries().length
    fireEvent.click(screen.getByRole('button', { name: 'Dia Anterior' }))

    await waitFor(() => expect(metricQueries().length).toBeGreaterThan(initialCount))
    expect(metricQueries().every(query =>
      query.get('start_date') === query.get('end_date') && !query.has('days'),
    )).toBe(true)
  })

  it('shows historical pressure components separately with independent origins', async () => {
    const original = requestJsonMock.getMockImplementation()!
    requestJsonMock.mockImplementation((input, init) => {
      const path = String(input)
      if (!path.startsWith('/api/metrics?')) return original(input, init)
      const date = new URLSearchParams(path.split('?')[1]).get('start_date')
      return Promise.resolve([{
        date_ref: date,
        systolic_bp: 121,
        diastolic_bp: 76,
        blood_pressure_paired: false,
        metric_provenance: { systolic_bp: { source: 'Manual' }, diastolic_bp: { source: 'Zepp' } },
      }])
    })
    renderApp()
    const readings = await screen.findByRole('region', { name: 'Medições do dia' })
    expect(within(readings).getByText('Pressão sistólica').parentElement).toHaveTextContent(/121 mmHg.*Manual/)
    expect(within(readings).getByText('Pressão diastólica').parentElement).toHaveTextContent(/76 mmHg.*Zepp/)
    expect(within(readings).queryByText('121/76 mmHg')).not.toBeInTheDocument()
    expect(screen.queryByText('Ainda não há dados para este dia')).not.toBeInTheDocument()
  })

  it('shows zero steps and only the available component of a partial pressure reading', async () => {
    const original = requestJsonMock.getMockImplementation()!
    requestJsonMock.mockImplementation((input, init) => {
      const path = String(input)
      if (!path.startsWith('/api/metrics?')) return original(input, init)
      const date = new URLSearchParams(path.split('?')[1]).get('start_date')
      return Promise.resolve([{ date_ref: date, steps: 0, systolic_bp: 121 }])
    })
    renderApp()
    const readings = await screen.findByRole('region', { name: 'Medições do dia' })
    expect(within(readings).getByText('121 mmHg')).toBeInTheDocument()
    expect(within(readings).queryByText('Pressão diastólica')).not.toBeInTheDocument()
    expect(screen.getAllByText('0').length).toBeGreaterThan(0)
    expect(screen.queryByText('Ainda não há dados para este dia')).not.toBeInTheDocument()
  })

  it('reports failed CGM loading instead of presenting it as an empty history', async () => {
    const original = requestJsonMock.getMockImplementation()!
    requestJsonMock.mockImplementation((input, init) => String(input) === '/api/cgm/summary'
      ? Promise.reject(new Error('offline'))
      : original(input, init))
    renderApp()
    expect(await screen.findByText(/Falha ao carregar dados de:.*Glicemia/i)).toBeInTheDocument()
    expect(await screen.findByText('Não foi possível carregar os dados de glicemia.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Tentar carregar os dados novamente' })).toBeInTheDocument()
  })

  it('renders backend KDM incomplete status instead of a local estimate', async () => {
    renderApp()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith('/api/kdm/latest')
    })

    expect(await screen.findByText(/KDM indisponível/i)).toBeInTheDocument()
    expect(await screen.findByText(/Frequência cardíaca de repouso/i)).toBeInTheDocument()
    expect(screen.queryByText(/40\.5\s*yrs/i)).not.toBeInTheDocument()
  })

  it('posts manual metrics to /api/metrics and keeps the modal open on error', async () => {
    const user = userEvent.setup()
    renderApp()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalled()
    })

    await user.click(screen.getByRole('button', { name: 'Registrar medição manual' }))

    // Wait for lazy-loaded ManualEntryModal to resolve
    const dialog = await screen.findByRole('dialog', { name: /registrar medição/i })

    await user.clear(screen.getByLabelText('Data da medição'))
    await user.type(screen.getByLabelText('Data da medição'), '2026-07-29')
    expect(within(dialog).getAllByRole('spinbutton').every(input => (input as HTMLInputElement).value === '')).toBe(true)
    expect(screen.getByRole('button', { name: /salvar registro/i })).toBeDisabled()
    await user.type(screen.getByLabelText('Peso (kg)'), '72.5')
    await user.clear(screen.getByLabelText('Peso (kg)'))
    await user.type(screen.getByLabelText('Pressão Sistólica (mmHg)'), '118')
    await user.type(screen.getByLabelText('Pressão Diastólica (mmHg)'), '76')

    await user.click(screen.getByRole('button', { name: /salvar registro/i }))

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(
        '/api/metrics',
        expect.objectContaining({
          method: 'POST',
        }),
      )
    })

    const post = requestJsonMock.mock.calls.find(([url, init]) => url === '/api/metrics' && init?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ date_ref: '2026-07-29', systolic_bp: 118, diastolic_bp: 76 })
    expect(requestJsonMock.mock.calls.some(([url]) => url === '/api/metrics/manual')).toBe(false)
    expect(screen.getByRole('dialog', { name: /registrar medição/i })).toBe(dialog)
    expect(screen.getByRole('alert')).toHaveTextContent('Não foi possível salvar o registro.')
  })

  it('switches between tabs successfully without breaking or showing black screen', async () => {
    const user = userEvent.setup()
    renderApp()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalled()
    })

    // Click 'Saúde' tab (which activates labs / Exames e PhenoAge)
    await user.click(screen.getByRole('button', { name: /^saúde$/i }))
    expect(await screen.findByText(/exames laboratoriais e referências/i)).toBeInTheDocument()

    // Click 'Rotina' tab (which activates supplements)
    await user.click(screen.getByRole('button', { name: /^rotina$/i }))
    expect(await screen.findByRole('heading', { name: /suplementos e rotina/i })).toBeInTheDocument()

    // Click 'IA e Copiloto' tab
    await user.click(screen.getByRole('button', { name: /ia e copiloto/i }))
    expect(await screen.findByText(/copiloto de longevidade/i)).toBeInTheDocument()

    // Click 'Experimentos pessoais' sub-tab under Intervenções
    await user.click(screen.getByRole('button', { name: /^rotina$/i }))
    await user.click(screen.getByRole('button', { name: /experimentos pessoais/i }))
    expect(await screen.findByText(/experimentos pessoais/i)).toBeInTheDocument()

    // Click 'Perfil' tab
    await user.click(screen.getByRole('button', { name: /perfil/i }))
    expect(await screen.findByRole('region', { name: 'Dados do Perfil' })).toBeInTheDocument()
  })

  it('separates exam history from biomarkers and supports direct navigation', async () => {
    window.location.hash = '#biomarcadores'
    const user = userEvent.setup()
    renderApp()
    const navigation = await screen.findByRole('navigation', { name: 'Sub-navegação de Saúde' })
    expect(await screen.findByText(/Painel de Biomarcadores Derivados/i)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /Exames laboratoriais e referências/i })).not.toBeInTheDocument()
    await waitFor(() => expect(window.location.hash).toBe('#biomarkers'))
    await user.click(within(navigation).getByRole('button', { name: /^Exames$/ }))
    expect(await screen.findByRole('heading', { name: /Exames laboratoriais e referências/i })).toBeInTheDocument()
    expect(screen.queryByText(/Painel de Biomarcadores Derivados/i)).not.toBeInTheDocument()
    expect(window.location.hash).toBe('#labs')
    await user.click(within(navigation).getByRole('button', { name: 'Biomarcadores' }))
    expect(await screen.findByText(/Painel de Biomarcadores Derivados/i)).toBeInTheDocument()
    expect(window.location.hash).toBe('#biomarkers')
  })

  it('keeps a pending check-in autosave alive when navigating away from overview', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Energia nível 3' })).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Energia nível 3' }))
    fireEvent.click(screen.getByRole('button', { name: /^saúde$/i }))

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(
        expect.stringMatching(/^\/api\/checkins\//),
        expect.objectContaining({ method: 'PUT' }),
      )
    }, { timeout: 3000 })
  })

  it('keeps one pending check-in save while changing models and hiding its widget', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Energia nível 3' })).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Energia nível 3' }))
    fireEvent.change(screen.getByLabelText('Modelo'), { target: { value: 'day' } })
    fireEvent.change(screen.getByLabelText('Modelo'), { target: { value: 'modular' } })
    fireEvent.click(screen.getByRole('button', { name: 'Personalizar' }))

    const editor = screen.getByRole('dialog', { name: 'Personalizar painel' })
    fireEvent.click(within(editor).getByRole('button', { name: 'Remover Check-in' }))
    fireEvent.click(within(editor).getByRole('button', { name: 'Salvar alterações' }))
    expect(screen.getByTestId('dashboard-modular')).toBeInTheDocument()
    expect(screen.queryByTestId('dashboard-checkin-slot')).not.toBeInTheDocument()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(
        expect.stringMatching(/^\/api\/checkins\//),
        expect.objectContaining({ method: 'PUT' }),
      )
    }, { timeout: 3000 })
  })

  it('matches the focused day layout and opens the same check-in in a dialog', async () => {
    renderApp()

    fireEvent.change(screen.getByLabelText('Modelo'), { target: { value: 'day' } })
    expect(await screen.findByTestId('dashboard-day')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Orientação do dia' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Conteúdo principal do dia' })).toBeInTheDocument()
    expect(screen.getByRole('complementary', { name: 'Contexto e rotina do dia' })).toBeInTheDocument()
    expect(screen.queryByTestId('dashboard-checkin-slot')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Registrar check-in' }))
    const dialog = await screen.findByRole('dialog', { name: 'Check-in diário' })
    expect(within(dialog).getByRole('button', { name: 'Energia nível 3' })).toBeInTheDocument()
    fireEvent.click(within(dialog).getByRole('button', { name: 'Energia nível 2' }))

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalledWith(
        expect.stringMatching(/^\/api\/checkins\//),
        expect.objectContaining({ method: 'PUT' }),
      )
    }, { timeout: 3000 })
  })

  it('persists selected tab across refresh via localStorage', async () => {
    localStorage.setItem('longevidade_active_tab', 'supplements')
    renderApp()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalled()
    })

    expect(await screen.findByRole('heading', { name: /suplementos e rotina/i }, { timeout: 5000 })).toBeInTheDocument()
  })

  it('navigates to Perfil sub-tabs (Integrações and Diagnóstico & Sistema) seamlessly', async () => {
    const user = userEvent.setup()
    renderApp()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalled()
    })

    // Navega para Perfil
    await user.click(screen.getByRole('button', { name: /^perfil$/i }))
    expect(await screen.findByRole('region', { name: 'Dados do Perfil' })).toBeInTheDocument()

    // Clica na sub-aba Integrações (presente na sub-barra e no seletor interno)
    const integracoesBtns = screen.getAllByRole('button', { name: /^integrações$/i })
    await user.click(integracoesBtns[0])
    expect(await screen.findByText(/fontes de dados e dispositivos conectados/i)).toBeInTheDocument()
    expect(screen.getByText(/zepp os \(amazfit\)/i)).toBeInTheDocument()
    expect(screen.getAllByText(/google health/i).length).toBeGreaterThan(0)

    // Clica na sub-aba Diagnóstico e Sistema
    const sistemaBtns = screen.getAllByRole('button', { name: /diagnóstico e sistema/i })
    await user.click(sistemaBtns[0])
    expect(await screen.findByRole('heading', { name: /armazenamento local/i })).toBeInTheDocument()
  })

  it('supports direct deep link for #integrations and #system', async () => {
    window.location.hash = '#integrations'
    renderApp()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalled()
    })

    expect(await screen.findByText(/fontes de dados e dispositivos conectados/i)).toBeInTheDocument()
  })

  it('allows expanding and collapsing Análises in Overview', async () => {
    const user = userEvent.setup()
    renderApp()

    await waitFor(() => {
      expect(requestJsonMock).toHaveBeenCalled()
    })

    const toggleBtn = screen.getByRole('button', { name: /exibir detalhes de análises/i })
    expect(toggleBtn).toBeInTheDocument()
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'false')

    await user.click(toggleBtn)
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('button', { name: /ocultar detalhes de análises/i })).toBeInTheDocument()
  })

  it('opens onboarding wizard automatically when profile has onboarding_completed = false', async () => {
    requestJsonMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input)
      if (path === '/api/profile') {
        return {
          name: 'Paciente',
          onboarding_completed: false,
        }
      }
      if (path.startsWith('/api/metrics?')) return []
      if (path === '/api/labs') return []
      if (path.startsWith('/api/supplements?date_ref=')) return []
      if (path.startsWith('/api/supplements/logs/')) return []
      if (path === '/api/supplements/audit-logs') return []
      if (path === '/api/ai/settings') return { active_provider: 'openrouter', selected_model: 'deepseek/deepseek-v4-flash-0731', privacy_mode: 'minimal' }
      if (path === '/api/ai/history') return []
      if (path === '/api/phenoage/history') return []
      if (path === '/api/kdm/latest') return { status: 'incomplete', missing_biomarkers: ['rhr_bpm'] }
      if (path === '/api/n-of-1') return []
      if (path === '/api/cgm/summary') return []
      if (path.startsWith('/api/compliance/history')) return []
      if (path === '/api/zepp/status') return { configured: false }
      if (path === '/api/workouts/hevy/status') return { connected: false }
      if (path === '/api/google-health/status') return { connected: false }
      return {}
    })

    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Bem-vindo ao Longevidade Hub')).toBeInTheDocument()
      expect(screen.getByText('Dados Pessoais e Parâmetros Clínicos')).toBeInTheDocument()
    }, { timeout: 3000 })
  })

  it('isolates #personal and directs the student area to owner authentication', async () => {
    window.location.hash = '#personal'

    renderApp()

    // O cabeçalho clínico principal com abas de saúde e exames não deve ser renderizado
    await waitFor(() => {
      expect(screen.queryByRole('navigation', { name: /Navegação Principal/i })).not.toBeInTheDocument()
      expect(screen.getByText('PORTAL DO PERSONAL')).toBeInTheDocument()
      expect(screen.getByText(/Modo Isolado/i)).toBeInTheDocument()
    }, { timeout: 4000 })

    // Clica no botão de desbloqueio da Área do Aluno
    const unlockBtn = screen.getByRole('button', { name: /Área do Aluno/i })
    fireEvent.click(unlockBtn)

    await waitFor(() => expect(window.location.hash).toBe('#overview'))
  })

  it('distinguishes unworn nocturnal metrics from measured sensors and historical VO2 Max', async () => {
    const today = formatLocalDateKey(new Date())
    const original = requestJsonMock.getMockImplementation()!
    requestJsonMock.mockImplementation((input, init) => {
      if (String(input).startsWith('/api/metrics?')) {
        return Promise.resolve([
          {
            date_ref: today,
            steps: 1720,
            sleep_minutes: 0,
            rhr_bpm: null,
            hrv_ms: null,
            respiratory_rate_rpm: null,
            spo2_avg_pct: 98.5,
            calories: 57,
            vo2_max: 41.08,
            vo2_max_measured_at: '2026-07-26',
            source: 'Zepp',
            metric_provenance: {
              steps: { source: 'Zepp', sample_count: 1 },
              spo2_avg_pct: { source: 'Zepp', sample_count: 2 },
            },
          },
        ])
      }
      return original(input, init)
    })

    renderApp()

    expect(await screen.findByText('1.720')).toBeInTheDocument()
    expect(screen.queryByText('0h 00m')).not.toBeInTheDocument()
    expect(screen.getAllByText('Não registrado').length).toBe(4)
    expect(screen.getAllByText('Sem leitura noturna').length).toBe(3)
    expect(screen.getByText('Sem leitura nesta data')).toBeInTheDocument()
    expect(screen.getAllByText('Via Zepp').length).toBe(2)
    expect(screen.getByText('Último • 26/07')).toBeInTheDocument()
    expect(screen.queryByText('Medido')).not.toBeInTheDocument()
  })

  it('shows interrupted sync badge with detailed reason from /api/metrics/sync/status', async () => {
    const original = requestJsonMock.getMockImplementation()!
    requestJsonMock.mockImplementation((input, init) => {
      if (String(input) === '/api/metrics/sync/status') {
        return Promise.resolve({
          active: false,
          last_status: 'interrupted',
          last_error: 'Sincronização anterior interrompida antes da conclusão (etapa: zepp).',
        })
      }
      return original(input, init)
    })

    renderApp()

    const badge = await screen.findByRole('button', { name: /sincronização interrompida/i })
    expect(badge).toBeInTheDocument()
    expect(badge).toHaveAttribute(
      'title',
      expect.stringContaining('etapa: zepp'),
    )
  })
})
