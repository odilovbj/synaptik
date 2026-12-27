import type { Exercise, FigId, Option, Ref } from './types'; import { REFS } from './refs';
const hash = (s: string) => { let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; };
/** The same order on every visit, but the right answer is not always first. */
export const shuffled = <T,>(a: T[], seed: string, key: (x: T) => string) => [...a].sort((x, y) => hash(seed + key(x)) - hash(seed + key(y)));
const choice = (extra: object) => (q: string, right: string, why: string, ...wrong: [string, string][]): Exercise => { const o: Option[] = shuffled([{ t: right }, ...wrong.map(([t, w]) => ({ t, why: w }))], q, x => x.t); return { k: 'choice', q, o, a: o.findIndex(x => x.t === right), why, ...extra }; };
/** One right answer. Every wrong answer carries the misconception behind it. */
export const C = choice({});
/** Say what will happen before you see it. */
export const P = choice({ predict: true });
/** A short case, then a question. */
export const K = (story: string, ...r: Parameters<typeof C>) => ({ ...C(...r), story }) as Exercise;
export const O = (q: string, items: string[], why: string): Exercise => ({ k: 'order', q, items, why });
export const M = (q: string, pairs: [string, string][], why: string): Exercise => ({ k: 'match', q, pairs, why });
export const L = (q: string, fig: FigId, why: string): Exercise => ({ k: 'label', q, fig, why });
export const S = (q: string, must: string[][], model: string): Exercise => ({ k: 'short', q, must, model });
export const N = (q: string, lo: number, hi: number, unit: string, why: string, miss: string): Exercise => ({ k: 'number', q, lo, hi, unit, why, miss });
export const R = (key: keyof typeof REFS, say: string): Ref => ({ ...REFS[key], say });
export const BY = 'Synaptik, drafted with AI help'; export const UPDATED = '2026-12-26';
