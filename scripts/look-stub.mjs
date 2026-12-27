// node /tmp/mol.mjs <outdir> <WxH> route[@ms]...   replays recorded database answers so the new explorers can be photographed
import { chromium } from '@playwright/test'; import { readFileSync } from 'fs';
const [out, sz, ...R] = process.argv.slice(2), [w, h] = sz.split('x').map(Number), fx = n => readFileSync('/tmp/fx/' + n);
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'] });
const c = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 500, hasTouch: w < 500 }), p = await c.newPage();
p.on('pageerror', e => console.log('PAGEERROR', e.message.slice(0, 300))); p.on('console', m => m.type() === 'error' && console.log('CONSOLE', m.text().slice(0, 200)));
const json = (route, body) => route.fulfill({ contentType: 'application/json', body });
await c.route('**/*', async route => { const u = route.request().url(); if (u.startsWith('http://127.0.0.1:4173')) return route.continue();
  if (u.includes('rest.uniprot.org')) return json(route, fx('uniprot.json'));
  if (u.includes('search.rcsb.org')) return json(route, fx('rcsb_search.json'));
  if (u.includes('data.rcsb.org')) return json(route, fx('rcsb_gql.json'));
  if (u.includes('files.rcsb.org')) return route.fulfill({ contentType: 'text/plain', body: fx('test.cif') });
  if (u.includes('pubchem') && u.includes('/property/')) return json(route, fx('pubchem_prop.json'));
  if (u.includes('pubchem') && u.includes('/description/')) return json(route, fx('pubchem_desc.json'));
  if (u.includes('pubchem') && u.includes('SDF')) return route.fulfill({ contentType: 'text/plain', body: fx('test.sdf') });
  if (u.includes('opentargets')) { const q = JSON.parse(route.request().postData() || '{}').query || ''; return json(route, fx(/search\(/.test(q) ? 'ot_search.json' : /target\(/.test(q) ? 'ot_target.json' : 'ot_disease.json')); }
  if (u.includes('clinicaltrials.gov')) return json(route, fx('ct.json'));
  console.log('UNSTUBBED', u.slice(0, 120)); return route.abort(); });
await p.goto('http://127.0.0.1:4173/#help'); await p.waitForTimeout(900);
for (const r of R) { const [k, ms] = r.split('@'); await p.evaluate(k => { location.hash = k; }, k); await p.waitForTimeout(Number(ms ?? 2600)); await p.screenshot({ path: `${out}/${w}-${k.replace(/[^a-z0-9]/gi, '_')}.jpg`, type: 'jpeg', quality: 78, fullPage: true });
  const o = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (o > 0) console.log(k, 'OVERFLOW', o); }
await b.close();
