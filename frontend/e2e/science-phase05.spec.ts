import { test, expect } from '@playwright/test'

test('sessões preservam período e pesquisa e só comparam séries compatíveis', async ({ page }) => {
  const sessions = ['A', 'B', 'C'].map((id, i) => ({
    id, title: 'Força ' + id, workout_date: '2026-10-0' + (i + 1), workout_time: '08:00',
    category: 'Força', source: 'Hevy', duration_min: 30, calories: 100,
    exercises: [{ title: 'Remada', exercise_template_id: i === 2 ? 'outro' : 'igual', sets: [
      { set_index: 1, set_type: 'normal', weight_kg: 20 + i, reps: 8 },
      { set_index: 2, set_type: 'warmup', weight_kg: 10, reps: 5 },
    ] }],
  }))
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    const json = path === '/api/owner/session' ? { authenticated: true }
      : path === '/api/profile' ? { onboarding_completed: true }
      : path === '/api/workouts' ? sessions
      : path === '/api/workouts/summary' ? { total_workouts: 3 }
      : path === '/api/workouts/catalog' ? { total: 1, items: [{ name: 'Remada', catalog_id: 'R12', equipment: 'cabo' }] }
      : sessions.find(s => path === '/api/workouts/' + s.id) ?? []
    return route.fulfill({ json })
  })
  await page.goto('/#workouts')
  await page.getByRole('button', { name: '30 dias', exact: true }).first().click()
  const search = page.getByPlaceholder(/Buscar exercício ou treino/)
  const filtered = page.waitForResponse(r => r.url().includes('/api/workouts?days=30&search=Remada'))
  await search.fill('Remada')
  await filtered
  for (const id of ['A', 'C']) await page.getByRole('button', { name: 'Expandir detalhes do treino Força ' + id }).click()
  const comparison = page.getByRole('region', { name: 'Comparação das sessões abertas' })
  await expect(comparison).toContainText('Sem séries compatíveis')
  await page.getByRole('button', { name: 'Expandir detalhes do treino Força B' }).click()
  await expect(comparison).toContainText('20 kg × 8')
  await expect(comparison).toContainText('21 kg × 8')
  await expect(comparison).not.toContainText('22 kg')
  await expect(comparison).not.toContainText('10 kg')
  await page.getByRole('button', { name: /Biblioteca de Exercícios/ }).click()
  await expect(page.getByText('Catálogo · #R12')).toBeVisible()
  await page.getByRole('button', { name: 'Histórico de Treinos' }).click()
  await expect(search).toHaveValue('Remada')
  await expect(page.getByText(/nos últimos 30 dias/).first()).toBeVisible()
  await page.getByRole('button', { name: 'Recolher detalhes do treino Força A' }).click()
  await expect(comparison).toContainText('Sem séries compatíveis')
})

test('prévia do chat em 375 px preserva conversa e rascunho ao cancelar', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 })
  let sends = 0
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/ai/chat') sends++
    const json = path === '/api/owner/session' ? { authenticated: true }
      : path === '/api/profile' ? { onboarding_completed: true }
      : path === '/api/ai/settings' ? { active_provider: 'openai', selected_model: 'modelo-teste', has_openai_key: true, privacy_mode: 'minimal' }
      : path === '/api/ai/context-preview' ? { provider: 'openai', model: 'modelo-teste', privacy_mode: 'minimal', time_window: '30d', user_prompt: 'Contexto sintético', system_prompt: 'Teste', review_hash: 'a'.repeat(64) }
      : path === '/api/ai/chat' ? { reply: 'Observação de teste. '.repeat(100) }
      : []
    return route.fulfill({ json })
  })
  await page.goto('/#ai')
  await page.getByRole('button', { name: /conversar com copiloto/i }).click()
  const question = page.getByPlaceholder(/faça uma pergunta/i)
  const send = page.getByRole('button', { name: /enviar mensagem ao copiloto/i })
  await question.fill('Exemplo')
  await send.click()
  await page.getByRole('button', { name: /enviar e continuar/i }).click()
  const log = page.getByRole('log', { name: 'Mensagens da conversa' })
  await expect(log).toContainText('openai · modelo-teste')
  await expect(log).toContainText('Mês (30d)')
  await question.fill('Rascunho')
  await log.evaluate(el => { el.scrollTop = 25 })
  await send.click()
  const dialog = page.getByRole('alertdialog')
  await expect(dialog).toContainText('Mês (30d)')
  await expect(dialog).toContainText('OPENAI')
  await expect(dialog).toContainText('omite nome e data de nascimento')
  await dialog.getByRole('button', { name: 'Cancelar' }).click()
  await expect(dialog).toBeHidden()
  await expect(question).toHaveValue('Rascunho')
  expect(await log.evaluate(el => el.scrollTop)).toBe(25)
  expect(sends).toBe(1)
})
