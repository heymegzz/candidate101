import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests', fullyParallel: true, reporter: 'list',
  use: {
    baseURL: process.env.C101_TEST_URL || 'http://127.0.0.1:8765',
    launchOptions: process.env.C101_CHROME ? { executablePath: process.env.C101_CHROME } : {},
  },
})
