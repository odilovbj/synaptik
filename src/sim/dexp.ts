/** Exponential built only from IEEE-754 + - * and a table, so every browser returns the same bits. */
const LN2_HI = 6.93147180369123816490e-01, LN2_LO = 1.90821492927058770002e-10, INV_LN2 = 1.44269504088896338700;
const POW2 = new Float64Array(2100); // 2^(i-1074)
{ let p = 1; for (let i = 1074; i < 2098; i++) { POW2[i] = p; p *= 2; } p = 0.5; for (let i = 1073; i >= 0; i--) { POW2[i] = p; p *= 0.5; } }
const C: number[] = []; { let f = 1; for (let i = 0; i <= 14; i++) { if (i) f *= i; C[i] = 1 / f; } }
export function dexp(x: number): number {
  if (x > 709.7) return Infinity; if (x < -745) return 0; if (x !== x) return NaN;
  const k = Math.floor(x * INV_LN2 + 0.5), r = x - k * LN2_HI - k * LN2_LO;
  let s = C[14]; for (let i = 13; i >= 0; i--) s = s * r + C[i];
  return s * POW2[k + 1074];
}
