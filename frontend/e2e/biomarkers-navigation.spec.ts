import { test, expect } from '@playwright/test'

for (const theme of ['dark', 'light']) for (const width of [375, 1280]) {
  test(`contadores correspondem aos cartões visíveis em ${width}px no tema ${theme}`, async ({ page }) => {
    const metric = (category: string, id: string, value: number | null) => ({
      category, metric_id: id, display_name: `Indicador ${id}`, value,
      status: value === null ? 'missing_inputs' : 'calculated',
      missing_inputs: [], algorithm_version: 'synthetic',
    })
    await page.setViewportSize({ width, height: 800 })
    await page.addInitScript(value => localStorage.setItem('longevity-hub-theme', value), theme)
    await page.route('**/api/**', route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
      if (path === '/api/profile') return route.fulfill({ json: { onboarding_completed: true } })
      if (path !== '/api/biomarkers/derived') return route.fulfill({ json: [] })
      return route.fulfill({ json: {
        collected_at: '2026-03-10', available_dates: ['2026-03-10'], cohort: 'nhanes',
        context: { chronological_age: 45, biological_sex: 'male' },
        metrics_by_category: {
          biological_age: [metric('biological_age', 'phenoage', 41)],
          metabolic_insulin: [metric('metabolic_insulin', 'homa_ir', 1.45), metric('metabolic_insulin', 'mcauley_index', null)],
          direct_biomarkers: [metric('direct_biomarkers', 'hs_crp', 1.34)],
          body_composition: [metric('body_composition', 'bmi', 33)],
          extra: [metric('extra', 'unavailable', null)],
        },
        direct_biomarkers_series: { hs_crp: [{ collected_at: '2026-03-10', value: 1.34, unit: 'mg/L' }] },
      } })
    })
    await page.goto('/#biomarkers')
    const groups = {
      'Faixa Ótima': ['phenoage'], 'Faixa Normal': ['homa_ir'],
      'Atenção': ['hs_crp'], 'Alerta': ['bmi'], 'Pendentes': ['mcauley_index', 'unavailable'],
    }
    for (const [label, ids] of Object.entries(groups)) {
      const filter = page.getByRole('button', { name: new RegExp(`^${label} [0-9]+`) })
      await expect(filter).toBeVisible()
      const count = Number((await filter.innerText()).match(/\d+/)?.[0])
      expect(count).toBe(ids.length)
      await filter.click()
      const cards = page.locator('[data-metric-id]').filter({ visible: true })
      await expect(cards).toHaveCount(count)
      expect(await cards.evaluateAll(nodes => nodes.map(node => node.getAttribute('data-metric-id')).sort())).toEqual([...ids].sort())
      for (const id of ids) await expect(page.getByText(`Indicador ${id}`, { exact: true })).toBeVisible()
    }
    await page.getByRole('button', { name: 'Todos', exact: true }).click()
    await page.locator('#derived-search-input').fill('McAuley')
    await expect(page.locator('[data-metric-id]')).toHaveCount(1)
    await expect(page.locator('[data-metric-id="mcauley_index"]')).toBeVisible()
    await expect(page.getByRole('button', { name: /^Pendentes 1/ })).toBeVisible()
    await page.getByText(/Cálculos cardiovasculares/).click()
    await expect(page.getByTestId('ratio-apob-apoa1')).toBeVisible()
    await expect(page.locator('[data-metric-id]')).toHaveCount(1)
  })
}

for (const theme of ['dark', 'light']) for (const width of [320, 1440]) {
  test(`exames e biomarcadores separados em ${width}px no tema ${theme}`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: width === 320 ? 700 : 900 })
    await page.addInitScript(value => localStorage.setItem('longevity-hub-theme', value), theme)
    await page.route('**/api/**', async route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
      if (path === '/api/profile') return route.fulfill({ json: { onboarding_completed: true } })
      if (path === '/api/biomarkers/derived') return route.fulfill({ json: { metrics_by_category: {}, available_dates: [], direct_biomarkers_series: {} } })
      return route.fulfill({ json: [] })
    })
    await page.goto('/#labs')
    const navigation = page.getByRole('navigation', { name: 'Sub-navegação de Saúde' })
    await expect(page.getByRole('heading', { name: 'Exames laboratoriais e referências' })).toBeVisible()
    await expect(page.getByText('Painel de Biomarcadores Derivados & Modelos Clínicos')).toHaveCount(0)
    const biomarkers = navigation.getByRole('button', { name: 'Biomarcadores' })
    await biomarkers.focus()
    await page.keyboard.press('Enter')
    await expect(page).toHaveURL(/#biomarkers$/)
    await expect(biomarkers).toHaveAttribute('aria-current', 'page')
    await expect(page.getByText('Painel de Biomarcadores Derivados & Modelos Clínicos')).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Exames laboratoriais e referências' })).toHaveCount(0)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.screenshot({ path: testInfo.outputPath('biomarcadores.png') })
    await page.reload()
    await expect(page.getByText('Painel de Biomarcadores Derivados & Modelos Clínicos')).toBeVisible()
    await navigation.getByRole('button', { name: 'Exames', exact: true }).click()
    await expect(page).toHaveURL(/#labs$/)
    await expect(page.getByRole('button', { name: 'Importar laudo' })).toBeVisible()
  })
}
