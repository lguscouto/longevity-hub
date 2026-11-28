import { test, expect } from '@playwright/test'

for (const theme of ['dark', 'light'] as const) {
  for (const width of [320, 1440]) {
    test(`painel Zepp em ${width}px no tema ${theme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await page.addInitScript((value) => localStorage.setItem('longevity-hub-theme', value), theme)
      await page.route('**/api/**', async (route) => {
        const path = new URL(route.request().url()).pathname
        if (path === '/api/owner/session') return route.fulfill({ json: { authenticated: true } })
        if (path === '/api/profile') return route.fulfill({ json: { onboarding_completed: true } })
        if (path === '/api/daily-guidance') return route.fulfill({ json: { state: 'insufficient_data', label: 'unavailable', confidence: 'unavailable', factors: [], limitations: [] } })
        if (path === '/api/quality/daily') return route.fulfill({ json: { confidence: 'unavailable' } })
        if (path === '/api/zepp/capabilities') return route.fulfill({ json: { streams: [] } })
        if (path === '/api/zepp/daily') return route.fulfill({ json: {
          date_ref: '2026-11-12',
          metrics: {
            sleep_score: 88,
            sleep_minutes: 420,
            sleep_time_in_bed_min: 475,
            sleep_efficiency_pct: 88.4,
            sleep_latency_min: 10,
            sleep_lingering_min: 15,
            nap_minutes: 25,
            nap_count: 1,
            daily_distance_m: 3450,
            vo2_max: 45,
            vo2_max_modality: 'run',
            vo2_max_measured_at: '2026-11-12',
            hourly_steps: {
              hourly: Array.from({ length: 24 }, (_, hour) => (hour === 9 ? 1500 : 120)),
              total_steps: 4260,
              active_minutes: 45,
              sedentary_minutes: 1395,
            },
          },
          quality: [],
          sleep_episodes: [{ stages: [{
            stage: 'deep', start_time: '2026-11-12T22:00:00-03:00', end_time: '2026-11-12T22:30:00-03:00',
          }] }],
          oxygen_events: [], lactate_threshold: [], charge_insights: [],
        } })
        if (path === '/api/zepp/nutrition') return route.fulfill({ json: { items: [], totals: { items_count: 0 } } })
        if (path === '/api/zepp/series') return route.fulfill({ json: { points: [] } })
        return route.fulfill({ json: [] })
      })

      await page.goto('/')
      await page.getByRole('navigation', { name: 'Navegação Principal' }).getByRole('button', { name: 'Saúde' }).click()
      await page.getByRole('navigation', { name: 'Sub-navegação de Saúde' }).getByRole('button', { name: 'Sono' }).click()
      const summary = page.getByText('Séries e indicadores do Zepp')
      await expect(summary).toBeVisible()
      await summary.click()
      await expect(page.getByRole('heading', { name: 'Resumo de sono do último dia' })).toBeVisible()
      await expect(page.getByRole('img', { name: 'Hipnograma com 1 intervalos de estágio' })).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    })
  }
}
