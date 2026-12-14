import { test, expect, type Page } from '@playwright/test';

const mockApi = async (page: Page) => {
  await page.route('**/api/**', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({}),
    });
  });

  await page.route('**/api/reports/doctor-briefing', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        markdown: '# Relatório Clínico (Doctor Briefing)\n\nPaciente em acompanhamento de biomarcadores e longevidade.',
      }),
    });
  });

  await page.route('**/api/metrics**', async (route) => {
    if (route.request().method() === 'POST') {
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', id: 999 }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          date_ref: new Date().toISOString().slice(0, 10),
          steps: 8423,
          rhr_bpm: 48,
          hrv_ms: 62.5,
          sleep_minutes: 445,
          vo2_max: 44.2,
          calories: 2150,
          respiratory_rate_rpm: 14.5,
          spo2_avg_pct: 98,
          training_load_daily: 120,
          training_load_rolling: 480,
          training_load_optimal_min: 400,
          training_load_optimal_max: 700,
          workout_count: 2,
          workout_duration_min: 77,
        },
      ]),
    });
  });

  await page.route('**/api/labs', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 1,
          collected_at: '2025-02-15',
          metric_key: 'fasting_glucose',
          metric_name: 'Glicemia de Jejum',
          value: 89,
          unit: 'mg/dL',
          ref_min: 70,
          ref_max: 99,
          optimal_target: 85,
          category: 'Metabolismo',
        },
        {
          id: 2,
          collected_at: '2025-02-15',
          metric_key: 'apob',
          metric_name: 'Apolipoproteína B',
          value: 72,
          unit: 'mg/dL',
          ref_min: 40,
          ref_max: 90,
          optimal_target: 65,
          category: 'Cardiovascular',
        },
      ]),
    });
  });

  await page.route('**/api/phenoage/history', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          calculated_at: '2025-03-01',
          pheno_age: 35.2,
          kdm: { kdm_score: 0.82, biological_age: 36.1 },
        },
      ]),
    });
  });

  await page.route('**/api/n-of-1', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 1,
          name: 'Niacina 500mg',
          started_at: '2025-02-01',
          status: 'active',
        },
      ]),
    });
  });

  await page.route('**/api/cgm/summary', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([]),
    });
  });

  await page.route('**/api/profile', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        name: 'Paciente Longevidade',
        email: 'synthetic@example.test',
        birthdate: '1986-07-28',
        chronological_age: 40,
        height_cm: 170,
        current_weight_kg: 72.5,
        target_weight_kg: 75,
        gender: 'Masculino',
        google_connected: false,
        source: 'synthetic-e2e',
      }),
    });
  });

  await page.route(/\/api\/supplements(?:\?.*)?$/, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 1,
          name: 'Creatina Monohidratada',
          dosage: '5g',
          routine_time: 'Manhã',
          category: 'Performance',
          active: true,
        },
        {
          id: 2,
          name: 'Magnésio Treonato',
          dosage: '400mg',
          routine_time: 'Noite',
          category: 'Sono',
          active: true,
        },
      ]),
    });
  });

  await page.route('**/api/supplements/logs/**', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([]),
    });
  });

  await page.route('**/api/supplements/audit-logs', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([]),
    });
  });

  await page.route('**/api/ai/settings', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        active_provider: 'openrouter',
        selected_model: 'deepseek/deepseek-v4-flash-0731',
        privacy_mode: 'minimal',
        has_openai_key: false,
        has_anthropic_key: false,
        has_openrouter_key: true,
      }),
    });
  });

  await page.route('**/api/physical-assessments', async (route) => {
    if (route.request().method() === 'POST') {
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'ass-new',
          assessment_date: '2026-10-02',
          title: 'Teste Mobile E2E',
          weight_kg: 75.0,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          photos: [],
        }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 'ass-1',
          assessment_date: '2026-07-28',
          title: 'Avaliação Inicial',
          weight_kg: 78.5,
          body_fat_percentage: 16.5,
          waist_cm: 82.0,
          created_at: '2026-07-28T10:00:00Z',
          updated_at: '2026-07-28T10:00:00Z',
          photos: [],
        },
      ]),
    });
  });

  await page.route('**/api/physical-assessments/timeline', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        target_weight_kg: null,
        points: [],
        summary: {},
      }),
    });
  });
};

for (const width of [375, 1280]) {
  for (const theme of ['light', 'dark']) {
    test(`Experimento com lacuna e série constante — ${width}px, ${theme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.addInitScript(value => localStorage.setItem('longevity-hub-theme', value), theme);
      await mockApi(page);
      await page.route('**/api/n-of-1', route => route.fulfill({ json: [{
        id: 5, title: 'Experimento sintético', metric_key: 'steps',
        control_start: '2025-01-01', control_end: '2025-01-04',
        treatment_start: '2025-01-05', treatment_end: '2025-01-07',
        control_mean: 0, treatment_mean: 4, diff_mean: 4,
        control_observations: 3, control_elapsed_days: 4, control_missing: 1, control_coverage_pct: 75,
        treatment_observations: 3, treatment_elapsed_days: 3, treatment_missing: 0, treatment_coverage_pct: 100,
        control_series: ['01', '03', '04'].map(day => ({ date_ref: `2025-01-${day}`, value: 0, source: 'Zepp' })),
        treatment_series: ['05', '06', '07'].map(day => ({ date_ref: `2025-01-${day}`, value: 4, source: 'Zepp' })),
        inference: {
          status: 'unavailable', message: 'Pelo menos um período tem valores constantes.',
          limitation: 'A comparação entre períodos não ajusta a dependência entre dias.',
        },
      }] }));
      await page.route('**/api/context/n-of-1/5/confounders', route => route.fulfill({ json: {
        experiment_id: 5,
        control_period: { start: '2025-01-01', end: '2025-01-04', days: 4 },
        treatment_period: { start: '2025-01-05', end: '2025-01-07', days: 3 },
        covariates: [], has_severe_confounding: false, imbalanced_factors_count: 0,
        warning_summary: 'A cobertura dos fatores registrados pode estar incompleta.',
        disclaimer: 'A comparação é observacional.',
      } }));
      await page.goto('/#n-of-1');
      await expect(page.getByRole('heading', { name: 'Experimento sintético' })).toBeVisible();
      await expect(page.getByText('+4 passos', { exact: true })).toBeVisible();
      await expect(page.getByText('Média 0 passos', { exact: true })).toBeVisible();
      await expect(page.getByText('3/4 dias com observação (75%) · 1 sem dados')).toBeVisible();
      await expect(page.getByText('Pelo menos um período tem valores constantes.')).toBeVisible();
      await expect(page.getByText(/d de Cohen/)).toHaveCount(0);
      const series = page.getByText('Séries por dia', { exact: true });
      await series.focus();
      await series.press('Enter');
      const controlTable = page.getByRole('table', { name: 'Medições diárias de controle' });
      await expect(controlTable.getByText('03/01/2025')).toBeVisible();
      await expect(controlTable.getByText('02/01/2025')).toHaveCount(0);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      await page.getByRole('button', { name: 'Fatores de influência registrados' }).click();
      await expect(page.getByText('A cobertura dos fatores registrados pode estar incompleta.')).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(page.getByRole('button', { name: 'Fatores de influência registrados' })).toBeFocused();
    });
  }
}

for (const width of [375, 1280]) {
  for (const theme of ['light', 'dark']) {
    test(`Salvar somente a pressão — ${width}px, ${theme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.addInitScript(value => localStorage.setItem('longevity-hub-theme', value), theme);
      await mockApi(page);
      const day = '2026-10-02';
      let saved = false;
      await page.route('**/api/metrics?*', async route => {
        if (new URL(route.request().url()).searchParams.get('end_date') !== day) {
          await route.fallback();
          return;
        }
        await route.fulfill({ json: [{
          date_ref: day,
          weight_kg: 81.3,
          ...(saved && { systolic_bp: 118, diastolic_bp: 76, blood_pressure_paired: true }),
          metric_provenance: {
            weight_kg: { source: 'Zepp' },
            ...(saved && { systolic_bp: { source: 'Manual' }, diastolic_bp: { source: 'Manual' } }),
          },
        }] });
      });
      await page.route('**/api/metrics', async route => {
        if (route.request().method() !== 'POST') {
          await route.fallback();
          return;
        }
        saved = true;
        await route.fulfill({ json: { status: 'ok' } });
      });
      await page.goto('/');
      await page.getByLabel('Data do painel').fill(day);
      const measurements = page.getByRole('region', { name: 'Medições do dia' });
      await expect(measurements.getByText('81,3 kg')).toBeVisible();
      await expect(measurements.getByText(/Zepp/)).toBeVisible();
      await expect(page.getByText('Ainda não há dados para este dia')).toHaveCount(0);
      await page.getByRole('button', { name: 'Registrar medição manual' }).click();
      const modal = page.getByRole('dialog', { name: 'Registrar medição' });
      await expect(modal.getByLabel('Data da medição')).toHaveValue(day);
      await expect(modal.getByText(/02\/10\/2026, no fuso do perfil/)).toBeVisible();
      await modal.getByLabel('Pressão Sistólica (mmHg)').fill('118');
      await modal.getByLabel('Pressão Diastólica (mmHg)').fill('76');
      const post = page.waitForRequest(request =>
        request.method() === 'POST' && new URL(request.url()).pathname === '/api/metrics');
      await modal.getByRole('button', { name: 'Salvar Registro' }).click();
      expect((await post).postDataJSON()).toEqual({ date_ref: day, systolic_bp: 118, diastolic_bp: 76 });
      await expect(modal).toBeHidden();
      await expect(measurements.getByText('118/76 mmHg')).toBeVisible();
      await expect(measurements.getByText(/Manual/)).toBeVisible();
      await expect(measurements.getByText('81,3 kg')).toBeVisible();
      await expect(measurements.getByText(/Zepp/)).toBeVisible();
    });
  }
}

test.describe('Data civil do registro', () => {
  test.use({ timezoneId: 'Asia/Tokyo' });

  test('usa o fuso do perfil no calendário, no formulário e na virada do dia', async ({ page }) => {
    await page.clock.setFixedTime(new Date('2026-12-11T09:55:00Z'));
    await mockApi(page);
    await page.route('**/api/profile', route => route.fulfill({
      json: { timezone: 'Pacific/Honolulu', onboarding_completed: true },
    }));
    await page.route('**/api/metrics?*', route => route.fulfill({ json: [] }));
    await page.route('**/api/metrics/sync/status', route => route.fulfill({
      json: { last_sync: '2026-12-09T19:25:00Z', last_status: 'success' },
    }));
    await page.goto('/');
    const dashboardDate = page.getByLabel('Data do painel');
    await expect(dashboardDate).toHaveValue('2026-12-10');
    await expect(page.getByRole('button', { name: 'Dia Seguinte' })).toBeDisabled();
    const empty = page.getByRole('status').filter({
      has: page.getByRole('heading', { name: 'Ainda não há dados para este dia' }),
    });
    await expect(empty).toBeVisible();
    await expect(empty.getByText(/09\/12\/2026.*09:25/)).toBeVisible();
    await page.getByRole('button', { name: 'Dia Anterior' }).click();
    await page.getByRole('button', { name: 'Registrar medição manual' }).click();
    await expect(page.getByLabel('Data da medição')).toHaveValue('2026-12-09');
    await expect(page.getByLabel('Data da medição')).toHaveAttribute('max', '2026-12-10');
    await page.getByRole('button', { name: 'Cancelar', exact: true }).click();
    await page.getByTitle('Ir para o Dia de Hoje').click();
    await expect(dashboardDate).toHaveValue('2026-12-10');
    await page.clock.setFixedTime(new Date('2026-12-11T10:05:00Z'));
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    await expect(dashboardDate).toHaveValue('2026-12-11');
  });
});

for (const width of [375, 1280]) {
  for (const theme of ['light', 'dark']) {
    test(`Status persistido por fonte — ${width}px, ${theme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.addInitScript(value => localStorage.setItem('longevity-hub-theme', value), theme);
      await mockApi(page);
      await page.route('**/api/sync/status?details=true', route => route.fulfill({
        json: {
          last_attempt_status: 'lock_busy',
          sources: {
            zepp: { status: 'no_new_data', last_attempt: '2026-12-11 20:00:00', last_success: '2026-12-11 20:00:01', latest_data: '2026-12-10' },
            google_health: { status: 'not_configured', recovery: 'configure' },
            hevy: { status: 'error', last_attempt: '2026-12-11 20:00:10', last_success: '2026-12-10 16:00:00', latest_data: '2026-12-09', recovery: 'retry' },
          },
        },
      }));
      await page.goto('/');
      await page.getByRole('button', { name: 'Perfil' }).click();
      await page.getByRole('navigation', { name: 'Sub-navegação de Perfil' }).getByRole('button', { name: 'Integrações' }).click();
      const panel = page.getByRole('region', { name: 'Integrações e dispositivos' });
      await expect(panel.getByText('Sem dados novos', { exact: true })).toBeVisible();
      await expect(panel.getByText('Configuração ausente')).toBeVisible();
      await expect(panel.getByText('Falhou', { exact: true })).toBeVisible();
      await expect(panel.getByText('Confira a conexão e tente sincronizar novamente.')).toBeVisible();
      await expect(panel.getByText('09/12/2026', { exact: true })).toBeVisible();
      await expect(panel.getByRole('status')).toContainText('Outra sincronização ocupava o sistema');
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    });
  }
}

const VIEWPORTS = [
  { name: 'iPhone SE', width: 375, height: 667 },
  { name: 'iPhone 14', width: 390, height: 844 },
];

for (const vp of VIEWPORTS) {
  test.describe(`UX_UI_23: Mobile Task Flows Hardening — ${vp.name} (${vp.width}x${vp.height})`, () => {
    test.beforeEach(async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await mockApi(page);
    });

    test('1. Registrar Métrica Manual via Modal', async ({ page }) => {
      await page.goto('/');
      await page.waitForLoadState('domcontentloaded');

      // Click metric registration button in header
      const openModalBtn = page.getByRole('button', { name: 'Registrar medição manual' });
      await expect(openModalBtn).toBeVisible();
      await openModalBtn.click();

      // Modal should be visible
      const modal = page.getByRole('dialog');
      await expect(modal).toBeVisible();
      await expect(modal.getByRole('heading', { name: 'Registrar medição' })).toBeVisible();
      const rhr = modal.getByLabel('Frequência cardíaca em repouso (bpm)');
      const awakeProtocol = modal.getByLabel('Medição acordado, em repouso');
      await expect(awakeProtocol).toBeDisabled();
      await rhr.fill('72');
      await expect(awakeProtocol).toBeEnabled();
      await awakeProtocol.check();
      await expect(awakeProtocol).toBeChecked();

      // Close modal
      const closeBtn = page.getByLabel('Fechar modal');
      await closeBtn.click();
      await expect(modal).not.toBeVisible();
    });

    test('2. Abrir Briefing Médico via Modal', async ({ page }) => {
      await page.addInitScript(() => {
        let copiedText = '';
        Object.defineProperty(navigator, 'clipboard', {
          value: {
            writeText: async (value: string) => { copiedText = value; },
            readText: async () => copiedText,
          },
        });
      });
      await page.route('**/api/reports/doctor-briefing/pdf', route =>
        route.fulfill({ contentType: 'application/pdf', body: '%PDF-1.4' }));
      await page.goto('/');
      await page.waitForLoadState('domcontentloaded');

      const briefingBtn = page.getByRole('button', { name: 'Resumo para consulta' });
      await expect(briefingBtn).toBeVisible();
      await briefingBtn.click();

      const modal = page.getByRole('dialog');
      await expect(modal).toBeVisible();
      await expect(modal.getByRole('heading', { name: 'Resumo para consulta médica' })).toBeVisible();
      await modal.getByLabel('Perguntas para a consulta').fill('Como revisar meu sono?\n\nQue dados devo levar?');
      await modal.getByRole('button', { name: 'Copiar texto' }).click();
      await expect(modal.getByRole('button', { name: 'Copiado!' })).toBeVisible();
      const copied = await page.evaluate(() => navigator.clipboard.readText());
      expect(copied).toContain('# Relatório Clínico');
      expect(copied).toContain('## Perguntas para a consulta\n\n- Como revisar meu sono?\n- Que dados devo levar?');
      const request = page.waitForRequest(req => req.method() === 'POST' && req.url().endsWith('/doctor-briefing/pdf'));
      const download = page.waitForEvent('download');
      await modal.getByRole('button', { name: 'Baixar PDF' }).click();
      expect((await request).postDataJSON()).toEqual({ questions: ['Como revisar meu sono?', 'Que dados devo levar?'] });
      expect((await download).suggestedFilename()).toBe('doctor_briefing_longevidade.pdf');

      // Close briefing
      const closeBtn = page.getByRole('button', { name: 'Fechar', exact: true }).first();
      await closeBtn.click();
      await expect(modal).not.toBeVisible();
    });

    test('3. Marcar Dose / Suplementos View', async ({ page }) => {
      await page.goto('/');
      await page.waitForLoadState('domcontentloaded');

      // Navigate to Intervenções tab (opens Suplementos by default)
      const interventionsTab = page.getByRole('button', { name: 'Rotina' });
      await interventionsTab.click();

      await expect(page.getByText('Creatina Monohidratada')).toBeVisible();
      await expect(page.getByText('Magnésio Treonato')).toBeVisible();
    });

    test('4. Navegar Subabas de Perfil', async ({ page }) => {
      await page.goto('/');
      await page.waitForLoadState('domcontentloaded');

      // Navigate to Perfil
      const perfilTab = page.getByRole('button', { name: 'Perfil' });
      await perfilTab.click();

      await expect(page.getByText('Paciente Longevidade')).toBeVisible();

      // Click Integrações sub-tab in Header contextual sub-navigation
      const profileSubNav = page.getByRole('navigation', { name: 'Sub-navegação de Perfil' });
      const integracoesBtn = profileSubNav.getByRole('button', { name: 'Integrações' });
      await integracoesBtn.click();
      await expect(page.getByText(/Google Health/i).first()).toBeVisible();

      // Click Diagnóstico & Sistema sub-tab in Header contextual sub-navigation
      const diagBtn = profileSubNav.getByRole('button', { name: 'Diagnóstico e Sistema' });
      await diagBtn.click();
      await expect(page.getByText('Armazenamento local', { exact: true })).toBeVisible();
    });

    test('5. Copiloto de IA: Navegar Modos e Interagir', async ({ page }) => {
      await page.goto('/');
      await page.waitForLoadState('domcontentloaded');

      // Navigate to IA & Copiloto tab
      const copilotTab = page.getByRole('button', { name: 'IA e Copiloto' });
      await copilotTab.click();

      // Verify task buttons: Analisar, Conversar, Histórico
      await expect(page.getByRole('button', { name: /Analisar/i })).toBeVisible();
      await expect(page.getByRole('button', { name: /Conversar/i })).toBeVisible();
      await expect(page.getByRole('button', { name: /Histórico de análises/i })).toBeVisible();

      // Click Conversar mode
      await page.getByRole('button', { name: /Conversar/i }).click();
      await expect(page.getByPlaceholder(/Faça uma pergunta/i)).toBeVisible();

      // Click Histórico mode
      await page.getByRole('button', { name: /Histórico de análises/i }).click();
      await expect(page.getByRole('heading', { name: /Histórico de análises/i })).toBeVisible();
    });

    test('6. Avaliação Física: Stepper Wizard e Navegação', async ({ page }) => {
      await page.goto('/');
      await page.waitForLoadState('domcontentloaded');

      // Navigate to Saúde tab
      const healthTab = page.getByRole('button', { name: 'Saúde' });
      await healthTab.click();

      // Click Avaliações Físicas sub-tab
      const physicalTab = page.getByRole('button', { name: 'Avaliações Físicas' });
      await physicalTab.click();

      await expect(page.getByRole('heading', { name: /Avaliações físicas e fotos corporais/i })).toBeVisible();

      // Click Nova Avaliação
      const createBtn = page.getByRole('button', { name: /Nova Avaliação/i });
      await createBtn.click();

      // Step 1: Dados Principais
      await expect(page.getByText('Dados Principais da Avaliação')).toBeVisible();
      const nextStep = page.getByRole('button', { name: /Próxima Etapa/i });
      const nextBounds = await nextStep.boundingBox();
      expect(nextBounds!.x).toBeGreaterThanOrEqual(0);
      expect(nextBounds!.x + nextBounds!.width).toBeLessThanOrEqual(vp.width);

      // Advance to Step 2
      await nextStep.click();
      await expect(page.getByText('Medidas corporais e circunferências')).toBeVisible();

      // Advance to Step 3
      await page.getByRole('button', { name: /Próxima Etapa/i }).click();
      await expect(page.getByText('Composição corporal e percentual de gordura')).toBeVisible();

      // Step back to Step 2
      await page.getByRole('button', { name: /Etapa Anterior/i }).click();
      await expect(page.getByText('Medidas corporais e circunferências')).toBeVisible();

      // Cancel back to history
      await page.getByRole('button', { name: 'Cancelar' }).click();
      await expect(page.getByText('Avaliação Inicial')).toBeVisible();
    });

    test('7. Filtrar Tabela de Exames Clínicos', async ({ page }) => {
      await page.goto('/');
      await page.waitForLoadState('domcontentloaded');

      // Navigate to Saúde (opens labs by default)
      const healthTab = page.getByRole('button', { name: 'Saúde' });
      await healthTab.click();

      await expect(page.getByText('Glicose de Jejum: 89 mg/dL')).toBeVisible();

      // Search filter in lab results
      const searchInput = page.getByPlaceholder(/Buscar laudo/i);
      if (await searchInput.isVisible()) {
        await searchInput.fill('Apolipoproteína');
        await expect(page.getByText('Apolipoproteína B (ApoB): 72 mg/dL')).toBeVisible();

        // Clear filter
        await searchInput.fill('');
        await expect(page.getByText('Glicose de Jejum: 89 mg/dL')).toBeVisible();
      }
    });

    test('8. Alternar Tema Dark/Light no Header', async ({ page }) => {
      await page.goto('/');
      await page.waitForLoadState('domcontentloaded');

      const themeToggle = page.getByLabel(/Alternar para tema/i).first();
      await expect(themeToggle).toBeVisible();

      const html = page.locator('html');
      const isInitiallyDark = await html.evaluate(el => el.classList.contains('dark'));

      // Click to toggle
      await themeToggle.click();

      // Verify theme toggled
      const isNowDark = await html.evaluate(el => el.classList.contains('dark'));
      expect(isNowDark).toBe(!isInitiallyDark);
    });
  });
}
