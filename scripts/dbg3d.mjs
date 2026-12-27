import { chromium } from '@playwright/test'; import { readFileSync } from 'fs';
const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'] });
const c = await b.newContext({ viewport: { width: 900, height: 700 }, deviceScaleFactor: 1 }), p = await c.newPage();
p.on('pageerror', e => console.log('PAGEERROR', e.message.slice(0, 300)));
await p.goto('http://127.0.0.1:4173/#help'); await p.waitForTimeout(700);
const cif = readFileSync('/tmp/fx/test.cif', 'utf8');
console.log(await p.evaluate(async ([cif, chunk]) => { const out = [];
  const el = document.createElement('div'); el.style.cssText = 'position:fixed;left:0;top:0;width:500px;height:400px;background:#fff;z-index:9999'; document.body.append(el);
  const m = await import(chunk), $ = m.createViewer ? m : m.default, v = $.createViewer(el, { backgroundColor: 'white' }); v.addModel(cif, 'cif');
  v.setStyle({}, { cartoon: { color: 'spectrum' } }); v.zoomTo(); v.render();
  const ink = () => { const cv = el.querySelector('canvas'), g = document.createElement('canvas'); g.width = cv.width; g.height = cv.height; const x = g.getContext('2d'); x.drawImage(cv, 0, 0); const d = x.getImageData(0, 0, g.width, g.height).data; let k = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 240 || d[i + 1] < 240 || d[i + 2] < 240) k++; return Math.round(k / (g.width * g.height) * 1000) / 10; };
  out.push(['after zoomTo', ink(), JSON.stringify(v.getView()).slice(0, 120)]);
  for (const z of [2, 2, 2]) { v.zoom(z); v.render(); out.push(['zoom x' + z, ink()]); }
  v.zoomTo(); v.setStyle({}, { sphere: { scale: 1 } }); v.render(); out.push(['spheres after zoomTo', ink()]);
  const mdl = v.getModel(0), a = mdl.selectedAtoms({}); out.push(['x range', Math.min(...a.map(q => q.x)).toFixed(1), Math.max(...a.map(q => q.x)).toFixed(1), 'z', Math.min(...a.map(q => q.z)).toFixed(1), Math.max(...a.map(q => q.z)).toFixed(1)]);
  return JSON.stringify(out); }, [cif, '/assets/' + (await (await fetch('http://127.0.0.1:4173/index.html')).text(), '3Dmol-wH73xlSJ.js')]));
await b.close();
