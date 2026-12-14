import { defineConfig } from '@playwright/test';

const port = Number(process.env.LONGEVIDADE_E2E_PORT ?? 3046);
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error('LONGEVIDADE_E2E_PORT deve ser uma porta entre 1 e 65535.');
}
const baseURL = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: '.',
  testMatch: 'integrated.journey.ts',
  workers: 1,
  use: { baseURL, trace: 'retain-on-failure' },
  webServer: process.env.LONGEVIDADE_E2E_EXTERNAL_SERVER ? undefined : {
    command: `python -m scripts.serve_synthetic_e2e --port ${port}`,
    env: { PYTHONPATH: process.platform === 'win32' ? '.;src' : '.:src' },
    cwd: '../../',
    url: baseURL,
    reuseExistingServer: false,
  },
});
