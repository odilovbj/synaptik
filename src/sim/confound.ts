import { rng } from './random'; import { mean, pairedT, sd } from '../stats/stats'; import { tcdf } from '../stats/special';
/** Pretend experiments with one hidden flaw. All people and all numbers are invented by this file; the sizes of the flaws are ours. */
export type Flaw = 'tired' | 'practice' | 'light' | 'few' | 'peek' | 'none';
export type Question = 'words' | 'music';
export interface Design { question: Question; people: number; trials: number; order: 'fixed' | 'mixed'; rooms: 'two' | 'one'; stop: 'planned' | 'look' }
export const CHEAP: Design = { question: 'music', people: 16, trials: 40, order: 'fixed', rooms: 'two', stop: 'planned' };
/** What is true in the pretend world, in milliseconds. B is slower than A by this much. */
export const TRUE: Record<Question, number> = { words: 60, music: 0 };
export const TIRED = 130, PRACTICE = 170, DIM = 45, FEW = 10, LUX = [300, 40] as const;
export interface Trial { k: number; b: boolean; ms: number }
export interface Person { trials: Trial[]; a: number; b: number; lux: [number, number] }
export interface Run { d: Design; flaw: Flaw; people: Person[]; p: number; diff: number; ci: [number, number]; path: number[]; bites: boolean; seed: number }
/** One person. The same random numbers are used with and without the flaw, so the two pictures differ by the flaw alone. */
function person(r: ReturnType<typeof rng>, d: Design, flaw: Flaw): Person {
  const base = 640 + 80 * r.normal(), own = TRUE[d.question] + 25 * r.normal(), n = d.trials, N = 2 * n, kind = Array.from({ length: N }, (_, i) => i >= n);
  const mix = Array.from({ length: N }, () => r.u()); if (d.order === 'mixed') for (let i = N - 1; i > 0; i--) { const j = Math.floor(mix[i] * (i + 1)); [kind[i], kind[j]] = [kind[j], kind[i]]; }
  const lux: [number, number] = flaw !== 'light' ? [LUX[0], LUX[0]] : d.rooms === 'two' ? [LUX[0], LUX[1]] : [LUX[1], LUX[1]];
  const trials = kind.map((b, k) => { const x = k / (N - 1), e = 75 * r.normal() - 90 * Math.log(1 - r.u()) - 90; let ms = base + (b ? own : 0) + e; if (flaw === 'tired') ms += TIRED * x; if (flaw === 'practice') ms += PRACTICE * Math.exp(-x / 0.3); if (lux[b ? 1 : 0] < 100) ms += DIM; return { k: k + 1, b, ms: Math.max(180, ms) }; });
  return { trials, a: mean(trials.filter(t => !t.b).map(t => t.ms)), b: mean(trials.filter(t => t.b).map(t => t.ms)), lux };
}
/** Does the flaw reach the result, or does the design keep it out? */
export const bites = (d: Design, f: Flaw) => f === 'tired' || f === 'practice' ? d.order === 'fixed' : f === 'light' ? d.rooms === 'two' : f === 'few' ? d.people <= FEW : f === 'peek' ? d.stop === 'look' : false;
export function run(d: Design, flaw: Flaw, seed: number, first: Person[] = []): Run {
  const r = rng(seed), people = [...first], path: number[] = [], start = 5; let s1 = 0, s2 = 0; for (const x of first) { s1 += x.b - x.a; s2 += (x.b - x.a) ** 2; } const quick = () => { const n = people.length, m = s1 / n, v = (s2 - n * m * m) / (n - 1); return 2 * tcdf(-Math.abs(m / Math.sqrt(v / n)), n - 1); };
  while (people.length < d.people) { const x = person(r, d, flaw); people.push(x); s1 += x.b - x.a; s2 += (x.b - x.a) ** 2; if (people.length >= start) { path.push(quick()); if (d.stop === 'look' && path[path.length - 1] < 0.05) break; } }
  const t = pairedT(people.map(x => x.b), people.map(x => x.a)), D = people.map(x => x.b - x.a), m = mean(D), h = t.ci ? (t.ci[1] - t.ci[0]) / 2 : 0; if (!path.length) path.push(t.p);
  return { d, flaw, people, p: t.p, diff: m, ci: [m - h, m + h], path, bites: bites(d, flaw), seed };
}
/** A result lies when it says yes to nothing, no to something, or gives a size whose interval leaves out the true one. */
export const lies = (r: { d: Design; p: number; ci: [number, number] }) => { const real = TRUE[r.d.question]; return real === 0 ? r.p < 0.05 : r.p >= 0.05 || r.ci[0] > real || r.ci[1] < real; };
/** How many of many repeats would lie, and how large the effect looks on average when it is reported. */
export function repeat(d: Design, flaw: Flaw, times = 400, seed = 9000) { let bad = 0; const all: number[] = [], yes: number[] = []; for (let i = 0; i < times; i++) { const r = run(d, flaw, seed + i * 7919); if (lies(r)) bad++; all.push(r.diff); if (r.p < 0.05) yes.push(r.diff); } return { bad: bad / times, mean: mean(all), spread: sd(all), reported: yes.length ? mean(yes) : null }; }
export const FLAWS: { id: Flaw; name: string; clue: 'time' | 'light' | 'people' | 'path'; why: string; cure: string }[] = [
  { id: 'tired', name: 'People got tired', clue: 'time', why: 'Answers became slower and slower during the session. B always came second, so all the tiredness landed on B.', cure: 'Mix A and B in random order, and give breaks.' },
  { id: 'practice', name: 'People got better with practice', clue: 'time', why: 'The first answers were slow, because the task was new. A always came first, so A got all the beginner’s trials.', cure: 'Mix A and B in random order, and start with practice trials that do not count.' },
  { id: 'light', name: 'One room was darker', clue: 'light', why: 'B was tested in a room with a dim screen. A dim picture reaches the brain later, so B looked slower for a reason that has nothing to do with the question.', cure: 'Test both conditions in the same room, with the same screen, and write the brightness down.' },
  { id: 'few', name: 'Too few people', clue: 'people', why: 'With so few people one or two unusual ones decide the result. A real effect is easily missed, and an effect that is found looks larger than it is.', cure: 'Calculate how many people you need before you start.' },
  { id: 'peek', name: 'Someone kept looking and stopped at a good moment', clue: 'path', why: 'The p-value was looked at after every person, and the study stopped as soon as it fell below 0.05. A p-value wanders. Whoever looks often enough catches it on the right side.', cure: 'Decide the number of people before you start, write it down, and look once.' },
];
/** The flaw that a new study gets. It depends on the seed alone, so it can be fixed before anybody takes part. */
export const draw = (d: Design, seed: number): Flaw => { const could = FLAWS.filter(f => f.id === 'few' ? d.people <= FEW : f.id === 'peek' ? d.stop === 'look' : d.people > FEW && d.stop === 'planned').map(f => f.id); return could[Math.floor(rng(seed).u() * could.length)]; };
/** Draws a flaw at random and looks for a run in which it does what it usually does. A design that keeps the flaw out gets an honest run. */
export function mystery(d: Design, seed: number, first: Person[] = []): Run {
  const flaw = draw(d, seed), bad = bites(d, flaw);
  let x = run(d, flaw, seed, first); for (let i = 1; i < 200 && lies(x) !== bad; i++) x = run(d, flaw, seed + i * 104729, first); return x;
}
/** Can a careful look at the data show it? Used by the tests, and by the page to say what each view shows. */
export const bins = (r: Run, parts = 10) => { const N = r.d.trials * 2, g = Array.from({ length: parts }, () => ({ a: [] as number[], b: [] as number[] })); for (const p of r.people) for (const t of p.trials) g[Math.min(parts - 1, Math.floor((t.k - 1) / N * parts))][t.b ? 'b' : 'a'].push(t.ms); return g.map((q, i) => ({ at: (i + 0.5) / parts * N, a: q.a.length ? mean(q.a) : null, b: q.b.length ? mean(q.b) : null, all: mean([...q.a, ...q.b]) })); };
/** The person who sits at this computer, added to the pretend people. */
export const guest = (t: Trial[], lux: [number, number]): Person => ({ trials: t, a: mean(t.filter(x => !x.b).map(x => x.ms)), b: mean(t.filter(x => x.b).map(x => x.ms)), lux });
