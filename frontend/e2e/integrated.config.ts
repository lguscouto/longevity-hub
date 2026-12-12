import { defineConfig } from '@playwright/test';

const baseURL = 'http://127.0.0.1:3046';

export default defineConfig({
  testDir: '.',
  testMatch: 'integrated.journey.ts',
  workers: 1,
  use: { baseURL, trace: 'retain-on-failure' },
  webServer: process.env.LONGEVIDADE_E2E_EXTERNAL_SERVER ? undefined : {
    command: 'python -m scripts.serve_synthetic_e2e',
    env: { PYTHONPATH: process.platform === 'win32' ? '.;src' : '.:src' },
    cwd: '../',
    url: baseURL,
    reuseExistingServer: false,
  },
});
