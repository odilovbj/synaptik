import { dexp } from './dexp';
export interface HHParams { gNa: number; gK: number; gL: number; I: number; ENa: number; EK: number; EL: number; C: number }
export const HH_DEFAULT: HHParams = { gNa: 120, gK: 36, gL: 0.3, I: 10, ENa: 50, EK: -77, EL: -54.387, C: 1 };
export interface Protocol { settle: number; pre: number; stim: number; post: number; dt: number; every: number }
export const PROTOCOL: Protocol = { settle: 300, pre: 20, stim: 150, post: 30, dt: 0.025, every: 4 };
export interface HHResult { t: Float64Array; V: Float64Array; m: Float64Array; h: Float64Array; n: Float64Array; spikes: number[]; rest: number; rate: number | null; sustained: boolean }
const vt = (x: number, y: number) => { const q = x / y; return q < 1e-7 && q > -1e-7 ? y * (1 - q / 2) : x / (dexp(q) - 1); };
export const rates = {
  am: (V: number) => 0.1 * vt(-(V + 40), 10), bm: (V: number) => 4 * dexp(-(V + 65) / 18),
  ah: (V: number) => 0.07 * dexp(-(V + 65) / 20), bh: (V: number) => 1 / (dexp(-(V + 35) / 10) + 1),
  an: (V: number) => 0.01 * vt(-(V + 55), 10), bn: (V: number) => 0.125 * dexp(-(V + 65) / 80),
};
export const steady = (V: number) => { const a = rates; const f = (x: number, y: number) => [x / (x + y), 1 / (x + y)] as const; const m = f(a.am(V), a.bm(V)), h = f(a.ah(V), a.bh(V)), n = f(a.an(V), a.bn(V)); return { m: m[0], h: h[0], n: n[0], tm: m[1], th: h[1], tn: n[1] }; };
/** Fourth-order Runge-Kutta. The neuron first settles without current, then receives a current step. */
export function runHH(p: HHParams, q: Protocol = PROTOCOL, start?: Float64Array): HHResult & { settled: Float64Array } {
  const y = new Float64Array(4), k = new Float64Array(4), a = new Float64Array(4), s = new Float64Array(4); const dt = q.dt, { am, bm, ah, bh, an, bn } = rates;
  const f = (u: Float64Array, I: number) => { const V = u[0], m = u[1], h = u[2], n = u[3];
    k[0] = (I - p.gNa * m * m * m * h * (V - p.ENa) - p.gK * n * n * n * n * (V - p.EK) - p.gL * (V - p.EL)) / p.C;
    k[1] = am(V) * (1 - m) - bm(V) * m; k[2] = ah(V) * (1 - h) - bh(V) * h; k[3] = an(V) * (1 - n) - bn(V) * n; };
  let d0 = 0, d1 = 0;
  const step = (I: number) => { f(y, I); d0 = k[0]; for (let i = 0; i < 4; i++) { s[i] = k[i]; a[i] = y[i] + dt / 2 * k[i]; } f(a, I); for (let i = 0; i < 4; i++) { s[i] += 2 * k[i]; a[i] = y[i] + dt / 2 * k[i]; }
    f(a, I); for (let i = 0; i < 4; i++) { s[i] += 2 * k[i]; a[i] = y[i] + dt * k[i]; } f(a, I); for (let i = 0; i < 4; i++) y[i] += dt / 6 * (s[i] + k[i]); };
  if (start) y.set(start); else { const z = steady(-65); y[0] = -65; y[1] = z.m; y[2] = z.h; y[3] = z.n; for (let i = 0, N = Math.round(q.settle / dt); i < N; i++) step(0); }
  const settled = y.slice(), rest = y[0], N = Math.round((q.pre + q.stim + q.post) / dt), on = Math.round(q.pre / dt), off = Math.round((q.pre + q.stim) / dt), M = Math.floor(N / q.every) + 1;
  const T = new Float64Array(M), V = new Float64Array(M), m = new Float64Array(M), h = new Float64Array(M), n = new Float64Array(M), spikes: number[] = [];
  const rec = (i: number) => { const j = i / q.every; T[j] = i * dt; V[j] = y[0]; m[j] = y[1]; h[j] = y[2]; n[j] = y[3]; }; rec(0);
  for (let i = 0; i < N; i++) { const I = i >= on && i < off ? p.I : 0, v0 = y[0]; step(I);
    if (v0 < 0 && y[0] >= 0) { f(y, I); d1 = k[0]; // cubic Hermite root for the crossing of 0 mV
      let lo = 0, hi = 1; const v1 = y[0]; for (let b = 0; b < 40; b++) { const u = (lo + hi) / 2, u2 = u * u, u3 = u2 * u; const v = (2 * u3 - 3 * u2 + 1) * v0 + (u3 - 2 * u2 + u) * dt * d0 + (-2 * u3 + 3 * u2) * v1 + (u3 - u2) * dt * d1; if (v < 0) lo = u; else hi = u; } spikes.push((i + (lo + hi) / 2) * dt); }
    if ((i + 1) % q.every === 0) rec(i + 1); }
  const st = spikes.filter(x => x >= q.pre && x < q.pre + q.stim), last = st[st.length - 1]; const sustained = st.length >= 3 && last > q.pre + q.stim - 40;
  return { t: T, V, m, h, n, spikes, rest, sustained, rate: sustained ? 1000 / (last - st[st.length - 2]) : null, settled };
}
export function describeHH(r: HHResult, q = PROTOCOL): string { const n = r.spikes.filter(x => x >= q.pre && x < q.pre + q.stim).length, before = r.spikes.some(x => x < q.pre);
  if (before) return `Fires without input`; if (r.rate) return `${r.rate.toFixed(1)} spikes per second`; if (n === 0) return 'No spike'; return n === 1 ? 'One spike, then silence' : `${n} spikes, then silence`; }
