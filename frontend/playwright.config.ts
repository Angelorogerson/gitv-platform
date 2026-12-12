import { defineConfig, devices } from '@playwright/test'

// E2E against the real backend and PostgreSQL with recorded GitHub and OSV data
// (ADR-0009). Needs a database: docker compose up -d db (or the CI service).
const port = Number(process.env.E2E_PORT ?? 8766)
const databaseUrl = process.env.E2E_DATABASE_URL ?? 'postgresql://gitv:gitv@localhost:55432/gitv'

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['github'], ['html', { open: 'never' }]] : 'list',
  use: { baseURL: `http://127.0.0.1:${port}`, trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: `uv run alembic upgrade head && uv run python -m gitv.tools.serve --port ${port}`,
    cwd: '../backend',
    url: `http://127.0.0.1:${port}/api/v1/ready`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: {
      GITV_DATABASE_URL: databaseUrl,
      GITV_ENVIRONMENT: 'development',
      GITV_FRONTEND_DIST: '../frontend/dist',
      GITV_FAKE_REPOS_DIR: 'tests/fixtures/e2e/repos',
      GITV_FAKE_OSV_DIR: 'tests/fixtures/osv',
      GITV_SCANS_PER_HOUR_PER_IP: '1000',
    },
  },
})
