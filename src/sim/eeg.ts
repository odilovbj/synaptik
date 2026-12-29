import { rng } from './random';
/** A pretend EEG recording with the usual rubbish in it, and the filters used to clean one.
 *  Nothing here is measured. The shapes and sizes follow what textbooks and reviews report, and every page that shows them says so. */
export const FS = 250;
export interface Biquad { b0: number; b1: number; b2: number; a1: number; a2: number }
/** Butterworth of even order, as a chain of second-order parts (Robert Bristow-Johnson's formulas, whose Q values give a Butterworth response). */
export function butter(kind: 'low' | 'high', fc: number, fs = FS, order = 4): Biquad[] {
  const w = 2 * Math.PI * Math.min(fc, fs / 2 * 0.999) / fs, c = Math.cos(w), s = Math.sin(w), out: Biquad[] = [];
  for (let k = 0; k < order / 2; k++) { const al = s / 2 * (2 * Math.cos((2 * k + 1) * Math.PI / (2 * order))), a0 = 1 + al;
    out.push(kind === 'low' ? { b0: (1 - c) / 2 / a0, b1: (1 - c) / a0, b2: (1 - c) / 2 / a0, a1: -2 * c / a0, a2: (1 - al) / a0 } : { b0: (1 + c) / 2 / a0, b1: -(1 + c) / a0, b2: (1 + c) / 2 / a0, a1: -2 * c / a0, a2: (1 - al) / a0 }); }
  return out;
}
/** A narrow stop at one frequency, for the hum of the electricity supply. */
export const notch = (f0: number, Q = 30, fs = FS): Biquad => { const w = 2 * Math.PI * f0 / fs, c = Math.cos(w), g = 1 / (1 + Math.tan(w / (2 * Q))); return { b0: g, b1: -2 * c * g, b2: g, a1: -2 * c * g, a2: 2 * g - 1 }; };
/** Steady state of one part when a constant 1 goes in, so that a filter can start without a jump. */
const rest = (q: Biquad) => { const B0 = q.b1 - q.a1 * q.b0, B1 = q.b2 - q.a2 * q.b0, z0 = (B0 + B1) / (1 + q.a1 + q.a2); return [z0, B1 - q.a2 * z0] as [number, number]; };
const gain = (q: Biquad) => (q.b0 + q.b1 + q.b2) / (1 + q.a1 + q.a2);
/** One pass, in the order the samples were recorded. `start` holds the state of each part. */
export function pass(x: ArrayLike<number>, sos: Biquad[], start?: number[][]): Float64Array {
  const y = new Float64Array(x.length), z = sos.map((_, i) => start ? [...start[i]] : [0, 0]);
  for (let n = 0; n < x.length; n++) { let v = x[n]; for (let i = 0; i < sos.length; i++) { const q = sos[i], o = q.b0 * v + z[i][0]; z[i][0] = q.b1 * v - q.a1 * o + z[i][1]; z[i][1] = q.b2 * v - q.a2 * o; v = o; } y[n] = v; }
  return y;
}
/** Forwards, then backwards, so that nothing is shifted in time. This is what offline EEG software does. */
export function both(x: ArrayLike<number>, sos: Biquad[]): Float64Array {
  if (!sos.length) return Float64Array.from(x as any); const pad = Math.min(x.length - 1, 3 * (2 * sos.length + 1)); if (pad < 1) return Float64Array.from(x as any);
  const N = x.length, e = new Float64Array(N + 2 * pad); for (let i = 0; i < pad; i++) { e[i] = 2 * x[0] - x[pad - i]; e[N + pad + i] = 2 * x[N - 1] - x[N - 2 - i]; } for (let i = 0; i < N; i++) e[pad + i] = x[i];
  let g = 1; const zi = sos.map(q => { const r = rest(q).map(v => v * g); g *= gain(q); return r as [number, number]; });
  const f = pass(e, sos, zi.map(z => [z[0] * e[0], z[1] * e[0]])), r = new Float64Array(f.length); for (let i = 0; i < f.length; i++) r[i] = f[f.length - 1 - i];
  const b = pass(r, sos, zi.map(z => [z[0] * r[0], z[1] * r[0]])), out = new Float64Array(N); for (let i = 0; i < N; i++) out[i] = b[b.length - 1 - pad - i];
  return out;
}
// ---------- what a recording holds ----------
export interface Event { at: number; target: boolean }
export interface Recording { id: string; name: string; says: string; fs: number; eeg: Float64Array; eog: Float64Array; truth: Float64Array; events: Event[]; hum: 50 | 60; blinks: number[]; muscle: [number, number][]; seconds: number; has: string[] }
export interface Mix { drift: number; blink: number; muscle: number; heart: number; hum: number; hz: 50 | 60; alpha: number; p300: number }
export const EPOCH = { from: -0.2, to: 0.8 };
/** The answer we are looking for: a late positive wave to the rare sign, and the earlier waves that both signs produce. */
const wave = (ms: number) => (ms > 0 ? -3.2 * Math.exp(-(((ms - 100) / 36) ** 2)) + 2.6 * Math.exp(-(((ms - 190) / 48) ** 2)) : 0);
const p3 = (ms: number, A: number) => A * Math.exp(-(((ms - 350) / 115) ** 2));
const bump = (x: number) => Math.exp(-(x * x)) * (1 + 0.35 * x);
export function record(id: string, name: string, says: string, m: Mix, seed: number, trials = 100): Recording {
  const r = rng(seed), fs = FS, gap = () => 1.1 + r.u() * 0.6, events: Event[] = []; let t = 2;
  const want = Math.round(trials * 0.22); const kind = [...Array(trials - want).fill(false), ...Array(want).fill(true)];
  for (let i = kind.length - 1; i > 0; i--) { const j = Math.floor(r.u() * (i + 1)); [kind[i], kind[j]] = [kind[j], kind[i]]; }
  for (let i = 0; i < trials; i++) { if (i > 0 && kind[i] && kind[i - 1]) { kind[i] = false; kind[(i + 7) % trials] = true; } events.push({ at: t, target: kind[i] }); t += gap(); }
  const N = Math.ceil((t + 2) * fs), eeg = new Float64Array(N), eog = new Float64Array(N), truth = new Float64Array(N);
  // background: pink noise (Paul Kellet's filter) with a rhythm near 10 per second that comes and goes
  let b0 = 0, b1 = 0, b2 = 0; const ph = r.u() * 7, ph2 = r.u() * 7;
  for (let i = 0; i < N; i++) { const w = r.normal(); b0 = 0.99765 * b0 + w * 0.0990460; b1 = 0.96300 * b1 + w * 0.2965164; b2 = 0.57000 * b2 + w * 1.0526913; const pink = (b0 + b1 + b2 + w * 0.1848) * 2.2; const s = i / fs, env = Math.max(0, Math.sin(s * 0.7 + ph) * Math.sin(s * 0.23 + ph2)); truth[i] = pink + m.alpha * env * Math.sin(2 * Math.PI * 10.2 * s + ph); }
  for (const e of events) { const k0 = Math.round(e.at * fs); for (let i = 0; i < Math.round(0.9 * fs); i++) { const ms = i / fs * 1000; if (k0 + i < N) truth[k0 + i] += wave(ms) + (e.target ? p3(ms, m.p300) : 0); } }
  eeg.set(truth);
  // slow drift of the electrode, from sweat and movement
  const dr = [[0.013, r.u() * 7], [0.031, r.u() * 7], [0.07, r.u() * 7], [0.17, r.u() * 7]];
  for (let i = 0; i < N; i++) { let v = 0; for (const [f, p] of dr) v += Math.sin(2 * Math.PI * f * i / fs + p) / (f * 60); eeg[i] += m.drift * v; }
  // blinks: a smooth bump in the eye channel, a smaller one in the brain channel
  const blinks: number[] = []; const when: number[] = []; for (let s = 1 + r.u() * 3; s < t; s += 3.4 + r.u() * 7) when.push(s);
  // people blink more often just after a sign appears, and that part of the blinking does not average away
  for (const e of events) if (r.u() < (e.target ? 0.46 : 0.2)) when.push(e.at + 0.25 + r.u() * 0.55);
  for (const s of when.sort((a, b) => a - b)) { if (s >= t) continue; blinks.push(s); const A = m.blink * (0.75 + r.u() * 0.5), wd = 0.09 + r.u() * 0.05, k0 = Math.round(s * fs);
    for (let i = -Math.round(wd * 4 * fs); i < Math.round(wd * 5 * fs); i++) { const k = k0 + i; if (k < 0 || k >= N) continue; const v = A * bump(i / fs / wd); eog[k] += v; eeg[k] += v * 0.3; } }
  // jaw and neck muscle: short bursts of fast activity
  const muscle: [number, number][] = []; for (let s = 2 + r.u() * 6; s < t - 2; s += 5 + r.u() * 7) { const len = 0.5 + r.u() * 1.4; muscle.push([s, len]); const raw = new Float64Array(Math.round(len * fs) + 1); for (let i = 0; i < raw.length; i++) raw[i] = r.normal(); const hp = both(raw, butter('high', 20, fs, 2)), k0 = Math.round(s * fs);
    for (let i = 0; i < raw.length; i++) { const k = k0 + i, env = Math.sin(Math.PI * i / raw.length); if (k < N) eeg[k] += m.muscle * hp[i] * env; } }
  // the heart, seen through the neck
  const beat = 60 / (58 + r.u() * 14); for (let s = r.u() * beat; s < t; s += beat * (0.96 + r.u() * 0.08)) { const k0 = Math.round(s * fs); for (let i = -4; i < 10; i++) { const k = k0 + i, x = i / fs; if (k >= 0 && k < N) eeg[k] += m.heart * (Math.exp(-((x / 0.008) ** 2)) - 0.45 * Math.exp(-(((x - 0.022) / 0.016) ** 2))); } }
  // the hum of the electricity supply, and a little of its second harmonic
  for (let i = 0; i < N; i++) { const s = i / fs; const v = m.hum * (Math.sin(2 * Math.PI * m.hz * s) + 0.25 * Math.sin(4 * Math.PI * m.hz * s + 1)); eeg[i] += v; eog[i] += v * 0.7; }
  const has = [m.drift > 4 && 'drift', m.blink > 40 && 'blinks', m.muscle > 6 && 'muscle', m.heart > 4 && 'heartbeat', m.hum > 3 && `${m.hz} Hz hum`].filter(Boolean) as string[];
  return { id, name, says, fs, eeg, eog, truth, events, hum: m.hz, blinks, muscle, seconds: t + 2, has };
}
export const CASES: { id: string; name: string; says: string; mix: Mix; seed: number }[] = [
  { id: 'eyes', name: 'A person who blinks a lot', says: 'Sitting still, reading signs on a screen. The eyes are busy and the electrode is drifting.', mix: { drift: 22, blink: 170, muscle: 2, heart: 3, hum: 2, hz: 50, alpha: 9, p300: 7 }, seed: 11 },
  { id: 'jaw', name: 'A tense jaw', says: 'The same task in a noisy room. The person clenches the jaw and the mains hum is strong.', mix: { drift: 8, blink: 60, muscle: 26, heart: 5, hum: 16, hz: 50, alpha: 7, p300: 6.5 }, seed: 23 },
  { id: 'all', name: 'A difficult recording', says: 'Everything at once, and a weaker brain response. This is near the limit of what filtering can save.', mix: { drift: 26, blink: 140, muscle: 18, heart: 9, hum: 12, hz: 60, alpha: 11, p300: 4.5 }, seed: 37 },
];
/** The wave that was put in for the rare signs, without any other brain activity. */
export const putIn = (ms: number, A: number) => ms > 0 ? p3(ms, A) : 0;
export const caseOf = (id: string) => { const c = CASES.find(x => x.id === id) ?? CASES[0]; return record(c.id, c.name, c.says, c.mix, c.seed); };
// ---------- cleaning ----------
export interface Clean { high: number; low: number; hum: boolean; eye: boolean; reject: number; phase: 'zero' | 'causal' }
export const CLEAN0: Clean = { high: 0, low: 0, hum: false, eye: false, reject: 0, phase: 'zero' };
/** Removes the eyes by the usual method: how much of the eye channel appears in the brain channel is measured, then that much is taken away (Gratton, Coles and Donchin 1983). */
export function eyeFactor(eeg: ArrayLike<number>, eog: ArrayLike<number>, fs = FS, hz: 50 | 60 = 50): number {
  const prep = (x: ArrayLike<number>) => both(both(both(x, [notch(hz, 30, fs)]), [notch(hz * 2, 30, fs)]), butter('high', 0.5, fs, 2));
  const a = prep(eeg), b = prep(eog); let v = 0; for (let i = 0; i < b.length; i++) v += b[i] * b[i]; const cut = 2.5 * Math.sqrt(v / b.length);
  let sab = 0, sbb = 0; for (let i = 0; i < a.length; i++) if (Math.abs(b[i]) > cut) { sab += a[i] * b[i]; sbb += b[i] * b[i]; }
  return sbb > 0 ? Math.max(0, Math.min(1, sab / sbb)) : 0;
}
export function apply(rec: Recording, c: Clean): { signal: Float64Array<ArrayBufferLike>; factor: number } {
  let x: Float64Array<ArrayBufferLike> = Float64Array.from(rec.eeg); let factor = 0;
  if (c.eye) { factor = eyeFactor(rec.eeg, rec.eog, rec.fs, rec.hum); for (let i = 0; i < x.length; i++) x[i] -= factor * rec.eog[i]; }
  const run = (sos: Biquad[]) => { x = c.phase === 'zero' ? both(x, sos) : pass(x, sos); };
  if (c.hum) { run([notch(rec.hum, 30, rec.fs)]); run([notch(rec.hum * 2, 30, rec.fs)]); }
  if (c.high > 0) run(butter('high', c.high, rec.fs, 4));
  if (c.low > 0) run(butter('low', c.low, rec.fs, 4));
  return { signal: x, factor };
}
// ---------- averaging over trials ----------
export interface Average { t: Float64Array; target: Float64Array; standard: Float64Array; diff: Float64Array; nTarget: number; nStandard: number; dropped: number }
export function average(x: ArrayLike<number>, rec: Recording, reject = 0): Average {
  const a = Math.round(EPOCH.from * rec.fs), b = Math.round(EPOCH.to * rec.fs), n = b - a, t = new Float64Array(n), base = -a;
  for (let i = 0; i < n; i++) t[i] = (a + i) / rec.fs * 1000;
  const sums = [new Float64Array(n), new Float64Array(n)], count = [0, 0]; let dropped = 0;
  for (const e of rec.events) { const k0 = Math.round(e.at * rec.fs) + a; if (k0 < 0 || k0 + n >= x.length) continue; let m = 0; for (let i = 0; i < base; i++) m += x[k0 + i]; m /= base || 1;
    let lo = Infinity, hi = -Infinity; for (let i = 0; i < n; i++) { const v = x[k0 + i] - m; if (v < lo) lo = v; if (v > hi) hi = v; }
    if (reject > 0 && hi - lo > reject) { dropped++; continue; } const k = e.target ? 1 : 0; count[k]++; for (let i = 0; i < n; i++) sums[k][i] += x[k0 + i] - m; }
  const out = sums.map((s, k) => { const y = new Float64Array(n); if (count[k]) for (let i = 0; i < n; i++) y[i] = s[i] / count[k]; return y; });
  const diff = new Float64Array(n); for (let i = 0; i < n; i++) diff[i] = out[1][i] - out[0][i];
  return { t, target: out[1], standard: out[0], diff, nTarget: count[1], nStandard: count[0], dropped };
}
const windowOf = (a: Average, from: number, to: number) => { const i0 = a.t.findIndex(x => x >= from), i1 = a.t.findIndex(x => x >= to); return [i0, i1 < 0 ? a.t.length : i1] as const; };
export const peak = (a: Average, from = 250, to = 550) => { const [i0, i1] = windowOf(a, from, to); let k = i0; for (let i = i0; i < i1; i++) if (a.diff[i] > a.diff[k]) k = i; return { mv: a.diff[k], ms: a.t[k] }; };
export interface Marks { kept: number; keptPc: number; truePeak: number; trueMs: number; ms: number; invented: number; error: number; rawError: number; shift: number; noise: number; nTarget: number; score: number }
/** Measures the cleaned recording against the signal that was put in, which the person cannot see until they ask. */
export function judge(rec: Recording, cleaned: ArrayLike<number>, reject = 0): Marks {
  const a = average(cleaned, rec, reject), tru = average(rec.truth, rec, 0), raw = average(rec.eeg, rec, 0), p = peak(a), q = peak(tru);
  const [j0, j1] = windowOf(a, 0, 220); let worst = 0; for (let i = j0; i < j1; i++) worst = Math.min(worst, a.diff[i] - tru.diff[i]);
  const rms = (y: Float64Array) => { let s = 0; for (let i = 0; i < y.length; i++) s += (y[i] - tru.diff[i]) ** 2; return Math.sqrt(s / y.length); };
  const sd = (y: Float64Array) => { const [k0, k1] = windowOf(a, -200, 0); let m = 0, v = 0; for (let i = k0; i < k1; i++) m += y[i]; m /= k1 - k0; for (let i = k0; i < k1; i++) v += (y[i] - m) ** 2; return Math.sqrt(v / (k1 - k0 - 1)); };
  // how far the whole wave moved in time: the shift that lines it up best with the real one
  const step = 1000 / rec.fs; let best = 0, top = -Infinity;
  for (let k = -Math.round(120 / step); k <= Math.round(120 / step); k++) { let s = 0; for (let i = Math.max(0, -k); i < Math.min(a.diff.length, a.diff.length - k); i++) s += a.diff[i + k] * tru.diff[i]; if (s > top) { top = s; best = k; } }
  const keptPc = q.mv > 0 ? p.mv / q.mv * 100 : 0, error = rms(a.diff), rawError = rms(raw.diff), invented = -worst;
  const score = Math.max(0, Math.min(100, Math.round(100 - Math.abs(keptPc - 100) * 0.45 - invented * 11 - Math.max(0, error - 0.7) * 17)));
  return { kept: p.mv, keptPc, truePeak: q.mv, trueMs: q.ms, ms: p.ms, invented, error, rawError, shift: best * step, noise: sd(a.diff), nTarget: a.nTarget, score };
}
