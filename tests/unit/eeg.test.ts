import { describe, expect, it } from 'vitest'; import ref from '../fixtures/eeg.json'; import { CASES, FS, apply, average, both, butter, caseOf, judge, notch, pass, peak, record } from '../../src/sim/eeg';
const near = (a: ArrayLike<number>, b: number[], tol: number, what: string) => { let worst = 0, at = -1; for (let i = 0; i < b.length; i++) { const d = Math.abs(a[i] - b[i]); if (d > worst) { worst = d; at = i; } } expect(worst, `${what}: largest difference ${worst.toExponential(2)} at sample ${at}`).toBeLessThan(tol); };
describe('filters against SciPy', () => {
  it.each(ref.cases.map(c => [`${c.kind} ${c.fc} Hz, order ${c.order}`, c] as const))('%s', (_, c) => {
    const sos = butter(c.kind as 'low' | 'high', c.fc, ref.fs, c.order);
    let mine = 1, theirs = 1; sos.forEach((q, i) => { const s = c.sos[i]; near([q.b1 / q.b0, q.b2 / q.b0, q.a1, q.a2], [s[1] / s[0], s[2] / s[0], s[4], s[5]], 1e-9, 'shape of section ' + i); mine *= q.b0; theirs *= s[0]; });
    expect(Math.abs(mine / theirs - 1), 'total gain').toBeLessThan(1e-9);
    near(pass(ref.x, sos), c.causal, 1e-6, 'one pass'); near(both(ref.x, sos), c.zero, 1e-6, 'forwards and backwards'); });
  it('a notch at 50 Hz', () => { const q = notch(ref.notch.f0, ref.notch.Q, ref.fs); near([q.b0, q.b1, q.b2, 1, q.a1, q.a2], ref.notch.sos[0], 1e-9, 'coefficients of the notch'); near(pass(ref.x, [q]), ref.notch.causal, 1e-6, 'one pass'); near(both(ref.x, [q]), ref.notch.zero, 1e-6, 'forwards and backwards'); });
  it('leaves what it should leave: a 10 Hz wave passes a 1 Hz high-pass, a 50 Hz wave does not pass a 30 Hz low-pass', () => {
    const t = Array.from({ length: 2000 }, (_, i) => i / FS), ten = t.map(s => Math.sin(2 * Math.PI * 10 * s)), fifty = t.map(s => Math.sin(2 * Math.PI * 50 * s)), amp = (y: ArrayLike<number>) => { let m = 0; for (let i = 400; i < 1600; i++) m = Math.max(m, Math.abs(y[i])); return m; };
    expect(amp(both(ten, butter('high', 1)))).toBeGreaterThan(0.99); expect(amp(both(fifty, butter('low', 30)))).toBeLessThan(0.02); expect(amp(both(fifty, [notch(50)]))).toBeLessThan(0.05); expect(amp(both(ten, [notch(50)]))).toBeGreaterThan(0.98); });
});
describe('the pretend recording', () => {
  it('holds the signal that was put in, and the answer can be found when nothing is in the way', () => { const r = record('t', 't', 't', { drift: 0, blink: 0, muscle: 0, heart: 0, hum: 0, hz: 50, alpha: 8, p300: 7 }, 5); const m = judge(r, r.eeg); expect(m.truePeak).toBeGreaterThan(5); expect(m.truePeak).toBeLessThan(13); expect(Math.abs(m.trueMs - 350)).toBeLessThan(70); expect(m.keptPc).toBeGreaterThan(99.9); expect(m.invented).toBeLessThan(0.01); expect(m.error).toBeLessThan(1e-9); expect(m.score).toBe(100); });
  it.each(CASES.map(c => [c.id] as const))('%s: cleaning it well comes closer to the real answer than doing nothing', id => {
    const r = caseOf(id), raw = judge(r, r.eeg), good = judge(r, apply(r, { high: 0.1, low: 30, hum: true, eye: true, reject: 120, phase: 'zero' }).signal, 120);
    expect(raw.error).toBeGreaterThan(1.5); expect(good.error).toBeLessThan(raw.error * 0.75); expect(good.score).toBeGreaterThan(raw.score + 20); expect(good.keptPc).toBeGreaterThan(70); expect(good.keptPc).toBeLessThan(130); });
  it('a high-pass that is too strong shrinks the answer and invents a dip that was never there (Tanner, Morgan-Short and Luck 2015)', () => {
    const r = caseOf('eyes'), base = { low: 30, hum: true, eye: true, reject: 0, phase: 'zero' } as const, soft = judge(r, apply(r, { ...base, high: 0.1 }).signal), hard = judge(r, apply(r, { ...base, high: 2 }).signal);
    expect(hard.keptPc).toBeLessThan(soft.keptPc - 40); expect(hard.invented).toBeGreaterThan(soft.invented + 2); expect(hard.error).toBeGreaterThan(soft.error); });
  it('a filter that cannot see the future shifts the whole answer later; the two-way filter leaves it where it was', () => {
    for (const id of ['eyes', 'all']) { const r = caseOf(id), base = { high: 0.1, low: 12, hum: true, eye: true, reject: 0 } as const, z = judge(r, apply(r, { ...base, phase: 'zero' }).signal), c = judge(r, apply(r, { ...base, phase: 'causal' }).signal); expect(Math.abs(z.shift)).toBeLessThan(10); expect(c.shift).toBeGreaterThan(25); } });
  it('taking the eye channel away finds the right amount to subtract and removes most of the blinks', () => {
    const r = caseOf('eyes'), a = apply(r, { high: 0, low: 0, hum: false, eye: false, reject: 0, phase: 'zero' }), b = apply(r, { high: 0, low: 0, hum: false, eye: true, reject: 0, phase: 'zero' });
    /** How large a blink still looks: the recording averaged around every blink. */
    const atBlinks = (x: ArrayLike<number>) => { const n = Math.round(0.6 * r.fs), m = new Float64Array(n); let k = 0; for (const t of r.blinks) { const o = Math.round((t - 0.3) * r.fs); if (o < 0 || o + n >= x.length) continue; k++; for (let i = 0; i < n; i++) m[i] += x[o + i] - x[o]; } return (Math.max(...m) - Math.min(...m)) / Math.max(1, k); };
    expect(Math.abs(b.factor - 0.3)).toBeLessThan(0.06); expect(atBlinks(b.signal)).toBeLessThan(atBlinks(a.signal) * 0.3); expect(judge(r, b.signal).score).toBeGreaterThan(judge(r, a.signal).score + 30); });
  it('throwing away noisy trials leaves fewer, cleaner trials', () => { const r = caseOf('all'), a = average(r.eeg, r, 0), b = average(r.eeg, r, 75); expect(b.dropped).toBeGreaterThan(3); expect(b.nTarget).toBeLessThan(a.nTarget); expect(b.nTarget + b.nStandard + b.dropped).toBe(a.nTarget + a.nStandard); });
  it('some blinks follow the signs, so they do not average away', () => { const r = caseOf('eyes'); let near = 0; for (const b of r.blinks) if (r.events.some(e => b - e.at > 0.2 && b - e.at < 0.85)) near++; expect(near / r.blinks.length).toBeGreaterThan(0.3); });
});
