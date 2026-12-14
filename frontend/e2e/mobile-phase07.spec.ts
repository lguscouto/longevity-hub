import { expect, test } from '@playwright/test'

test.use({ viewport: { width: 320, height: 568 }, reducedMotion: 'reduce' })

test.beforeEach(async ({ page }) => {
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    const json = path === '/api/owner/session' ? { authenticated: true }
      : path === '/api/profile' ? { name: 'Perfil sintético', onboarding_completed: true }
      : path === '/api/supplements' ? [{ id: 1, name: 'Item de teste', frequency: 'Diária', timing: 'Noite', dosage: '1 unidade' }]
      : []
    return route.fulfill({ json })
  })
})

test('sistema, portal e rotina têm controles acessíveis em 320 px', async ({ page }) => {
  for (const [view, label] of [['system', 'Data da qualidade dos dados'], ['personal', 'Alternar para tema'], ['supplements', 'Marcar dose de Item de teste']]) {
    await page.goto('/#' + view)
    const target = page.getByLabel(new RegExp(label)).first()
    await expect(target).toBeVisible()
    await target.focus()
    await expect(target).toBeFocused()
    const box = await target.boundingBox()
    expect(box!.height).toBeGreaterThanOrEqual(44)
    expect(box!.width).toBeGreaterThanOrEqual(44)
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  }
})

test('ajuda de biomarcadores cabe no visor e Escape retorna ao acionador', async ({ page }, info) => {
  await page.goto('/#profile')
  const help = page.getByRole('button', { name: /Entender VO2 Max/ })
  await help.scrollIntoViewIfNeeded()
  if (info.project.name === 'mobile') await help.tap()
  else await help.focus()
  const tip = page.getByRole('tooltip')
  await expect(tip).toBeVisible()
  const box = await tip.boundingBox()
  expect(box!.x).toBeGreaterThanOrEqual(0)
  expect(box!.x + box!.width).toBeLessThanOrEqual(320)
  await page.keyboard.press('Escape')
  await expect(tip).toBeHidden()
  await expect(help).toBeFocused()
})

test('medição mantém foco e refluxo ao reduzir altura e girar', async ({ page }) => {
  await page.goto('/#overview')
  const open = page.getByRole('button', { name: 'Registrar medição manual', exact: true })
  await open.focus()
  await open.press('Enter')
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  await expect.poll(() => dialog.evaluate(el => el.contains(document.activeElement))).toBeTruthy()
  for (const [width, height] of [[375,667],[375,355],[568,320],[320,568]]) {
    await page.setViewportSize({ width, height })
    await page.keyboard.press('Tab')
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    expect(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth)).toBeTruthy()
  }
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(open).toBeFocused()
})
