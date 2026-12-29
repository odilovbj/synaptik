import { mean, type TestResult } from './stats'; import { chi2sf, fsf, normcdf, tcdf, tinv } from './special';
/** Solves (X'X) b = X'y by Gaussian elimination with partial pivoting, and returns the inverse too. */
export function solve(A: number[][], b: number[]): { x: number[]; inv: number[][] } | null { const n = A.length, M = A.map((r, i) => [...r, ...Array.from({ length: n }, (_, j) => (i === j ? 1 : 0)), b[i]]);
  for (let c = 0; c < n; c++) { let p = c; for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r; if (Math.abs(M[p][c]) < 1e-12) return null; [M[c], M[p]] = [M[p], M[c]]; const d = M[c][c]; for (let j = c; j <= 2 * n; j++) M[c][j] /= d; for (let r = 0; r < n; r++) if (r !== c && M[r][c] !== 0) { const f = M[r][c]; for (let j = c; j <= 2 * n; j++) M[r][j] -= f * M[c][j]; } }
  return { x: M.map(r => r[2 * n]), inv: M.map(r => r.slice(n, 2 * n)) }; }
export interface Term { name: string; b: number; se: number; t: number; p: number; ci: [number, number] }
export interface Fit { terms: Term[]; n: number; r2: number; adj: number; f: number; fp: number; df: [number, number]; sigma: number; fitted: number[]; residuals: number[]; vif: number[]; warn: string[] }
/** Least squares with several predictors. X holds one array of values for each predictor; a constant term is added. */
export function multiple(y: number[], X: number[][], names: string[]): Fit | null { const n = y.length, k = X.length, C = [Array<number>(n).fill(1), ...X]; if (n <= k + 1) return null;
  const A = C.map(a => C.map(b => a.reduce((s, v, i) => s + v * b[i], 0))), rhs = C.map(a => a.reduce((s, v, i) => s + v * y[i], 0)), got = solve(A, rhs); if (!got) return null;
  const b = got.x, fitted = y.map((_, i) => C.reduce((s, c, j) => s + b[j] * c[i], 0)), res = y.map((v, i) => v - fitted[i]);
  const my = mean(y), sst = y.reduce((s, v) => s + (v - my) ** 2, 0), sse = res.reduce((s, v) => s + v * v, 0), df = n - k - 1, s2 = sse / df, r2 = sst > 0 ? 1 - sse / sst : 0, adj = 1 - (1 - r2) * (n - 1) / df, f = k > 0 && sse > 0 ? ((sst - sse) / k) / s2 : 0;
  const terms: Term[] = b.map((v, j) => { const se = Math.sqrt(Math.max(0, s2 * got.inv[j][j])), t = se > 0 ? v / se : 0, h = tinv(0.975, df) * se; return { name: j === 0 ? 'Constant' : names[j - 1], b: v, se, t, p: 2 * (1 - tcdf(Math.abs(t), df)), ci: [v - h, v + h] as [number, number] }; });
  const vif = X.map((x, j) => { const others = X.filter((_, q) => q !== j); if (!others.length) return 1; const fit = multiple(x, others, others.map((_, q) => 'x' + q)); return fit && fit.r2 < 0.999999 ? 1 / (1 - fit.r2) : 1000; });
  const warn: string[] = []; if (n < 10 * (k + 1)) warn.push(`Only ${n} rows for ${k} predictor${k === 1 ? '' : 's'}. A rule of thumb asks for at least ten rows per predictor; with fewer, the numbers below move a lot when one row changes.`);
  vif.forEach((v, j) => { if (v > 5) warn.push(`${names[j]} is largely explained by the other predictors (variance inflation ${v.toFixed(1)}). Their separate effects cannot be told apart.`); });
  const by = fitted.map((v, i) => [v, res[i]]).sort((a, b) => a[0] - b[0]).map(x => x[1]), half = by.slice(0, Math.floor(n / 2)).reduce((s, v) => s + v * v, 0) / Math.max(1, Math.floor(n / 2)), rest = by.slice(Math.floor(n / 2)).reduce((s, v) => s + v * v, 0) / Math.max(1, n - Math.floor(n / 2));
  if (half > 0 && rest > 0 && (rest / half > 4 || half / rest > 4)) warn.push('The size of the errors changes across the data. A straight-line fit assumes it does not, so treat the p-values with care.');
  return { terms, n, r2, adj, f, fp: fsf(f, k, df), df: [k, df], sigma: Math.sqrt(s2), fitted, residuals: res, vif, warn }; }
export interface Odds { name: string; b: number; se: number; z: number; p: number; or: number; ci: [number, number] }
export interface LogitFit { terms: Odds[]; n: number; ones: number; iterations: number; converged: boolean; separated: boolean; ll: number; ll0: number; r2: number; lrp: number; accuracy: number; auc: number; fitted: number[]; warn: string[] }
/** Logistic regression by iteratively reweighted least squares. y must hold only 0 and 1. */
export function logistic(y: number[], X: number[][], names: string[]): LogitFit | null { const n = y.length, k = X.length, C = [Array<number>(n).fill(1), ...X]; if (n <= k + 1) return null; const ones = y.reduce((s, v) => s + v, 0); if (ones === 0 || ones === n) return null;
  let b = Array<number>(k + 1).fill(0), it = 0, ok = false, inv: number[][] = [];
  for (; it < 60; it++) { const eta = y.map((_, i) => C.reduce((s, c, j) => s + b[j] * c[i], 0)), mu = eta.map(e => 1 / (1 + Math.exp(-Math.max(-30, Math.min(30, e))))), w = mu.map(m => Math.max(m * (1 - m), 1e-8));
    const A = C.map(a => C.map(q => a.reduce((s, v, i) => s + v * q[i] * w[i], 0))), g = C.map(a => a.reduce((s, v, i) => s + v * (y[i] - mu[i]), 0)), got = solve(A, g); if (!got) return null; inv = got.inv;
    const step = got.x, size = Math.max(...step.map(Math.abs)); b = b.map((v, j) => v + (size > 4 ? step[j] * 4 / size : step[j])); if (size < 1e-8) { ok = true; it++; break; } }
  const p = y.map((_, i) => 1 / (1 + Math.exp(-Math.max(-30, Math.min(30, C.reduce((s, c, j) => s + b[j] * c[i], 0)))))), ll = y.reduce((s, v, i) => s + (v ? Math.log(Math.max(1e-12, p[i])) : Math.log(Math.max(1e-12, 1 - p[i]))), 0);
  const q = ones / n, ll0 = ones * Math.log(q) + (n - ones) * Math.log(1 - q), lr = 2 * (ll - ll0);
  const terms: Odds[] = b.map((v, j) => { const se = Math.sqrt(Math.max(0, inv[j][j])), z = se > 0 ? v / se : 0; return { name: j === 0 ? 'Constant' : names[j - 1], b: v, se, z, p: 2 * (1 - normcdf(Math.abs(z))), or: Math.exp(v), ci: [Math.exp(v - 1.96 * se), Math.exp(v + 1.96 * se)] as [number, number] }; });
  const pos = p.filter((_, i) => y[i] === 1), neg = p.filter((_, i) => y[i] === 0); let win = 0; for (const a of pos) for (const c of neg) win += a > c ? 1 : a === c ? 0.5 : 0;
  const warn: string[] = []; const separated = terms.some(t => Math.abs(t.b) > 12 || t.se > 25);
  if (separated) warn.push('At least one predictor separates the two groups almost perfectly, so its size and p-value cannot be trusted. With a small sample this happens by chance.');
  if (!ok) warn.push('The fit did not settle. Treat every number here as unreliable.');
  if (Math.min(ones, n - ones) < 10 * k) warn.push(`The smaller group has ${Math.min(ones, n - ones)} rows. A rule of thumb asks for at least ten in the smaller group per predictor.`);
  return { terms, n, ones, iterations: it, converged: ok, separated, ll, ll0, r2: ll0 !== 0 ? 1 - ll / ll0 : 0, lrp: chi2sf(lr, k), accuracy: p.filter((v, i) => (v >= 0.5 ? 1 : 0) === y[i]).length / n, auc: pos.length && neg.length ? win / (pos.length * neg.length) : 0.5, fitted: p, warn }; }
export const asTest = (f: Fit, name: string): TestResult => ({ name, stat: [['F', f.f], ['df1', f.df[0]], ['df2', f.df[1]]], p: f.fp, effect: `R² ${f.r2.toFixed(3)}; the predictors together explain ${(f.r2 * 100).toFixed(1)}% of the variation` });
