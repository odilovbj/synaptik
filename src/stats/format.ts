export const fmt = (v: number) => Math.abs(v) >= 10000 ? v.toLocaleString('en-GB', { maximumFractionDigits: 0 }) : String(Number(v.toPrecision(4)));
