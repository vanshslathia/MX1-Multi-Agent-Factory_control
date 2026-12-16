import { mkdirSync } from 'node:fs';
import { defineConfig } from '@playwright/test';

mkdirSync('../.pytest_cache', { recursive: true });
const baseURL = 'http://127.0.0.1:18761';
export default defineConfig({
  testDir: './e2e', workers: 1, timeout: 60000,
  use: { baseURL, channel: 'chrome', viewport: {width: 1440, height: 960}, screenshot: 'only-on-failure' },
  webServer: {
    command: (process.platform === 'win32' ? '.venv\\Scripts\\python.exe' : '.venv/bin/python') +
      ' -m uvicorn app.main:app --host 127.0.0.1 --port 18761 --log-level warning',
    cwd: '../backend', url: baseURL + '/api/health',
    env: { DATABASE_URL: 'sqlite:///../.pytest_cache/browser-' + process.pid + '.db', ANTHROPIC_API_KEY: '' },
  },
});
