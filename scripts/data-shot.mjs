// photographs the dataset page with the practice dataset loaded
import { chromium } from '@playwright/test';
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const c = await b.newContext({ viewport: { width: 1440, height: 900 } }), p = await c.newPage();
p.on('pageerror', e => console.log('PAGEERROR', e.message.slice(0, 200))); p.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log('C', m.text().slice(0, 160)));
await p.goto('http://127.0.0.1:4173/#research-data'); await p.waitForTimeout(1500);
await p.getByRole('button', { name: /practice dataset/i }).click(); await p.waitForTimeout(1200);
await p.screenshot({ path: '/tmp/g/data-full.jpg', type: 'jpeg', quality: 76, fullPage: true });
const o = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (o > 0) console.log('OVERFLOW', o);
await b.close();
