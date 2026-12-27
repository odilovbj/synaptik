/** The shape of every lesson. Lessons written on a server use the same shape, so one page shows both. */
export type Level = 'Beginner' | 'Intermediate' | 'Advanced';
export const LEVELS: Level[] = ['Beginner', 'Intermediate', 'Advanced'];
export type FigId = 'neuron' | 'synapse' | 'spike' | 'membrane' | 'loops' | 'ltp' | 'tube';
export type Embed =
  | { t: 'brain'; parts: string[]; say: string } | { t: 'fig'; id: FigId; say: string } | { t: 'link'; to: string; name: string; say: string }
  | { t: 'hh' | 'synapse' | 'stdp' | 'memory' | 'map' | 'samples' | 'nernst' | 'lif' | 'sum' | 'dose' | 'drift' | 'ci' };
export interface Part { h: string; p: string[]; /** an everyday picture, shown first to beginners */ everyday?: string; /** more mechanism, for intermediate and advanced */ deeper?: string[]; /** mathematics, methods and open questions, for advanced */ expert?: string[]; e?: Embed }
export interface Option { t: string; /** for a wrong answer: the misconception behind it */ why?: string }
export type Exercise =
  | { k: 'choice'; q: string; o: Option[]; a: number; why: string; story?: string; predict?: boolean }
  | { k: 'order'; q: string; items: string[]; why: string }
  | { k: 'match'; q: string; pairs: [string, string][]; why: string }
  | { k: 'label'; q: string; fig: FigId; why: string }
  | { k: 'short'; q: string; must: string[][]; model: string; why?: string }
  | { k: 'number'; q: string; lo: number; hi: number; unit: string; why: string; miss: string };
export interface Ref { c: string; doi?: string; url?: string; say: string }
export interface Lesson {
  id: string; title: string; subject: string; level: Level; mins: number; intro: string; why: string; objectives: string[]; needs: string[]; parts: Part[]; steps?: { title: string; items: string[] };
  terms: [string, string][]; use: string[]; myths: [string, string][]; checks: Exercise[]; summary: string[]; read: Ref[]; links: [string, string][]; by: string; updated: string; reviewed?: { by: string; at: string } | null;
}
export interface Course { id: string; title: string; about: string; level: Level; objectives: string[]; needs: string[]; modules: { title: string; lessons: string[] }[]; by?: string; reviewed?: { by: string; at: string } | null }
