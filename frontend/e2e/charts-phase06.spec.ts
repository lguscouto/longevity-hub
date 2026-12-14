import { expect, test } from '@playwright/test'

for (const width of [375, 1280]) for (const theme of ['light', 'dark']) {
  test('tempo civil e leitura alternativa ' + width + theme, async ({ page }, info) => {
    await page.setViewportSize({ width, height: 850 })
    await page.emulateMedia({ reducedMotion: 'reduce', colorScheme: theme })
    await page.route('**/api/**', route => route.fulfill({ json: {} }))
    await page.goto('/e2e/charts-test.html?' + theme)
    const bars = page.locator('[role="button"][aria-label$=" passos"]')
    const tip = page.getByRole('status', { name: 'Detalhes de passos' })
    for (const [range,count] of [['7D',4],['30D',5],['90D',6]] as const) {
      await page.getByText(range, { exact: true }).first().click()
      await expect(bars).toHaveCount(count)
      const zero = bars.nth(count-2)
      await zero.focus()
      await zero.press('Enter')
      await expect(tip).toContainText('25/10/2026')
      if (info.project.name === 'mobile') await bars.last().tap()
      else await bars.last().hover()
      await expect(tip).toContainText('26/10/2026')
      await expect(tip).toContainText('50.000')
      const heights = await bars.evaluateAll(nodes => nodes.map(el => (el.firstElementChild as HTMLElement).style.height))
      expect(heights.slice(-2)).toEqual(['0%', '100%'])
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      await page.screenshot({ path: info.outputPath(range+'.png'), fullPage:true })
    }
    await page.getByRole('button',{name:'Visualização em tabela'}).click()
    await expect(page.getByRole('table')).toContainText('25/10/2026')
    await expect(page.getByRole('table')).toContainText('50.000')
  })
}
