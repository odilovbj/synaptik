/** Small seeded generator (mulberry32) so every stochastic run can be repeated from its seed. */
export function rng(seed: number) { let a = seed >>> 0; const u = () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  let z: number | null = null; const normal = () => { if (z !== null) { const v = z; z = null; return v; } const r = Math.sqrt(-2 * Math.log(1 - u())), th = 2 * Math.PI * u(); z = r * Math.sin(th); return r * Math.cos(th); };
  return { u, normal, poisson: (l: number) => { let k = 0, p = 1; const L = Math.exp(-l); do { k++; p *= u(); } while (p > L); return k - 1; } }; }
