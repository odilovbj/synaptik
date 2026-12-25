import { save, useItem } from './store';
export interface Progress { done: Record<string, string>; answers: Record<string, number[]>; solved: Record<string, string>; notes: Record<string, string> } const ZERO: Progress = { done: {}, answers: {}, solved: {}, notes: {} };
export const useProgress = () => { const it = useItem<Progress>('academy-progress'), p = { ...ZERO, ...it?.data }; return [p, (x: Partial<Progress>) => save<Progress>('progress', 'Academy progress', { ...p, ...x }, 'academy-progress')] as const; };
