import { test, expect } from '@playwright/test'

test('check-in único na abertura e no retorno, com dia e intervalo preservados', async ({ page }) => {
  const saves: string[] = []
  await page.route('**/api/**', async route => {
    const { pathname, searchParams } = new URL(route.request().url())
    if (pathname.startsWith('/api/checkins/') && route.request().method() !== 'GET') saves.push(pathname)
    if (pathname === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
    if (pathname === '/api/profile') return route.fulfill({ json: { onboarding_completed: true } })
    if (pathname === '/api/metrics') return route.fulfill({ json: [{
      date_ref: searchParams.get('end_date'), source: 'Zepp', hrv_ms: 35, rhr_bpm: 63, respiratory_rate_rpm: 14.2, spo2_avg_pct: 98,
    }] })
    if (pathname === '/api/dashboard/day') return route.fulfill({ status: 503, json: {} })
    if (pathname === '/api/daily-guidance') return route.fulfill({ json: { state: 'insufficient_data', factors: [], limitations: [] } })
    if (pathname.includes('checkins')) return route.fulfill({ json: { date_ref: pathname.split('/').pop() } })
    return route.fulfill({ json: [] })
  })
  // Simula um módulo entregue depois da primeira renderização da aplicação.
  await page.route('**/components/PhenoAgeWidget.tsx*', async route => {
    await new Promise(resolve => setTimeout(resolve, 350))
    await route.continue()
  })
  await page.goto('/#overview')
  const checkin = page.getByRole('button', { name: 'Energia nível 3' })
  await expect(checkin).toHaveCount(1)
  await page.reload()
  await expect(checkin).toHaveCount(1)
  const cards = page.getByRole('region', { name: 'Métricas do Dia' })
  for (const value of ['63 bpm', '35 ms', '14,2 rpm', '98%']) {
    await expect(cards.getByLabel(value, { exact: true })).toHaveCount(1)
  }
  await page.getByLabel('Dia Anterior').click()
  const date = await page.getByLabel('Data do painel').inputValue()
  const model = page.getByLabel('Modelo', { exact: true })
  for (const name of ['day', 'modular', 'trends', 'hub3', 'classic']) {
    const options = page.locator('.fv-mobile-options:not([open]) summary')
    if (await options.isVisible()) await options.click()
    await model.selectOption(name)
    await expect(page.getByLabel('Data do painel')).toHaveValue(date)
    await expect(page.getByRole('radio', { name: 'Últimos 7 dias' })).toHaveCount(['modular', 'trends'].includes(name) ? 1 : 0)
    if (name === 'trends') await page.getByRole('radio', { name: 'Últimos 7 dias' }).click()
    if (name === 'hub3') {
      await expect(page.getByText(/Não foi possível carregar a prontidão/)).toBeVisible()
      await expect(page.getByRole('region', { name: 'Insights de saúde' }).getByRole('alert')).toHaveText('Não foi possível carregar os insights.')
      await page.getByRole('button', { name: 'Registrar check-in', exact: true }).click()
      await expect(checkin).toHaveCount(1)
      await page.keyboard.press('Escape')
    }
  }
  await expect(checkin).toHaveCount(1)
  await expect(checkin).toBeEnabled()
  expect(saves).toEqual([])
  await checkin.click()
  await model.selectOption('trends')
  await expect(page.getByRole('radio', { name: 'Últimos 7 dias' })).toHaveAttribute('aria-checked', 'true')
  await model.selectOption('classic')
  await expect(checkin).toHaveAttribute('aria-pressed', 'true')
  await expect.poll(() => saves.length).toBe(1)
})
