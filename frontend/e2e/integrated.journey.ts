import { execFileSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { expect, test, type Page } from '@playwright/test';

async function login(page: Page) {
  await page.goto('/');
  await page.getByLabel('Usuário').fill('owner');
  await page.getByLabel('Senha', { exact: true }).fill('synthetic-browser-owner');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('navigation', { name: 'Navegação Principal' })).toBeVisible();
}

test('entrar, registrar um peso e reler Hoje', async ({ page }) => {
  await login(page);
  await page.getByRole('button', { name: 'Registrar medição manual' }).click();
  const dialog = page.getByRole('dialog', { name: 'Registrar medição' });
  await dialog.getByLabel('Peso (kg)').fill('73.2');
  await dialog.getByRole('button', { name: 'Salvar Registro' }).click();
  await expect(dialog).toBeHidden();
  await page.reload();
  await expect(page.getByText(/73[.,]2/).first()).toBeVisible();
});

test('importar PDF e conferir unidade original', async ({ page }) => {
  await login(page);
  await page.goto('/#labs');
  await page.getByRole('button', { name: 'Importar laudo' }).click();
  const dialog = page.getByRole('dialog', { name: 'Revisar exames' });
  const pdf = execFileSync(process.env.LONGEVIDADE_E2E_PYTHON ?? 'python', ['-c', [
    'import io,sys', 'from reportlab.pdfgen import canvas', 'buffer = io.BytesIO()',
    'pdf = canvas.Canvas(buffer)', 'pdf.drawString(50,750,"Glicose: 5 mmol/L")',
    'pdf.drawString(50,730,"Laudo sintetico de laboratorio para conferir os resultados.")',
    'pdf.save()', 'sys.stdout.buffer.write(buffer.getvalue())',
  ].join('; ')]);
  await dialog.getByLabel('Laudo em PDF, PNG ou JPEG').setInputFiles({
    name: 'laudo-sintetico.pdf', mimeType: 'application/pdf', buffer: pdf,
  });
  await dialog.getByRole('button', { name: 'Ler arquivo localmente' }).click();
  await dialog.getByText('Página 1: texto extraído').click();
  await expect(dialog.getByText(/Glicose: 5 mmol\/L/)).toBeVisible();
  const date = dialog.getByLabel('Data da coleta 1');
  await date.fill('2025-02-15');
  await dialog.getByLabel('Chave do marcador 1').fill('glucose_mgdl');
  await dialog.getByLabel('Nome no laudo 1').fill('Glicose');
  await dialog.getByLabel('Valor original 1').fill('5');
  await dialog.getByLabel('Unidade original 1').fill('mmol/L');
  await dialog.getByRole('button', { name: 'Validar prévia' }).click();
  await expect(dialog.getByText(/Normalizado: .*mg\/dL/)).toBeVisible();
  await dialog.getByLabel('Conferi os resultados com o laudo.').check();
  await dialog.getByRole('button', { name: 'Confirmar e salvar' }).click();
  await expect(dialog).toBeHidden();
  const results = await (await page.request.get('/api/labs')).json();
  expect(results).toEqual(expect.arrayContaining([expect.objectContaining({
    collected_at: '2025-02-15', raw_value: 5, raw_unit: 'mmol/L', unit: 'mg/dL',
  })]));
});

test('baixar PDF do resumo com seleção explícita', async ({ page }) => {
  await login(page);
  await page.getByRole('button', { name: 'Resumo para consulta' }).click();
  const dialog = page.getByRole('dialog', { name: 'Resumo para consulta médica' });
  await dialog.getByLabel('Selecionar exames e eventos para o resumo').check();
  await dialog.getByLabel('Buscar exame').fill('ApoB');
  await dialog.getByLabel('Coletas a partir de').fill('2025-01-01');
  await dialog.getByLabel('Coletas até', { exact: true }).fill('2025-01-01');
  await dialog.getByRole('button', { name: 'Filtrar exames' }).click();
  await expect(dialog.getByLabel(/2025-01-01 — ApoB/)).toBeVisible();
  await dialog.getByRole('button', { name: 'Selecionar exames exibidos' }).click();
  await dialog.getByRole('button', { name: 'Atualizar prévia selecionada' }).click();
  await expect(dialog.getByText(/doctor-briefing@2/)).toBeVisible();
  const requested = page.waitForRequest('**/api/reports/doctor-briefing/pdf');
  const download = page.waitForEvent('download');
  await dialog.getByRole('button', { name: 'Baixar PDF' }).click();
  expect((await requested).postDataJSON()).toMatchObject({ selected_lab_ids: [1], selected_event_ids: [] });
  const file = await download;
  expect((await readFile((await file.path())!)).subarray(0, 4).toString()).toBe('%PDF');
});

for (const width of [375, 1280]) {
  test(`benchmark Hoje ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await login(page);
    const requests: string[] = [];
    page.on('request', request => {
      const url = new URL(request.url());
      if (url.pathname.startsWith('/api/')) requests.push(url.pathname);
    });
    await page.route(/\/api\/(labs|phenoage|kdm\/latest|cgm\/summary|n-of-1)/, async route => {
      await new Promise(resolve => setTimeout(resolve, 150));
      await route.continue();
    });
    const start = performance.now();
    await page.reload({ waitUntil: 'commit' });
    await expect(page.getByText(/7[23][.,][24]/).first()).toBeVisible();
    const firstMetricMs = Math.round(performance.now() - start);
    await page.waitForLoadState('networkidle');
    console.log(JSON.stringify({ width, firstMetricMs, requests: requests.length, endpoints: [...new Set(requests)].sort() }));
  });
}
