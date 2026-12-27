import { dexp } from './dexp';
/** Three further models: a simple neuron that adapts, a mammalian neuron with a slow potassium current, and two populations. */

// ---------- Adaptive exponential integrate-and-fire (Brette and Gerstner 2005). pF, nS, mV, ms, nA ----------
export interface AdExParams { C: number; gL: number; EL: number; VT: number; D: number; a: number; b: number; tauw: number; Vr: number; I: number }
export const ADEX_DEFAULT: AdExParams = { C: 281, gL: 30, EL: -70.6, VT: -50.4, D: 2, a: 4, b: 0.0805, tauw: 144, Vr: -70.6, I: 1 };
export interface AdExResult { t: Float64Array; V: Float64Array; w: Float64Array; spikes: number[]; first: number | null; last: number | null }
/** Fourth-order Runge-Kutta. When the voltage passes the cut, the spike time is found inside the step and the rest of the step starts from the reset. */
export function runAdEx(p: AdExParams, T = 500, on = 20, off = 460): AdExResult {
  const dt = 0.02, every = 10, N = Math.round(T / dt), cut = p.VT + 5 * p.D, M = Math.floor(N / every) + 1, t = new Float64Array(M), Vs = new Float64Array(M), ws = new Float64Array(M), spikes: number[] = [];
  const fv = (V: number, w: number, I: number) => (p.gL * (p.EL - V) + p.gL * p.D * dexp(Math.min((V - p.VT) / p.D, 30)) + I - w) / p.C, fw = (V: number, w: number) => (p.a * (V - p.EL) - w) / p.tauw;
  const step = (V: number, w: number, h: number, I: number): [number, number] => { const a = fv(V, w, I), A = fw(V, w), b = fv(V + h / 2 * a, w + h / 2 * A, I), B = fw(V + h / 2 * a, w + h / 2 * A), c = fv(V + h / 2 * b, w + h / 2 * B, I), C = fw(V + h / 2 * b, w + h / 2 * B), d = fv(V + h * c, w + h * C, I), D = fw(V + h * c, w + h * C); return [V + h / 6 * (a + 2 * b + 2 * c + d), w + h / 6 * (A + 2 * B + 2 * C + D)]; };
  let V = p.EL, w = 0, hit = false; Vs[0] = V;
  for (let i = 0; i < N; i++) { const I = i * dt >= on - 1e-9 && i * dt < off - 1e-9 ? p.I * 1000 : 0; let h = dt; for (let g = 0; g < 8 && h > 1e-9; g++) { const [V1, w1] = step(V, w, h, I); if (V1 < cut) { V = V1; w = w1; break; } const f = (cut - V) / (V1 - V), s = h * Math.min(1, Math.max(0, f)); spikes.push(i * dt + dt - h + s); w = w + (w1 - w) * f + p.b * 1000; V = p.Vr; h -= s; hit = true; } if ((i + 1) % every === 0) { const j = (i + 1) / every; t[j] = (i + 1) * dt; Vs[j] = hit ? 20 : V; ws[j] = w / 1000; hit = false; } }
  const d = spikes.slice(1).map((x, i) => x - spikes[i]); return { t, V: Vs, w: ws, spikes, first: d.length ? 1000 / d[0] : null, last: d.length ? 1000 / d[d.length - 1] : null }; }
export const describeAdEx = (r: AdExResult) => !r.spikes.length ? 'No spike' : r.first === null ? 'One spike' : Math.abs(r.first - r.last!) / r.first < 0.05 ? `Steady firing at ${r.last!.toFixed(0)} spikes per second` : `Starts at ${r.first.toFixed(0)} and slows to ${r.last!.toFixed(0)} spikes per second`;

// ---------- Regular-spiking cortical neuron with the M-current (Pospischil and others 2008). mS/cm2, mV, ms, uA/cm2 ----------
export interface CortexParams { gNa: number; gKd: number; gM: number; gL: number; EL: number; VT: number; taumax: number; I: number }
export const CORTEX_DEFAULT: CortexParams = { gNa: 56, gKd: 6, gM: 0.075, gL: 0.0205, EL: -70.3, VT: -56.2, taumax: 608, I: 1 };
export interface CortexResult { t: Float64Array; V: Float64Array; p: Float64Array; IM: Float64Array; spikes: number[]; first: number | null; last: number | null; rest: number }
const lin = (x: number, y: number) => { const q = x / y; return Math.abs(q) < 1e-7 ? y * (1 - q / 2) : x / (dexp(q) - 1); };
export function runCortex(p: CortexParams, T = 700, on = 50, off = 650): CortexResult {
  const dt = 0.025, every = 10, ENa = 50, EK = -90, y = new Float64Array(5), k = new Float64Array(5), a = new Float64Array(5), s = new Float64Array(5);
  const f = (u: Float64Array, I: number) => { const V = u[0], v = V - p.VT, am = 0.32 * lin(-(v - 13), 4), bm = 0.28 * lin(v - 40, 5), ah = 0.128 * dexp(-(v - 17) / 18), bh = 4 / (1 + dexp(-(v - 40) / 5)), an = 0.032 * lin(-(v - 15), 5), bn = 0.5 * dexp(-(v - 10) / 40), m = u[1], h = u[2], n = u[3];
    k[0] = I - p.gL * (V - p.EL) - p.gNa * m * m * m * h * (V - ENa) - p.gKd * n * n * n * n * (V - EK) - p.gM * u[4] * (V - EK); k[1] = am * (1 - m) - bm * m; k[2] = ah * (1 - h) - bh * h; k[3] = an * (1 - n) - bn * n; k[4] = (1 / (1 + dexp(-(V + 35) / 10)) - u[4]) * (3.3 * dexp((V + 35) / 20) + dexp(-(V + 35) / 20)) / p.taumax; };
  const step = (I: number) => { f(y, I); for (let i = 0; i < 5; i++) { s[i] = k[i]; a[i] = y[i] + dt / 2 * k[i]; } f(a, I); for (let i = 0; i < 5; i++) { s[i] += 2 * k[i]; a[i] = y[i] + dt / 2 * k[i]; } f(a, I); for (let i = 0; i < 5; i++) { s[i] += 2 * k[i]; a[i] = y[i] + dt * k[i]; } f(a, I); for (let i = 0; i < 5; i++) y[i] += dt / 6 * (s[i] + k[i]); };
  y[0] = p.EL; y[1] = 0; y[2] = 1; y[3] = 0; y[4] = 1 / (1 + dexp(-(p.EL + 35) / 10)); for (let i = 0; i < 400 / dt; i++) step(0);
  const rest = y[0], N = Math.round(T / dt), M = Math.floor(N / every) + 1, t = new Float64Array(M), V = new Float64Array(M), q = new Float64Array(M), IM = new Float64Array(M), spikes: number[] = [], rec = (j: number, x: number) => { t[j] = x; V[j] = y[0]; q[j] = y[4]; IM[j] = p.gM * y[4] * (y[0] - EK); }; rec(0, 0);
  for (let i = 0; i < N; i++) { const v0 = y[0]; step(i * dt >= on - 1e-9 && i * dt < off - 1e-9 ? p.I : 0); if (v0 < 0 && y[0] >= 0) spikes.push((i - v0 / (y[0] - v0)) * dt); if ((i + 1) % every === 0) rec((i + 1) / every, (i + 1) * dt); }
  const d = spikes.slice(1).map((x, i) => x - spikes[i]); return { t, V, p: q, IM, spikes, rest, first: d.length ? 1000 / d[0] : null, last: d.length ? 1000 / d[d.length - 1] : null }; }

// ---------- Two populations (Wilson and Cowan 1972) ----------
export interface WCParams { wee: number; wei: number; wie: number; wii: number; P: number; Q: number; tauE: number; tauI: number }
export const WC_DEFAULT: WCParams = { wee: 16, wei: 12, wie: 15, wii: 3, P: 1.25, Q: 0, tauE: 10, tauI: 10 };
export interface WCResult { t: Float64Array; E: Float64Array; I: Float64Array; hz: number | null; amp: number }
const S = (x: number, a: number, th: number) => 1 / (1 + dexp(-a * (x - th))) - 1 / (1 + dexp(a * th));
export const wcSlopes = (p: WCParams, E: number, I: number): [number, number] => [(-E + (1 - E) * S(p.wee * E - p.wei * I + p.P, 1.3, 4)) / p.tauE, (-I + (1 - I) * S(p.wie * E - p.wii * I + p.Q, 2, 3.7)) / p.tauI];
export function runWC(p: WCParams, T = 600): WCResult { const dt = 0.05, every = 10, N = Math.round(T / dt), M = Math.floor(N / every) + 1, t = new Float64Array(M), E = new Float64Array(M), I = new Float64Array(M); let e = 0.1, i = 0.05; E[0] = e; I[0] = i; for (let k = 0; k < N; k++) { const [a, A] = wcSlopes(p, e, i), [b, B] = wcSlopes(p, e + dt / 2 * a, i + dt / 2 * A), [c, C] = wcSlopes(p, e + dt / 2 * b, i + dt / 2 * B), [d, D] = wcSlopes(p, e + dt * c, i + dt * C); e += dt / 6 * (a + 2 * b + 2 * c + d); i += dt / 6 * (A + 2 * B + 2 * C + D); if ((k + 1) % every === 0) { const j = (k + 1) / every; t[j] = (k + 1) * dt; E[j] = e; I[j] = i; } }
  const h = E.subarray(M >> 1), hi = Math.max(...h), lo = Math.min(...h), mid = (hi + lo) / 2, up: number[] = []; for (let k = 1; k < h.length; k++) if (h[k - 1] < mid && h[k] >= mid) up.push((k - 1 + (mid - h[k - 1]) / (h[k] - h[k - 1])) * dt * every); return { t, E, I, amp: hi - lo, hz: hi - lo > 0.02 && up.length > 2 ? 1000 * (up.length - 1) / (up[up.length - 1] - up[0]) : null }; }
export const describeWC = (r: WCResult) => r.hz ? `A rhythm of ${r.hz.toFixed(0)} per second` : `No rhythm. The excitatory cells settle at ${(r.E[r.E.length - 1] * 100).toFixed(0)}% of their maximum`;
