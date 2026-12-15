import { test, expect } from '@playwright/test'

for (const theme of ['dark', 'light'] as const) {
  for (const width of [320, 1440]) test(`navegação em ${width}px e estados em português no tema ${theme}`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: width === 320 ? 700 : 900 })
    await page.addInitScript(value => localStorage.setItem('longevity-hub-theme', value), theme)
    await page.route('**/api/**', async route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/daily-guidance') return route.fulfill({ json: { state: 'insufficient_data', label: 'unavailable', confidence: 'unavailable', factors: [], limitations: [] } })
      if (path === '/api/quality/daily') return route.fulfill({ json: { confidence: 'unavailable' } })
      if (path === '/api/profile') return route.fulfill({ json: { onboarding_completed: true } })
      if (path === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
      return route.fulfill({ json: [] })
    })
    await page.goto('/')
    const logout = page.getByRole('button', { name: 'Sair da conta do proprietário' })
    const themeControl = page.getByRole('button', { name: /Alternar para tema/ })
    const logoutBox = await logout.boundingBox()
    const themeBox = await themeControl.boundingBox()
    expect(logoutBox).not.toBeNull()
    expect(themeBox).not.toBeNull()
    expect(logoutBox!.x).toBeGreaterThan(themeBox!.x)
    expect(Math.abs(logoutBox!.y - themeBox!.y)).toBeLessThan(10)
    expect(logoutBox!.height).toBeGreaterThanOrEqual(44)
    expect(logoutBox!.x + logoutBox!.width).toBeLessThanOrEqual(width)
    const navigation = page.getByRole('navigation', { name: 'Navegação Principal' })
    await expect(navigation).toBeVisible()
    for (const label of ['Hoje', 'Saúde', 'Treinos', 'Rotina', 'IA e Copiloto', 'Perfil']) {
      const button = navigation.getByRole('button', { name: label, exact: true })
      await button.scrollIntoViewIfNeeded()
      await expect(button).toBeVisible()
      expect(await button.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true)
      expect((await button.boundingBox())?.height).toBeGreaterThanOrEqual(44)
    }
    await expect(page.getByRole('heading', { name: 'Dados insuficientes' })).toBeVisible()
    await expect(page.getByText('Dados insuficientes', { exact: true }).first()).not.toContainText('%')
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.screenshot({ path: testInfo.outputPath('viewport.png') })
    const health = navigation.getByRole('button', { name: 'Saúde', exact: true })
    await health.focus()
    await expect(health).toBeFocused()
    await page.keyboard.press('Enter')
    await expect(health).toHaveAttribute('aria-current', 'page')
  })
}

for (const theme of ['dark', 'light'] as const) {
  for (const width of [375, 1280]) test(`Hub 3.0 responsivo em ${width}px e tema ${theme}`, async ({ page }) => {
    await page.setViewportSize({ width, height: width === 375 ? 812 : 800 })
    await page.clock.setFixedTime(new Date('2026-11-28T15:00:00Z'))
    await page.addInitScript(value => localStorage.setItem('longevity-hub-theme', value), theme)
    await page.route('**/api/**', async route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
      if (path === '/api/profile') return route.fulfill({ json: { onboarding_completed: true, timezone: 'America/Sao_Paulo' } })
      if (path === '/api/quality/daily') return route.fulfill({ json: { confidence: 'unavailable' } })
      if (path === '/api/dashboard/day') return route.fulfill({ json: {
        date_ref: new URL(route.request().url()).searchParams.get('date_ref'), score: null, label: 'Em calibração', method_version: 'health-scoring@2.0.0',
        classification: null, state: 'insufficient_data', confidence: 'unavailable', confidence_index: 0,
        primary_action: 'Confira a cobertura dos indicadores antes de interpretar a prontidão.',
        factors: [], limitations: [], coverage: { objective_components: 2, objective_weight: 0.67, status: 'partial' },
        components: [{ metric_key: 'sleep_composite', weight: 35 / 90, score: 84 }, { metric_key: 'readiness_heart_rate', weight: 25 / 90, score: 78 }],
        indicators: { hrv_nightly: {
          metric_key: 'hrv_nightly', label: 'VFC · RMSSD noturno', value: 38, unit: 'ms',
          score: null, classification: null, status: 'calibrating', confidence: 'unavailable',
          baseline: { kind: 'provisional', window_days: 14, valid_days: 6, required_days: 9, recent_valid_days: 2, required_recent_days: 3 },
          metric_provenance: { coverage_pct: 92.3, max_gap_minutes: 45, signal_quality: 'unknown' },
        } }, comparisons: {
          previous_day: { score: null, delta: null, comparable: false },
          previous_7_days: { average: null, days_with_score: 0, comparable_days: 0, delta: null },
        },
      } })
      if (path === '/api/dashboard/series') return route.fulfill({ json: { metric: 'readiness', label: 'Prontidão diária', points: [] } })
      if (path === '/api/dashboard/insights') return route.fulfill({ json: {
        sleep_deficit: Object.fromEntries([7, 14, 30].map(window_days => [String(window_days), {
          window_days, observed_days: 0, required_days: window_days === 7 ? 5 : window_days === 14 ? 10 : 21,
          deficit_minutes: null, status: 'insufficient_data',
        }])), insights: [],
      } })
      if (path === '/api/dashboard/weekly') return route.fulfill({ json: {
        week_start: '2026-11-23', week_end: '2026-11-29', as_of: '2026-11-28', timezone: 'America/Sao_Paulo',
        in_progress: true, coverage: { days_with_readiness: 0, scored_days: 0, days_elapsed: 6, comparable_method: false },
        average_readiness: null,
        previous_week: { average_readiness: null, comparable_days: 0, delta: null, comparable: false },
        days: [{ date_ref: '2026-11-27', readiness: null, sleep_minutes: null, sleep_eligible: false, sleep_status: 'no_observation', checkin: true }],
        training: { session_count: 0, record_count: 0, sources: [], source_counts: [], deduplication: 'not_cross_source_deduplicated' },
        checkin_days: 0, report_markdown: '# Resumo semanal de saúde\nDados insuficientes.',
      } })
      if (path === '/api/metrics') return route.fulfill({ json: [] })
      if (path === '/api/daily-guidance') return route.fulfill({ json: { state: 'insufficient_data', label: 'unavailable', confidence: 'unavailable', factors: [], limitations: [] } })
      return route.fulfill({ json: [] })
    })

    await page.goto('/')
    await page.getByLabel('Modelo').first().selectOption('hub3')
    await expect(page.getByRole('heading', { name: 'Longevidade Hub 3.0', exact: true })).toBeVisible()
    await expect(page.getByRole('region', { name: 'Prontidão diária' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Sem nota', exact: true })).toBeVisible()
    await expect(page.getByText('2/3 sinais', { exact: true })).toBeVisible()
    await page.getByText('Detalhes da prontidão e dos sinais', { exact: true }).click()
    const hrv = page.getByRole('article', { name: 'VFC · RMSSD noturno' })
    await expect(hrv.getByText('38 ms', { exact: true })).toBeVisible()
    await expect(hrv.getByText('6/9 noites válidas em 14 dias · 2/3 nos últimos 7 dias · referência provisória')).toBeVisible()
    await hrv.getByText('Histórico, referência e metodologia').click()
    await expect(hrv.getByText('92,3% · maior lacuna de 45 min')).toBeVisible()
    await expect(page.getByRole('region', { name: 'Pilares da saúde' })).toBeVisible()
    await expect(page.getByRole('region', { name: 'Calendário de saúde' })).toBeVisible()
    await expect(page.getByRole('region', { name: 'Insights de saúde' })).toBeVisible()
    await expect(page.getByRole('region', { name: 'Resumo semanal' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Baixar relatório semanal em Markdown' })).toBeVisible()

    const calendar = page.getByRole('region', { name: 'Calendário de saúde' })
    const currentDay = calendar.getByRole('button', { name: /28 de nov.*sem dados/i })
    await currentDay.focus()
    await expect(currentDay).toHaveAttribute('aria-pressed', 'true')
    await expect(currentDay).toMatchAriaSnapshot(`- button /28 de nov.*sem dados/ [pressed]`)
    const touchTarget = await currentDay.boundingBox()
    expect(touchTarget?.width).toBeGreaterThanOrEqual(44)
    expect(touchTarget?.height).toBeGreaterThanOrEqual(44)
    await page.keyboard.press('ArrowLeft')
    const previousDay = calendar.getByRole('button', { name: /27 de nov.*sem dados/i })
    await expect(previousDay).toBeFocused()
    await expect(previousDay).toHaveAttribute('aria-pressed', 'false')
    await calendar.getByRole('button', { name: 'Período anterior', exact: true }).click()
    await expect(calendar.getByRole('button', { name: /31 de out.*sem dados/i })).toBeVisible()
    await calendar.getByRole('button', { name: 'Próximo período', exact: true }).click()
    await expect(currentDay).toHaveAttribute('aria-pressed', 'true')
    await page.getByText('Evidências por dia', { exact: true }).click()
    await expect(page.getByText('Sono · sem medição', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: /Abrir indicadores de 27 de nov/i }).click()
    await expect(page.getByRole('group', { name: 'Data dos indicadores' })).toBeFocused()
    await expect(previousDay).toHaveAttribute('aria-pressed', 'true')

    const root = page.locator('html')
    await expect(root).toHaveClass(new RegExp(`\\b${theme}\\b`))
    await page.getByRole('button', { name: /Alternar para tema/ }).click()
    await expect(root).toHaveClass(new RegExp(`\\b${theme === 'dark' ? 'light' : 'dark'}\\b`))

    await page.getByRole('button', { name: 'Ano', exact: true }).click()
    await expect(page.getByRole('button', { name: /sem dados/i }).first()).toBeVisible()
    const responsiveWidth = await page.evaluate(() => ({
      viewport: innerWidth,
      document: document.documentElement.scrollWidth,
      body: document.body.scrollWidth,
    }))
    expect(responsiveWidth.document, JSON.stringify(responsiveWidth)).toBeLessThanOrEqual(responsiveWidth.viewport)
  })
}
