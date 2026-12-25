import { rng } from './random';
/** Sparse excitatory-inhibitory network of leaky integrate-and-fire neurons with delta synapses (after Brunel 2000). */
export interface NetParams { NE: number; NI: number; p: number; J: number; g: number; nu: number; delay: number; seed: number; T: number }
export const NET_DEFAULT: NetParams = { NE: 800, NI: 200, p: 0.1, J: 0.2, g: 5, nu: 2, delay: 1.5, seed: 1, T: 600 };
export interface NetResult { spikesT: Float32Array; spikesI: Uint16Array; rateE: number; rateI: number; pop: Float64Array; freqs: number[]; power: number[]; peak: number | null; cv: number }
export function runNetwork(p: NetParams): NetResult {
  const N = p.NE + p.NI, r = rng(p.seed), dt = 0.1, tau = 20, th = 20, vr = 10, ref = 20, D = Math.max(1, Math.round(p.delay / dt)), CE = Math.round(p.p * p.NE), steps = Math.round(p.T / dt);
  const out: Uint16Array[] = []; { const lists: number[][] = Array.from({ length: N }, () => []); const CI = Math.round(p.p * p.NI); for (let i = 0; i < N; i++) { for (let k = 0; k < CE; k++) lists[Math.floor(r.u() * p.NE)].push(i); for (let k = 0; k < CI; k++) lists[p.NE + Math.floor(r.u() * p.NI)].push(i); } for (const l of lists) out.push(Uint16Array.from(l)); }
  const nuTh = th / (p.J * CE * tau), lam = p.nu * nuTh * CE * dt, V = new Float64Array(N), R = new Int32Array(N), buf = Array.from({ length: D + 1 }, () => new Float64Array(N)), dec = Math.exp(-dt / tau), st: number[] = [], si: number[] = [], pop = new Float64Array(Math.ceil(p.T)); let nE = 0, nI = 0; const warm = Math.min(100, p.T / 4);
  for (let i = 0; i < N; i++) V[i] = r.u() * th; const lastS = new Float64Array(N).fill(-1), sum = new Float64Array(N), sq = new Float64Array(N), cnt = new Int32Array(N);
  for (let s = 0; s < steps; s++) { const inp = buf[s % (D + 1)], fut = buf[(s + D) % (D + 1)], t = s * dt;
    for (let i = 0; i < N; i++) { const x = inp[i] + p.J * r.poisson(lam); inp[i] = 0; if (R[i] > 0) { R[i]--; continue; } V[i] = V[i] * dec + x;
      if (V[i] >= th) { V[i] = vr; R[i] = ref; if (st.length < 400000) { st.push(t); si.push(i); } pop[Math.floor(t)]++; if (t >= warm) { if (i < p.NE) nE++; else nI++; if (lastS[i] >= 0) { const d = t - lastS[i]; sum[i] += d; sq[i] += d * d; cnt[i]++; } lastS[i] = t; } const w = i < p.NE ? p.J : -p.g * p.J, o = out[i]; for (let k = 0; k < o.length; k++) fut[o[k]] += w; } } }
  const sec = (p.T - warm) / 1000; let cv = 0, c = 0; for (let i = 0; i < N; i++) if (cnt[i] > 2) { const m = sum[i] / cnt[i]; cv += Math.sqrt(Math.max(0, sq[i] / cnt[i] - m * m)) / m; c++; }
  const x = Array.from(pop.slice(Math.ceil(warm)), v => v / N * 1000), sp = spectrum(x);
  return { spikesT: Float32Array.from(st), spikesI: Uint16Array.from(si), rateE: nE / p.NE / sec, rateI: nI / p.NI / sec, pop: Float64Array.from(pop, v => v / N * 1000), ...sp, cv: c ? cv / c : 0 };
}
/** Periodogram of a 1 kHz signal, averaged over neighbouring frequencies; peak reported only if it stands clear of the median. */
export function spectrum(x: number[]) { const n = x.length, m = x.reduce((a, b) => a + b, 0) / n, freqs: number[] = [], raw: number[] = []; for (let f = 2; f <= 250; f += 2) { let a = 0, b = 0; for (let i = 0; i < n; i++) { const w = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (n - 1)), ph = 2 * Math.PI * f * i / 1000; a += (x[i] - m) * w * Math.cos(ph); b += (x[i] - m) * w * Math.sin(ph); } freqs.push(f); raw.push((a * a + b * b) / n); }
  const power = raw.map((_, i) => { const s = raw.slice(Math.max(0, i - 2), i + 3); return s.reduce((a, b) => a + b, 0) / s.length; }), med = [...power].sort((a, b) => a - b)[power.length >> 1], k = power.indexOf(Math.max(...power)); return { freqs, power, peak: power[k] > 6 * med ? freqs[k] : null }; }
