export type SynKind = 'AMPA' | 'NMDA' | 'GABA-A';
export interface SynParams { kind: SynKind; g: number; rate: number; Mg: number; U: number; tauRec: number; tauFac: number; hold: number }
export const SYN: Record<SynKind, { rise: number; decay: number; E: number }> = { AMPA: { rise: 0.5, decay: 3, E: 0 }, NMDA: { rise: 5, decay: 80, E: 0 }, 'GABA-A': { rise: 0.5, decay: 8, E: -75 } };
export const SYN_DEFAULT: SynParams = { kind: 'AMPA', g: 1, rate: 20, Mg: 1, U: 0.5, tauRec: 200, tauFac: 10, hold: -65 };
/** Voltage-dependent magnesium block of NMDA receptors (Jahr and Stevens 1990). */
export const mgBlock = (V: number, Mg: number) => 1 / (1 + Mg / 3.57 * Math.exp(-0.062 * V));
export const biexp = (t: number, r: number, d: number) => { if (t < 0) return 0; const tp = r * d / (d - r) * Math.log(d / r), N = 1 / (Math.exp(-tp / d) - Math.exp(-tp / r)); return N * (Math.exp(-t / d) - Math.exp(-t / r)); };
export interface SynResult { t: Float64Array; g: Float64Array; V: Float64Array; release: { t: number; amp: number }[] }
/** Tsodyks-Markram short-term plasticity feeding a two-exponential conductance onto a passive 20 ms membrane (10 nS leak, 200 pF). */
export function runSynapse(p: SynParams, T = 400, count = 6): SynResult {
  const s = SYN[p.kind], dt = 0.05, n = Math.round(T / dt / 4) + 1, isi = 1000 / p.rate, times = Array.from({ length: count }, (_, i) => 20 + i * isi).filter(t => t < T); const release: { t: number; amp: number }[] = []; let R = 1, u = p.U, last = -1;
  for (const t of times) { if (last >= 0) { const d = t - last; R = 1 - (1 - R) * Math.exp(-d / p.tauRec); u = p.U + (u - p.U) * Math.exp(-d / p.tauFac); } release.push({ t, amp: u * R }); R -= u * R; u += p.U * (1 - u); last = t; }
  const tt = new Float64Array(n), g = new Float64Array(n), V = new Float64Array(n); let v = p.hold; const cond = (t: number) => { let x = 0; for (const r of release) if (r.t <= t) x += r.amp * biexp(t - r.t, s.rise, s.decay); return x * p.g; };
  const f = (t: number, v: number) => (-(v - p.hold) * 10 - cond(t) * (p.kind === 'NMDA' ? mgBlock(v, p.Mg) : 1) * (v - s.E)) / 200;
  for (let i = 0; i < (n - 1) * 4 + 1; i++) { const t = i * dt; if (i % 4 === 0) { tt[i / 4] = t; g[i / 4] = cond(t); V[i / 4] = v; } const a = f(t, v), b = f(t + dt / 2, v + dt / 2 * a); const c = f(t + dt / 2, v + dt / 2 * b), d = f(t + dt, v + dt * c); v += dt / 6 * (a + 2 * b + 2 * c + d); }
  return { t: tt, g, V, release };
}
