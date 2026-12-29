export type LinkType = 'exact' | 'evidence' | 'analogy' | 'context';
export type StepKind = 'question' | 'structure' | 'simulation' | 'paper' | 'dataset' | 'population' | 'lesson' | 'analysis' | 'prediction' | 'interpretation' | 'note';
export type Author = 'person' | 'source' | 'ai';
export interface Source { id: string; citation: string; doi?: string; url?: string; licence?: string; read: 'full text' | 'abstract' | 'record' | 'data page' | 'not read' }
export interface Step { id: string; kind: StepKind; title: string; text: string; by: Author; go?: string; run?: string; sources?: string[] }
export interface Link { id: string; from: string; to: string; type: LinkType; says: string; limits: string; sources: string[]; review: 'draft' | 'checked' | 'disputed' }
export interface Run { id: string; model: string; params: Record<string, number | string>; hash: string; solver: string; summary: string; at: string; numbers?: number[] }
export interface Version { at: string; note: string; steps: Step[]; links: Link[] }
export interface Trail { format: 'synaptik-trail'; version: 1; id: string; title: string; question: string; steps: Step[]; links: Link[]; runs: Run[]; sources: Source[]; rule: string; versions: Version[]; created: string; updated: string; notices: string[]; copiedFrom?: string; archived?: boolean }
export type ItemKind = 'trail' | 'simulation' | 'dataset' | 'project' | 'notebook' | 'reference' | 'session' | 'annotation' | 'progress' | 'settings' | 'notice' | 'portfolio' | 'research' | 'experiment' | 'chat' | 'hypothesis' | 'repro' | 'analysis';
export interface Item<T = unknown> { id: string; kind: ItemKind; title: string; updated: string; data: T }
export interface Paper { id: string; pmid?: string; doi?: string; title: string; authors: string; journal: string; year: number | null; abstract: string; source: string; type?: string; open?: boolean; cited?: number }
export const LINK: Record<LinkType, { name: string; means: string; colour: string; dash: string }> = {
  exact: { name: 'Exact', means: 'The same thing in both places', colour: 'var(--measured)', dash: '' }, evidence: { name: 'Evidence', means: 'A cited study supports this step', colour: 'var(--good)', dash: '' },
  analogy: { name: 'Analogy', means: 'A similar idea, not the same mechanism', colour: 'var(--simulated)', dash: '6 4' }, context: { name: 'Context', means: 'Background; no causal claim', colour: 'var(--quiet)', dash: '2 4' } };
export const KIND: Record<StepKind, { name: string; colour: string }> = { question: { name: 'Question', colour: 'var(--text)' }, structure: { name: 'Structure', colour: 'var(--tissue)' }, simulation: { name: 'Simulation', colour: 'var(--simulated)' }, paper: { name: 'Paper', colour: 'var(--good)' }, dataset: { name: 'Dataset', colour: 'var(--measured)' }, population: { name: 'Population data', colour: 'var(--modelled)' }, lesson: { name: 'Lesson', colour: 'var(--caution)' }, analysis: { name: 'Analysis', colour: 'var(--measured)' }, prediction: { name: 'Prediction', colour: 'var(--caution)' }, interpretation: { name: 'My interpretation', colour: 'var(--caution)' }, note: { name: 'Note', colour: 'var(--quiet)' } };
