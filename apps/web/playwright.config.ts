import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  workers: 1,
  timeout: 150_000,
  expect: { timeout: 90_000 },
  use: {
    baseURL: process.env.GIGBID_WEB_URL ?? 'http://127.0.0.1:5173',
    channel: process.env.CI ? 'chromium' : 'chrome',
    headless: true,
    trace: 'retain-on-failure',
  },
})
