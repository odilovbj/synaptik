/** Pair-based spike-timing-dependent plasticity, all-to-all pairs. dt = post - pre in ms. */
export interface STDPParams { Ap: number; Am: number; tp: number; tm: number; dt: number; pairs: number; freq: number; w0: number; wmax: number }
export const STDP_DEFAULT: STDPParams = { Ap: 0.01, Am: 0.0105, tp: 20, tm: 20, dt: 10, pairs: 60, freq: 1, w0: 0.5, wmax: 1 };
export const stdpWindow = (d: number, p: STDPParams) => d > 0 ? p.Ap * Math.exp(-d / p.tp) : d < 0 ? -p.Am * Math.exp(d / p.tm) : 0;
export function runSTDP(p: STDPParams) { const T = 1000 / p.freq, ev: { t: number; pre: boolean }[] = []; for (let i = 0; i < p.pairs; i++) { ev.push({ t: i * T, pre: true }, { t: i * T + p.dt, pre: false }); } ev.sort((a, b) => a.t - b.t);
  let x = 0, y = 0, last = ev[0].t, w = p.w0; const t: number[] = [0], W: number[] = [w]; for (const e of ev) { const d = e.t - last; x *= Math.exp(-d / p.tp); y *= Math.exp(-d / p.tm); last = e.t; if (e.pre) { w -= p.Am * y; x += 1; } else { w += p.Ap * x; y += 1; } w = Math.min(p.wmax, Math.max(0, w)); t.push((e.t - ev[0].t) / 1000); W.push(w); } return { t, w: W, change: (w - p.w0) / p.w0 * 100 }; }
