import { save, useItem } from './store'; import type { Done } from '../learn/exercise';
/** A question that comes back: in which box it is, when it is due, and how it went. */
export interface Card { box: number; due: string; seen: number; miss: number }
export type Goal = 'curious' | 'school' | 'university' | 'compute' | 'research' | 'health' | 'teach';
export interface Learner { level?: 'Beginner' | 'Intermediate' | 'Advanced'; interests?: string[]; goal?: Goal; course?: string; asked?: boolean }
export interface Progress { done: Record<string, string>; answers: Record<string, number[]>; solved: Record<string, string>; notes: Record<string, string>; /** by lesson, then by the number of the question */ tries: Record<string, Record<string, Done>>; cards: Record<string, Card>; saved: string[]; last: { route: string; title: string; at: string }[]; you: Learner; /** days with some work, newest last */ days: string[] }
const ZERO: Progress = { done: {}, answers: {}, solved: {}, notes: {}, tries: {}, cards: {}, saved: [], last: [], you: {}, days: [] };
export const useProgress = () => { const it = useItem<Progress>('academy-progress'), p: Progress = { ...ZERO, ...it?.data }; return [p, (x: Partial<Progress>) => save<Progress>('progress', 'Academy progress', { ...p, ...x }, 'academy-progress')] as const; };
/** Days until a question returns: after 1, 3, 7, 16 and 35 days. A mistake brings it back tomorrow. */
export const GAPS = [1, 3, 7, 16, 35]; const DAY = 86400000;
export function schedule(c: Card | undefined, ok: boolean, now = Date.now()): Card { const box = ok ? Math.min((c?.box ?? -1) + 1, GAPS.length - 1) : 0; return { box, due: new Date(now + GAPS[box] * DAY).toISOString(), seen: (c?.seen ?? 0) + 1, miss: (c?.miss ?? 0) + (ok ? 0 : 1) }; }
export const dueCards = (p: Progress, now = Date.now()) => Object.entries(p.cards).filter(([, c]) => Date.parse(c.due) <= now).sort((a, b) => a[1].due.localeCompare(b[1].due)).map(x => x[0]);
/** Writes one answer: the try, the day, and the finished lesson when every question is right. The first right answer puts the question into review. */
export function answer(p: Progress, lesson: string, i: number, total: number, a: number | string, ok: boolean, now = new Date()): Partial<Progress> { const at = now.toISOString(), l = { ...p.tries[lesson] }, was = l[i], day = at.slice(0, 10), key = `${lesson}:${i}`; l[i] = { a, ok, tries: (was?.tries ?? 0) + 1, at }; const full = Array.from({ length: total }, (_, k) => l[k]?.ok).every(Boolean); return { tries: { ...p.tries, [lesson]: l }, days: p.days.at(-1) === day ? p.days : [...p.days, day].slice(-400), ...(ok && !p.cards[key] ? { cards: { ...p.cards, [key]: { ...schedule(undefined, true, now.getTime()), miss: was ? was.tries : 0 } } } : {}), ...(full && !p.done[lesson] ? { done: { ...p.done, [lesson]: at } } : {}) }; }
/** Days in a row, up to today or yesterday. */
export function streak(days: string[], now = new Date()) { const s = new Set(days); let d = now.getTime(), n = 0; const k = (t: number) => new Date(t).toISOString().slice(0, 10); if (!s.has(k(d))) d -= DAY; while (s.has(k(d))) { n++; d -= DAY; } return n; }
