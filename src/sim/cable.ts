/** A traced neuron with its branches as an electrical model.
 *  Channels, densities, temperature and the standard axon follow Mainen and Sejnowski 1996 (ModelDB 2488), with the corrections the authors published beside the code.
 *  Every branch of the tracing becomes compartments of at most 50 um. All compartments are solved together with backward Euler (Hines 1984). */
export interface Shape { branches: { kind: number; parent: number; from: number; n: number }[]; p: ArrayLike<number>; r: ArrayLike<number>; soma: { r: number } }
export interface CableParams { gNaAxon: number; gNaDend: number; gKv: number; gKm: number; gKCa: number; gCa: number; I: number; at: number; spines: number; syn: number }
export const CABLE_DEFAULT: CableParams = { gNaAxon: 30000, gNaDend: 20, gKv: 200, gKm: 0.1, gKCa: 3, gCa: 0.3, I: 0.2, at: 0, spines: 1, syn: 0 };
export const CABLE_TIME = { pre: 50, stim: 400, post: 50, dt: 0.025, every: 8 };
export type Part = 'soma' | 'dendrite' | 'hill' | 'initial' | 'myelin' | 'node';
export interface Tree { n: number; parent: Int32Array; area: Float64Array; axial: Float64Array; part: Part[]; branch: Int32Array; first: Int32Array; count: Int32Array; dist: Float64Array; xyz: Float64Array; axon: number }
const RA = 150;
/** Cuts the tracing into compartments, the way NEURON does: areas and resistances are summed over the cone-shaped pieces between traced points. */
export function cut(s: Shape, spines = 1, longest = 50): Tree {
  const parent: number[] = [-1], area: number[] = [4 * Math.PI * s.soma.r ** 2], res: number[] = [0], part: Part[] = ['soma'], branch: number[] = [-1], dist: number[] = [0], pos: number[] = [0, 0, 0], first = new Int32Array(s.branches.length).fill(-1), count = new Int32Array(s.branches.length), end = new Int32Array(s.branches.length).fill(-1), endD = new Float64Array(s.branches.length);
  s.branches.forEach((b, bi) => { if (b.kind === 2) return; const up = b.parent < 0 ? 0 : end[b.parent], d0 = b.parent < 0 ? s.soma.r : endD[b.parent]; if (up < 0) return;
    const L = new Float64Array(b.n), P = (i: number, c: number) => s.p[(b.from + i) * 3 + c]; for (let i = 1; i < b.n; i++) L[i] = L[i - 1] + Math.hypot(P(i, 0) - P(i - 1, 0), P(i, 1) - P(i - 1, 1), P(i, 2) - P(i - 1, 2));
    const T = L[b.n - 1]; if (!(T > 0)) { end[bi] = up; endD[bi] = d0; return; } const n = Math.floor(T / longest) + 1, A = new Float64Array(n), half = new Float64Array(2 * n);
    for (let i = 1; i < b.n; i++) { const l = L[i] - L[i - 1]; if (l <= 0) continue; const ra = s.r[b.from + i - 1], rb = s.r[b.from + i]; let x = L[i - 1]; while (x < L[i] - 1e-9) { const h = Math.min(2 * n - 1, Math.floor(x / T * 2 * n + 1e-9)), to = Math.min(L[i], (h + 1) * T / (2 * n)), r1 = ra + (rb - ra) * (x - L[i - 1]) / l, r2 = ra + (rb - ra) * (to - L[i - 1]) / l, q = to - x; A[h >> 1] += Math.PI * (r1 + r2) * Math.hypot(q, r1 - r2); half[h] += 0.01 * RA * q / (Math.PI * r1 * r2); x = to > x ? to : L[i]; } }
    const whole = A.reduce((a, v) => a + v, 0), F = (T * 0.83 * spines + whole) / whole; first[bi] = parent.length; count[bi] = n;
    for (let k = 0; k < n; k++) { const x = (k + 0.5) * T / n; let i = 1; while (i < b.n - 1 && L[i] < x) i++; const f = (x - L[i - 1]) / (L[i] - L[i - 1] || 1); parent.push(k ? parent.length - 1 : up); area.push(A[k] * F); res.push(half[2 * k] + (k ? half[2 * k - 1] : 0)); part.push('dendrite'); branch.push(bi); dist.push(d0 + x); for (let c = 0; c < 3; c++) pos.push(P(i - 1, c) + f * (P(i, c) - P(i - 1, c))); }
    parent.push(parent.length - 1); area.push(0); res.push(half[2 * n - 1]); part.push('dendrite'); branch.push(bi); dist.push(d0 + T); for (let c = 0; c < 3; c++) pos.push(P(b.n - 1, c)); end[bi] = parent.length - 1; endD[bi] = d0 + T; });
  const axon = parent.length, d = s.soma.r / 10; let up = 0, x = 0, carry = 0;
  const tube = (kind: Part, len: number, n: number, dia: (u: number) => number) => { for (let k = 0; k < n; k++) { const l = len / n, D = dia((k + 0.5) / n), h = 0.01 * RA * (l / 2) / (Math.PI * D * D / 4); parent.push(up); area.push(Math.PI * D * l); res.push(carry + h); part.push(kind); branch.push(-2); x += l / 2; dist.push(s.soma.r + x); pos.push(0, -s.soma.r - x, 0); x += l / 2; up = parent.length - 1; carry = h; } };
  tube('hill', 10, 5, u => d * (4 - 3 * u)); tube('initial', 15, 5, () => d); for (let i = 0; i < 5; i++) { tube('myelin', 100, 5, () => d); tube('node', 1, 1, () => d * 0.75); }
  return { n: parent.length, parent: Int32Array.from(parent), area: Float64Array.from(area), axial: Float64Array.from(res), part, branch: Int32Array.from(branch), first, count, dist: Float64Array.from(dist), xyz: Float64Array.from(pos), axon };
}
// ---------- channel speeds, in tables of 0.05 mV ----------
const Q = 2.3 ** ((37 - 23) / 10), LO = -120, HI = 100, SUB = 20, NT = (HI - LO) * SUB + 1, ef = (z: number) => Math.abs(z) < 1e-6 ? 1 - z / 2 : z / (Math.exp(z) - 1);
const two = (a: number, b: number): [number, number] => [a / (a + b), 1 / Q / (a + b)];
export const speeds = (v: number) => { const u = v - 5, m = two(0.182 * 9 * ef((-35 - u) / 9), 0.124 * 9 * ef((u + 35) / 9)), th = two(0.024 * 5 * ef((-50 - u) / 5), 0.0091 * 5 * ef((u + 75) / 5))[1], hi = 1 / (1 + Math.exp((u + 65) / 6.2)), n = two(0.02 * 9 * ef(-(v - 25) / 9), 0.002 * 9 * ef((v - 25) / 9)), k = two(0.001 * 9 * ef(-(v + 30) / 9), 0.001 * 9 * ef((v + 30) / 9)), c = two(0.209 * ef(-(27 + v) / 3.8), 0.94 * Math.exp((-75 - v) / 17)), i = two(0.000457 * Math.exp((-13 - v) / 50), 0.0065 / (Math.exp((-v - 15) / 28) + 1)); return [m[0], m[1], hi, th, n[0], n[1], k[0], k[1], c[0], c[1], i[0], i[1]]; };
let TAB: { dt: number; inf: Float64Array[]; ex: Float64Array[] } | null = null;
const table = (dt: number) => { if (TAB?.dt === dt) return TAB; const inf = Array.from({ length: 6 }, () => new Float64Array(NT + 1)), ex = Array.from({ length: 6 }, () => new Float64Array(NT + 1)); for (let i = 0; i <= NT; i++) { const s = speeds(LO + i / SUB); for (let k = 0; k < 6; k++) { inf[k][i] = s[2 * k]; ex[k][i] = 1 - Math.exp(-dt / s[2 * k + 1]); } } return TAB = { dt, inf, ex }; };
export interface CableResult { t: Float32Array; frames: Float32Array; n: number; soma: Float32Array; spikes: number[]; spikesAt: number[]; rest: number; ca: Float32Array; ms: number }
/** Voltage of every compartment. `at` is where the current goes in; `syn` is the largest conductance (nS) of one excitatory synapse there instead of the current. */
export function runCable(tree: Tree, p: CableParams, time = CABLE_TIME): CableResult {
  const began = Date.now(), { n, parent, area, part } = tree, { dt } = time, T = table(dt), E = { na: 60, k: -90, l: -70, ca: 140 };
  const V = new Float64Array(n).fill(-70), S = Array.from({ length: 6 }, () => new Float64Array(n)), kca = new Float64Array(n), ca = new Float64Array(n).fill(1e-4), c = new Float64Array(n), gl = new Float64Array(n), gg = Array.from({ length: 5 }, () => new Float64Array(n)), ax = new Float64Array(n), D0 = new Float64Array(n), D = new Float64Array(n), R = new Float64Array(n);
  const s0 = speeds(-70); for (let k = 0; k < 6; k++) S[k].fill(s0[2 * k]); kca.fill(0.01e-4 / (0.01e-4 + 0.02));
  for (let i = 0; i < n; i++) { const a = area[i], w = part[i], den = w === 'soma' || w === 'dendrite', u = 1e-6 * Q * a; // pS per um2 times um2, in uS
    c[i] = (w === 'myelin' ? 0.04 : 0.75) * a * 1e-5 / dt; gl[i] = (w === 'node' ? 0.02 : 1 / 30000) * a * 1e-2; gg[0][i] = u * (w === 'soma' || w === 'dendrite' || w === 'myelin' ? p.gNaDend : p.gNaAxon); gg[1][i] = u * (w === 'soma' ? p.gKv : w === 'hill' || w === 'initial' ? p.gKv * 10 : 0); if (den) { gg[2][i] = u * p.gKm; gg[3][i] = u * p.gKCa; gg[4][i] = u * p.gCa; } }
  for (let i = 1; i < n; i++) { ax[i] = 1 / tree.axial[i]; D0[i] += ax[i]; D0[parent[i]] += ax[i]; }
  const total = time.pre + time.stim + time.post, N = Math.round(total / dt), F = Math.floor(N / time.every) + 1, frames = new Float32Array(F * n), t = new Float32Array(F), soma = new Float32Array(F), cal = new Float32Array(F), spikes: number[] = [], spikesAt: number[] = [], on = Math.round(time.pre / dt), off = Math.round((time.pre + time.stim) / dt), at = Math.max(0, Math.min(n - 1, p.at)); let rest = -70;
  const keep = (f: number, x: number) => { t[f] = x; soma[f] = V[0]; cal[f] = ca[0] * 1e6; frames.set(V, f * n); }; keep(0, 0);
  const [m, h, k1, km, cm, ch] = S, [GN, GK, GM, GC, GA] = gg, ica = new Float64Array(n);
  for (let q = 0; q < N; q++) { if (q === on) rest = V[0]; const was = V[0], wasAt = V[at];
    for (let i = 0; i < n; i++) { const v = V[i], gn = GN[i] * m[i] * m[i] * m[i] * h[i], gk = GK[i] * k1[i] + GM[i] * km[i] + GC[i] * kca[i], ga = GA[i] * cm[i] * cm[i] * ch[i]; ica[i] = ga * (v - E.ca); D[i] = D0[i] + c[i] + gl[i] + gn + gk + ga; R[i] = c[i] * v + gl[i] * E.l + gn * E.na + gk * E.k + ga * E.ca; }
    if (p.syn > 0) { const x = (q + 1) * dt - time.pre; if (x > 0) { const g = p.syn * 1e-3 * (Math.exp(-x / 3) - Math.exp(-x / 0.3)) / 0.6968; D[at] += g; } } else if (q >= on && q < off) R[at] += p.I;
    for (let i = n - 1; i > 0; i--) { const a = parent[i], f = ax[i] / D[i]; D[a] -= f * ax[i]; R[a] += f * R[i]; } V[0] = R[0] / D[0]; for (let i = 1; i < n; i++) V[i] = (R[i] + ax[i] * V[parent[i]]) / D[i];
    for (let i = 0; i < n; i++) { if (area[i] === 0) continue; const x = (Math.min(HI, Math.max(LO, V[i])) - LO) * SUB, j = Math.floor(x), f = x - j, w = part[i]; for (let k = 0; k < 6; k++) { if (k === 1 + 1 && w !== 'soma' && w !== 'hill' && w !== 'initial') continue; if (k > 2 && w !== 'soma' && w !== 'dendrite') break; const a = T.inf[k], b = T.ex[k], y = S[k]; y[i] += (a[j] + f * (a[j + 1] - a[j]) - y[i]) * (b[j] + f * (b[j + 1] - b[j])); }
      if (w === 'soma' || w === 'dendrite') { const a = 0.01 * ca[i]; kca[i] += (a / (a + 0.02) - kca[i]) * (1 - Math.exp(-dt * Q * (a + 0.02))); const den = -ica[i] / area[i] * 1e2, drive = den > 0 ? 1e4 * den / (2 * 96485.3321 * 0.1) : 0; ca[i] = (ca[i] + dt * (drive + 1e-4 / 200)) / (1 + dt / 200); } }
    const now = (q + 1) * dt; if (was < 0 && V[0] >= 0) spikes.push(now - dt * V[0] / (V[0] - was)); if (wasAt < 0 && V[at] >= 0) spikesAt.push(now - dt * V[at] / (V[at] - wasAt)); if ((q + 1) % time.every === 0) keep((q + 1) / time.every, now); }
  return { t, frames, n, soma, spikes, spikesAt, rest, ca: cal, ms: Date.now() - began };
}
