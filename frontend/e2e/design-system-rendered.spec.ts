import { expect, test } from '@playwright/test'

// Separate from screenshot matching. Protect the colors resolved by the browser,
// including SVG currentColor and focus, even if a screenshot is later promoted.
for (const theme of ['light', 'dark']) {
  test(`C31 e C32 · estilos computados, pulso e SVG em ${theme}`, async ({ page }) => {
    const day = '2026-11-28'
    const dark = theme === 'dark'
    await page.clock.setFixedTime(new Date(day + 'T15:00:00Z'))
    await page.addInitScript(mode => {
      localStorage.setItem('longevity-hub-theme', mode)
      localStorage.setItem('longevidade_dashboard_preferences_v1', JSON.stringify({ active: 'hub3' }))
    }, theme)
    await page.route('**/api/**', route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
      if (path === '/api/profile') return route.fulfill({ json: { onboarding_completed: true } })
      if (path === '/api/dashboard/day') return route.fulfill({ json: {
        date_ref: day, method_version: 'health-scoring@2.1.0', score: 48,
        label: 'Baixa', classification: 'Baixa', confidence: 'low', confidence_index: 59,
        coverage: { objective_components: 3, objective_weight: 1, status: 'complete' },
        components: ['sleep_composite', 'hrv_nightly', 'readiness_heart_rate'].map(
          (metric_key, i) => ({ metric_key, score: 48, weight: [35, 30, 25][i] / 90 }),
        ),
        indicators: {}, factors: [], limitations: [],
        comparisons: {
          previous_day: { score: null, delta: null, comparable: false },
          previous_7_days: { average: null, days_with_score: 0, comparable_days: 0, delta: null },
        },
      } })
      if (path.startsWith('/api/dashboard/') || path === '/api/daily-guidance') {
        return route.fulfill({ status: 503, json: {} })
      }
      return route.fulfill({ json: [] })
    })
    await page.goto('/#overview')
    const mark = page.locator('header img.brand-mark').first()
    await expect(mark).toBeVisible()
    await mark.evaluate(async element => { await (element as HTMLImageElement).decode() })
    const ring = page.getByRole('img', { name: 'Prontidão diária 48 de 100' })
    await expect(ring).toBeVisible()
    const arc = ring.locator('circle').last()
    await expect(arc).toHaveCSS('stroke-width', '7px')
    await expect(arc).toHaveCSS('stroke', dark ? 'rgb(255, 197, 122)' : 'rgb(169, 81, 7)')
    await expect(arc).toHaveCSS('stroke-linecap', 'round')
    await expect(ring.getByText('de 100')).toHaveCSS('color', dark ? 'rgb(176, 201, 199)' : 'rgb(67, 94, 98)')
    const action = page.getByRole('button', { name: 'Registrar medição manual' })
    await expect(action).toHaveCSS('border-radius', '12px')
    await action.focus()
    await expect(action).toBeFocused()
    await expect(action).toHaveCSS('background-color', dark ? 'rgb(90, 219, 195)' : 'rgb(0, 107, 91)')
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  })
}
