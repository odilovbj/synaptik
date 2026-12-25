import { rng } from './random';
/** Hopfield associative memory: Hebbian storage, asynchronous recall. */
export interface MemParams { size: number; patterns: number; noise: number; lesion: number; seed: number }
export const MEM_DEFAULT: MemParams = { size: 12, patterns: 4, noise: 0.2, lesion: 0, seed: 3 };
export function runMemory(p: MemParams) { const N = p.size * p.size, r = rng(p.seed), P = Array.from({ length: p.patterns }, () => Int8Array.from({ length: N }, () => r.u() < 0.5 ? -1 : 1)), W = new Float64Array(N * N);
  for (const x of P) for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) if (i !== j) W[i * N + j] += x[i] * x[j] / N; if (p.lesion > 0) for (let i = 0; i < N; i++) for (let j = 0; j < i; j++) if (r.u() < p.lesion) W[i * N + j] = W[j * N + i] = 0;
  const target = P[0], s = Int8Array.from(target, v => r.u() < p.noise ? -v : v), cue = s.slice(), energy = () => { let e = 0; for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) e -= W[i * N + j] * s[i] * s[j] / 2; return e; }, overlap = (a: Int8Array) => { let o = 0; for (let i = 0; i < N; i++) o += a[i] * target[i]; return o / N; };
  const frames = [s.slice()], E = [energy()], O = [overlap(s)]; for (let sweep = 0; sweep < 12; sweep++) { let ch = 0; for (let k = 0; k < N; k++) { const i = Math.floor(r.u() * N); let h = 0; for (let j = 0; j < N; j++) h += W[i * N + j] * s[j]; const v = h > 0 ? 1 : h < 0 ? -1 : s[i]; if (v !== s[i]) { s[i] = v as 1 | -1; ch++; } } frames.push(s.slice()); E.push(energy()); O.push(overlap(s)); if (!ch && sweep > 2) break; }
  return { target, cue, frames, energy: E, overlap: O }; }
