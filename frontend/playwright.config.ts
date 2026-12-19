import { defineConfig } from '@playwright/test';

/**
 * Browser tests against the real stack: MySQL, Redis, Neo4j, API, outbox worker and the
 * production frontend build. Run `npm run build` first, and set DATABASE_URL to a database
 * whose name ends in _e2e, plus the REDIS_* and NEO4J_* settings, as CI does.
 */
const databaseUrl = process.env.DATABASE_URL ?? '';
if (!/_e2e(\?|$)/.test(databaseUrl)) {
  throw new Error('DATABASE_URL must name a database ending in _e2e, so no other data is touched');
}

const apiPort = process.env.E2E_API_PORT ?? '8100';
const webPort = process.env.E2E_WEB_PORT ?? '3100';
const backend = { cwd: '../backend', stdout: 'pipe' as const, gracefulShutdown: { signal: 'SIGTERM' as const, timeout: 5_000 } };

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  workers: 3,
  forbidOnly: !!process.env.CI,
  retries: 0, // a test that passes only on retry is a defect to look at
  timeout: 45_000,
  expect: { timeout: 10_000 },
  outputDir: 'reports/e2e-artifacts',
  reporter: [
    ['list'],
    ['junit', { outputFile: 'reports/e2e-junit.xml' }],
    ['json', { outputFile: 'reports/e2e-results.json' }],
    ['html', { outputFolder: 'reports/e2e-html', open: 'never' }],
  ],
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    locale: 'en-GB',
    timezoneId: 'Asia/Kolkata', // not UTC, so time zone mistakes are visible
  },
  projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
  webServer: [
    {
      ...backend,
      command: `python -m app.db.migrate --seed-demo && exec uvicorn app.main:app --port ${apiPort}`,
      url: `http://127.0.0.1:${apiPort}/health/ready`,
      timeout: 60_000,
    },
    {
      ...backend,
      command: 'python -m app.workers.outbox_worker',
      wait: { stderr: /worker started/i },
    },
    {
      command: `rm -rf .next/standalone/.next/static && cp -R .next/static .next/standalone/.next/ && cp -R public .next/standalone/ && exec node .next/standalone/server.js`,
      env: { PORT: webPort, HOSTNAME: '127.0.0.1' },
      url: `http://127.0.0.1:${webPort}/login`,
      gracefulShutdown: { signal: 'SIGTERM', timeout: 5_000 },
    },
  ],
});
