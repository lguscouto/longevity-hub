import { expect, test } from '@playwright/test'

for (const theme of ['light', 'dark']) {
  test(`C01 C05 C09 C14 C15 · dados por fonte, recuperação e navegação em ${theme}`, async ({ page }) => {
    const day = '2026-11-28'
    await page.clock.setFixedTime(new Date(day + 'T14:00:00Z'))
    await page.addInitScript(value => {
      localStorage.setItem('longevity-hub-theme', value)
      localStorage.setItem('longevidade_dashboard_preferences_v1', JSON.stringify({ active: 'hub3' }))
    }, theme)
    let unavailable = false
    let hold = false
    let resume!: () => void
    const gate = new Promise<void>(resolve => { resume = resolve })
    await page.route('**/api/**', async route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/labs') {
        if (hold) await gate
        if (unavailable) return route.fulfill({ status: 503, json: {} })
        return route.fulfill({ json: ['hba1c', 'triglycerides', 'hemoglobin'].map((metric_key, i) => ({
          id: i + 1, metric_key, metric_name: metric_key, collected_at: day, value: [5.2, 90, 14][i], unit: ['%', 'mg/dL', 'g/dL'][i],
        })) })
      }
      if (path === '/api/cgm/summary') return route.fulfill({ json: [{ date_ref: day, mean_glucose: 108, total_readings: 9 }] })
      if (path === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
      if (path === '/api/profile') return route.fulfill({ json: { onboarding_completed: true } })
      if (path.startsWith('/api/dashboard/') || path === '/api/daily-guidance') return route.fulfill({ status: 503, json: {} })
      return route.fulfill({ json: [] })
    })
    await page.goto('/#overview')
    await expect(page.getByText('3/3 registros', { exact: true }).first()).toBeVisible()
    hold = unavailable = true
    await page.goto('/#labs')
    await expect(page.getByText('Atualizando exames…')).toBeVisible()
    await expect(page.getByText(/Hemoglobina Glicada \(HbA1c\):/).first()).toBeVisible()
    await expect(page.getByText('Nenhum exame cadastrado')).toHaveCount(0)
    resume()
    const retry = page.getByRole('button', { name: 'Tentar carregar os dados novamente' })
    await expect(retry).toHaveCount(1)
    unavailable = false
    await retry.focus()
    await page.keyboard.press('Enter')
    await expect(page.getByText(/Hemoglobina Glicada \(HbA1c\):/).first()).toBeVisible()
    await expect(page.getByText('Hemoglobina:', { exact: true }).first()).toBeVisible()
    await expect(page.getByRole('region', { name: 'Resultados dos exames' })).toBeFocused()
    const create = page.getByRole('button', { name: /Novo Painel de Exames/ })
    await expect(create).toHaveClass(/bg-action-primary/)
    const dark = theme === 'dark'
    await expect(create).toHaveCSS('background-color', dark ? 'rgb(85, 198, 187)' : 'rgb(14, 110, 105)')
    await expect(create).toHaveCSS('color', dark ? 'rgb(16, 33, 34)' : 'rgb(240, 248, 245)')
    await expect(page.locator('body')).toHaveCSS('background-color', dark ? 'rgb(11, 23, 28)' : 'rgb(244, 248, 247)')
    await expect(page.locator('header img[src="/longevidade-icon.svg"]').first()).toBeVisible()
    const routine = page.getByRole('button', { name: /^Rotina/ })
    await routine.focus()
    await page.keyboard.press('Enter')
    await expect(routine).toHaveAttribute('aria-current', 'page')
  })

  test(`C09 · entrada direta aguarda o sucesso vazio em ${theme}`, async ({ page }) => {
    await page.addInitScript(value => localStorage.setItem('longevity-hub-theme', value), theme)
    let resume!: () => void
    const gate = new Promise<void>(resolve => { resume = resolve })
    await page.route('**/api/**', async route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
      if (path === '/api/profile') return route.fulfill({ json: { onboarding_completed: true } })
      if (path === '/api/labs') await gate
      return route.fulfill({ json: [] })
    })
    await page.goto('/#labs')
    await expect(page.getByText('Carregando exames…')).toBeVisible()
    await expect(page.getByText('Nenhum exame cadastrado')).toHaveCount(0)
    resume()
    await expect(page.getByText('Nenhum exame cadastrado')).toBeVisible()
  })
}
