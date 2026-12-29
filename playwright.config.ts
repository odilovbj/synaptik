import { defineConfig } from '@playwright/test';
const chrome = process.env.CHROME, py = process.env.PYTHON ?? 'python3';
export default defineConfig({ testDir: 'tests/e2e', timeout: 90_000, workers: 1, retries: process.env.CI ? 1 : 0, reporter: 'list', use: { viewport: { width: 1280, height: 800 }, launchOptions: { executablePath: chrome, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'] } },
  webServer: [{ command: 'npx vite preview --port 4174 --strictPort --host 127.0.0.1', port: 4174, reuseExistingServer: false }, { command: `${py} server/tests/serve.py 4175 ${process.env.MAIL ?? '/tmp/synaptik-e2e-mail'}`, url: 'http://127.0.0.1:4175/api/health', timeout: 60_000, reuseExistingServer: false }] });
