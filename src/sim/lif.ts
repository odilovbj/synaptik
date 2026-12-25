export interface LIFParams { tau: number; Vrest: number; Vth: number; Vreset: number; R: number; I: number; ref: number }
export const LIF_DEFAULT: LIFParams = { tau: 20, Vrest: -70, Vth: -50, Vreset: -65, R: 10, I: 2.5, ref: 2 };
export interface LIFResult { t: Float64Array; V: Float64Array; spikes: number[]; rate: number }
/** Exact solution between spikes: no step-size error in the spike times. tau, ref in ms; R in MOhm; I in nA. */
export function runLIF(p: LIFParams, T = 300, on = 20): LIFResult {
  const Vinf = p.Vrest + p.R * p.I, spikes: number[] = []; let t0 = on, v0 = p.Vrest;
  if (Vinf > p.Vth) while (true) { const dt = p.tau * Math.log((Vinf - v0) / (Vinf - p.Vth)); const s = t0 + dt; if (s >= T) break; spikes.push(s); t0 = s + p.ref; v0 = p.Vreset; if (spikes.length > 5000) break; }
  const n = Math.round(T / 0.1) + 1, t = new Float64Array(n), V = new Float64Array(n); let k = 0;
  for (let i = 0; i < n; i++) { const x = i * 0.1; t[i] = x; while (k < spikes.length && spikes[k] <= x) k++; if (x < on) V[i] = p.Vrest; else if (k === 0) V[i] = Vinf + (p.Vrest - Vinf) * Math.exp(-(x - on) / p.tau); else { const s = spikes[k - 1]; V[i] = x - s < 0.1 ? 20 : x < s + p.ref ? p.Vreset : Vinf + (p.Vreset - Vinf) * Math.exp(-(x - s - p.ref) / p.tau); } }
  return { t, V, spikes, rate: lifRate(p) };
}
/** Closed-form steady firing rate in spikes per second. */
export function lifRate(p: LIFParams): number { const Vinf = p.Vrest + p.R * p.I; return Vinf <= p.Vth ? 0 : 1000 / (p.ref + p.tau * Math.log((Vinf - p.Vreset) / (Vinf - p.Vth))); }
