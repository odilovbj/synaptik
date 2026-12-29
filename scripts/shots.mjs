// node scripts/shots.mjs <outdir> <WxH> route[@ms][!selector-to-click]...
import { chromium } from '@playwright/test';
const [out, sz, ...R] = process.argv.slice(2), [w, h] = sz.split('x').map(Number);
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'] });
const c = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 500, hasTouch: w < 500 }), p = await c.newPage(); p.setDefaultTimeout(8000);
p.on('pageerror', e => console.log('PAGEERROR', e.message.slice(0, 300))); p.on('console', m => m.type() === 'error' && !/404|ERR_|Failed to load/.test(m.text()) && console.log('CONSOLE', m.text().slice(0, 200)));
await p.goto((process.env.BASE || 'http://127.0.0.1:4173/') + '#help'); await p.waitForTimeout(900); let n = 0;
for (const r of R) { const [head, ...cl] = r.split('!'), [k, ms] = head.split('@'); if (k) await p.evaluate(k => { location.hash = k; }, k); await p.waitForTimeout(Number(ms ?? 1500)); for (const s of cl) { try { await p.locator(s).first().click(); } catch (e) { console.log('NO CLICK', s, e.message.slice(0, 80)); } await p.waitForTimeout(900); }
  await p.screenshot({ path: `${out}/${w}-${String(++n).padStart(2, '0')}-${(k || 'same').replace(/[^a-z0-9]/gi, '_').slice(0, 40)}.jpg`, type: 'jpeg', quality: 74, fullPage: !process.env.VIEW });
  const o = await p.evaluate(() => { const W = innerWidth, bad = [...document.querySelectorAll('main *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > W + 2 && !e.closest('.scroll,svg,canvas,[data-scroll]'); }); return [document.documentElement.scrollWidth - W, bad.slice(0, 3).map(e => e.tagName + '.' + e.className)]; }); if (o[0] > 0) console.log(k, 'OVERFLOW', JSON.stringify(o)); }
await b.close();
