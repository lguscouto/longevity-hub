import { test, expect } from '@playwright/test'

const views = [
  'Visão geral',
  'Estatísticas de treino',
  'Conexões de treino',
  'Evolução esportiva',
  'Calendário de treinos',
  'Integrações',
]
test('Sem dados e sem WebGL', async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = function (
      type: string,
      ...args: unknown[]
    ) {
      return type === 'webgl2'
        ? null
        : Reflect.apply(original, this, [type, ...args])
    } as typeof original
  })
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/owner/session')
      return route.fulfill({ json: { authenticated: true } })
    if (path === '/api/profile')
      return route.fulfill({ json: { onboarding_completed: true } })
    if (path === '/api/dashboard/day')
      return route.fulfill({ json: { indicators: {}, score: null } })
    if (path === '/api/dashboard/series')
      return route.fulfill({ json: { points: [] } })
    return route.fulfill({ json: [] })
  })
  await page.goto('/#neofuturista')
  await expect(page.getByText('Sem dados', { exact: true })).toHaveCount(3)
  await expect(page.getByText(/Visualização 3D indisponível/)).toBeVisible()
  await page.getByRole('button', { name: 'Conexões de treino' }).click()
  await expect(page.getByText('Sem atividades neste período.')).toBeVisible()
  const today = new Date().toLocaleDateString('sv-SE', {
    timeZone: 'America/Sao_Paulo',
  })
  await page.route('**/api/workouts/athlete?**', (route) =>
    route.fulfill({
      json: [
        {
          id: 'one',
          workout_date: today,
          category: 'Corrida',
          duration_min: 30,
          exercises: [],
        },
      ],
    }),
  )
  await page.reload()
  await page.getByRole('button', { name: 'Conexões de treino' }).click()
  const canvas = page.getByLabel('Esfera de treinos')
  await expect(canvas).toBeVisible()
  expect(
    await canvas.evaluate(
      (element) => !!(element as HTMLCanvasElement).getContext('2d'),
    ),
  ).toBe(true)
  const box = await canvas.boundingBox()
  if (!box) throw new Error('Esfera indisponível')
  const x =
    box.width / 2 +
    Math.min(box.width, box.height) /
      (2 * 3.12 * Math.tan((21 * Math.PI) / 180))
  await canvas.hover({ position: { x, y: box.height / 2 } })
  await expect(page.locator('.nf-tooltip')).toContainText('Corrida')
  await canvas.click({ position: { x, y: box.height / 2 } })
  await expect(page.getByRole('dialog')).toBeVisible()
})
test('Comparação com histórico de múltiplas modalidades', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.addInitScript(() =>
    localStorage.setItem('longevity-hub-theme', 'dark'),
  )
  const today = new Date().toLocaleDateString('sv-SE', {
    timeZone: 'America/Sao_Paulo',
  })
  const days = Array.from({ length: 14 }, (_, i) =>
    new Date(Date.parse(today) - 86400000 * i).toISOString().slice(0, 10),
  )
  const groups = [
    ['pectorals', 'Peitoral'],
    ['lats', 'Dorsais'],
    ['quads', 'Quadríceps'],
    ['delts', 'Deltoides'],
    ['biceps', 'Bíceps'],
    ['triceps', 'Tríceps'],
    ['glutes', 'Glúteos'],
    ['abs', 'Abdômen'],
    ['hamstrings', 'Posteriores de coxa'],
  ]
  const rows = Array.from({ length: 48 }, (_, i) => {
    const category = [
      'Treino Força',
      'Corrida',
      'Ciclismo',
      'Corrida',
      'Treino Força',
      'Natação',
    ][i % 6]
    return {
      id: String(i),
      workout_date: new Date(
        Date.parse(today) - 86400000 * Math.floor(i * 1.65),
      )
        .toISOString()
        .slice(0, 10),
      workout_time: '08:15',
      title: category,
      category,
      distance_km: category === 'Ciclismo' ? 15 : 5,
      duration_min: 32 + Math.round(8 * Math.cos(i) + (i % 4) * 7),
      avg_hr: 125 + (i % 21),
      exercises:
        category === 'Treino Força'
          ? groups.map(([target, muscle], j) => ({
              target,
              muscle,
              title: muscle,
              sets: Array.from({ length: 1 + ((j * 3 + i) % 5) }, () => ({
                reps: 10,
                weight_kg: 20,
              })),
            }))
          : [],
      zepp_heart_zones: {
        zones: [3, 4, 7, 2, 1].map((seconds, j) => ({
          seconds,
          zone_number: j + 1,
          zone_label: 'Z' + (j + 1),
          percent: (100 * seconds) / 17,
        })),
      },
    }
  })
  await page.route('**/api/**', (route) => {
    const url = new URL(route.request().url())
    const data: Record<string, unknown> = {
      '/api/owner/session': { authenticated: true },
      '/api/profile': {
        onboarding_completed: true,
        name: 'Atleta',
        timezone: 'America/Sao_Paulo',
      },
      '/api/dashboard/day': {
        score: 72,
        indicators: {
          steps: { value: 5600, reference: { value: 8000 } },
          sleep_minutes: { value: 430, score: 85 },
        },
      },
      '/api/dashboard/series': {
        points: days
          .map((date_ref, i) => ({
            date_ref,
            value: 72 + Math.cos(i) * 15,
            observed_value: 430 + Math.sin(i) * 45,
          }))
          .reverse(),
      },
      '/api/metrics': days.map((date_ref, i) => ({
        date_ref,
        training_load_daily: 80 + Math.cos(i / 2) * 22,
        training_load_optimal_max: 120,
      })),
      '/api/workouts/athlete': rows.filter(
        (s) =>
          s.workout_date >= url.searchParams.get('start_date')! &&
          s.workout_date <= url.searchParams.get('end_date')!,
      ),
      '/api/sync/status': {
        sources: {
          zepp: { status: 'success' },
          hevy: { status: 'success' },
          google_health: { status: 'success' },
        },
      },
    }
    return route.fulfill({ json: data[url.pathname] ?? [] })
  })
  await page.goto('/#neofuturista')
  const nav = page.getByRole('navigation', { name: 'Painel do atleta' })
  for (const [i, view] of views.entries()) {
    await nav.getByRole('button', { name: view }).click()
    if (i === 0) await expect(page.getByLabel('Mapa muscular')).toBeVisible()
    if (i === 1) await expect(page.getByRole('progressbar')).toHaveCount(5)
    if (i === 2)
      await expect(page.getByLabel('Esfera de treinos')).toBeVisible()
    if (i === 3) {
      await page
        .locator('.nf-ring-rows')
        .getByRole('button', { name: /Bíceps/ })
        .click()
      await expect(page.getByText('Histórico de Bíceps')).toBeVisible()
      const wheel = page.locator('.nf-wheel')
      const bounds = await wheel.boundingBox()
      if (!bounds) throw new Error('Rosca indisponível')
      await wheel.click({
        position: { x: bounds.width * 0.59, y: bounds.height * 0.055 },
      })
      await expect(page.getByText('Histórico de Dorsais')).toBeVisible()
      await page
        .locator('.nf-ring-rows')
        .getByRole('button', { name: /Bíceps/ })
        .click()
      await expect(
        page.getByText('Tendência de velocidade · km/h'),
      ).toBeVisible()
    }
    if (i === 4) await expect(page.locator('.nf-event').first()).toBeVisible()
    if (i === 5) await expect(page.getByText('Concluída')).toHaveCount(3)
    await page.evaluate(() => document.fonts.ready)
    await page.waitForTimeout(300)
    await page.screenshot({
      path: 'test-results/neo/compare-' + i + '.png',
      fullPage: true,
    })
  }
})
for (const theme of ['dark', 'light'])
  for (const width of [375, 1280, 1440, 1920]) {
    test('Neofuturista ' + theme + ' ' + width, async ({ page }) => {
      test.setTimeout(90000)
      await page.setViewportSize({ width, height: 900 })
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await page.addInitScript(
        (value) => localStorage.setItem('longevity-hub-theme', value),
        theme,
      )
      await page.route('**/api/**', (route) => {
        const url = new URL(route.request().url())
        const today = new Date().toLocaleDateString('sv-SE', {
          timeZone: 'America/Sao_Paulo',
        })
        const days = Array.from({ length: 10 }, (_, i) =>
          new Date(Date.parse(today) - 86400000 * i).toISOString().slice(0, 10),
        )
        const rows = days.map((date, i) => ({
          id: String(i),
          workout_date: date,
          workout_time: '10:00',
          category: i % 2 ? 'Corrida' : 'Treino Força',
          title: i % 2 ? 'Corrida' : 'Força',
          duration_min: 30,
          distance_km: 5,
          avg_hr: 125 + i,
          exercises:
            i % 2
              ? []
              : [
                  {
                    title: 'Supino',
                    target: 'pectorals',
                    muscle: 'Peitoral',
                    sets: [{ reps: 8, weight_kg: 20 }],
                  },
                ],
        }))
        const responses: Record<string, unknown> = {
          '/api/owner/session': { authenticated: true },
          '/api/profile': {
            onboarding_completed: true,
            name: 'Atleta',
            timezone: 'America/Sao_Paulo',
          },
          '/api/dashboard/day': {
            score: 82,
            indicators: {
              steps: { value: 6500, reference: { value: 8000 } },
              sleep_minutes: { value: 440, score: 93 },
            },
          },
          '/api/dashboard/series': {
            points: days.map((date, i) => ({
              date_ref: date,
              value: 80 + Math.sin(i) * 10,
              observed_value: 410 + Math.cos(i) * 30,
            })),
          },
          '/api/metrics': days.map((date, i) => ({
            date_ref: date,
            training_load_daily: 78 + i * 2,
            training_load_optimal_max: 130,
          })),
          '/api/workouts/athlete': rows.filter(
            (s) =>
              s.workout_date >= url.searchParams.get('start_date')! &&
              s.workout_date <= url.searchParams.get('end_date')!,
          ),
          '/api/sync/status': { sources: { hevy: { status: 'success' } } },
        }
        return route.fulfill({ json: responses[url.pathname] ?? [] })
      })
      await page.goto('/#overview')
      const menu = page.getByRole('navigation', { name: 'Navegação Principal' })
      await expect(menu.getByRole('button')).toHaveCount(6)
      await expect(menu.getByRole('button', { name: 'Neofuturista' })).toHaveCount(0)
      const model = page.getByLabel('Modelo', { exact: true })
      await model.selectOption('hub3')
      const options = page.getByLabel('Opções do painel', { exact: true })
      if (await options.isVisible()) await options.click()
      await model.selectOption('neofuturista')
      await expect(page).toHaveURL(/#neofuturista$/)
      await page.reload()
      await expect(model).toHaveValue('neofuturista')
      const nav = page.getByRole('navigation', { name: 'Painel do atleta' })
      await expect(page.getByText('Olá, Atleta.')).toBeVisible()
      for (const [index, name] of views.entries()) {
        await nav.getByRole('button', { name }).click()
        if (index === 0)
          await expect(page.getByLabel('Rotação do corpo')).toBeVisible()
        else
          await expect(
            page.getByRole('heading', { name, exact: true }),
          ).toBeVisible()
        if (index === 2)
          await expect(page.getByLabel('Esfera de treinos')).toBeVisible()
        if (index === 4)
          await expect(page.locator('.nf-event').first()).toBeVisible()
        await page.evaluate(() => document.fonts.ready)
        await page.waitForTimeout(250)
        await page.screenshot({
          path:
            'test-results/neo/' + theme + '-' + width + '-' + index + '.png',
          fullPage: true,
        })
        expect(
          await page.evaluate(() => document.documentElement.scrollWidth),
        ).toBeLessThanOrEqual(width)
        if (index === 0) {
          const body = page.getByLabel('Mapa muscular')
          const shape = await body.boundingBox()
          if (!shape) throw new Error('Mapa indisponível')
          await body.click({
            position: { x: shape.width * 0.54, y: shape.height * 0.23 },
          })
          await expect(page.getByText('4 séries · 640 kg')).toBeVisible()
          await page
            .locator('.nf-muscle')
            .getByRole('button', { name: 'Fechar' })
            .click()
          await page.getByRole('button', { name: 'Costas' }).click()
          await page
            .getByLabel('Músculo', { exact: true })
            .selectOption('pectorals')
          await expect(page.getByText('4 séries · 640 kg')).toBeVisible()
        }
        if (index === 1) {
          await expect(page.getByText('5h 0min de treino')).toBeVisible()
          await expect(page.getByText('2h 30min · 50%')).toHaveCount(2)
          await page.getByLabel('Período', { exact: true }).selectOption('0')
          await expect(page.getByText('3h 30min de treino')).toBeVisible()
        }
        if (index === 2) {
          const box = await page.getByLabel('Esfera de treinos').boundingBox()
          if (!box) throw new Error('Esfera indisponível')
          await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
          await page.mouse.down()
          await page.mouse.move(
            box.x + box.width / 2 + 70,
            box.y + box.height / 2,
            { steps: 5 },
          )
          await page.mouse.up()
          await page.getByRole('button', { name: 'Ampliar' }).click()
          await page.getByRole('button', { name: 'Restaurar câmera' }).click()
          await page.getByLabel('Selecionar sessão').selectOption('0')
          await expect(page.getByRole('dialog')).toBeVisible()
          await page.keyboard.press('Escape')
        }
        if (index === 4) {
          await page.getByRole('button', { name: 'Semana' }).click()
          await page.getByRole('button', { name: 'Anterior' }).click()
          await page.getByRole('button', { name: 'Hoje' }).click()
          await page.locator('.nf-event').first().click()
          await expect(page.getByRole('dialog')).toBeVisible()
          await page.keyboard.press('Escape')
        }
      }
      await page.getByRole('button', { name: 'Hub', exact: true }).click()
      await expect(page).toHaveURL(/#overview/)
      await expect(model).toHaveValue('hub3')
      if (await options.isVisible()) await options.click()
      await model.selectOption('neofuturista')
      await model.selectOption('classic')
      await expect(page).toHaveURL(/#overview$/)
      await expect(model).toHaveValue('classic')
    })
  }
