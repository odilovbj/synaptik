import { useEffect, useRef, useState } from 'react';
import type { Advice } from '../learn/library';
import { useProgress } from '../core/progress';
import { local } from '../core/store';
import './guide.css';

export const openGuide = () => { dispatchEvent(new Event('synaptik-guide')); };
type Way = [string, string, string];
/** What people come here to do, and the page that does it. */
const WANT: Way[] = [
  ['See how the brain is built', 'Turn it, cut it open, and go down to one molecule', 'atlas'],
  ['Learn from the beginning', 'Eighteen paths, no background needed', 'academy'],
  ['Get a learning plan', 'Three short questions about your goal', 'start'],
  ['Experiment with a neuron', 'Change its channels and watch it fire', 'simulator-hh'],
  ['Find and compare papers', 'See what they found, and where they disagree', 'discovery'],
  ['Plan a study or test data', 'Consent, tasks, statistics and notebooks', 'research'],
  ['Look at brain health in Uzbekistan', 'What is measured in each region, and what is missing', 'neuromap'],
  ['Follow one question to its answer', 'Six finished examples that use every laboratory', 'trails'],
];
const WHO: Record<string, { name: string; steps: Way[] }> = {
  curious: { name: 'Just curious', steps: [['Meet a real human neuron', 'Then send a signal through it', 'atlas-neuron'], ['Listen to a cell that fires', 'Turn the sound on and change the current', 'simulator-hh'], ['Test your own attention', 'A real task from psychology, two minutes', 'research-tasks']] },
  student: { name: 'Student', steps: [['Start the first pathway', 'You do something in every lesson', 'academy'], ['Predict, then see', 'Three short experiments with ion channels', 'simulator-experiment'], ['Keep what you find in a trail', 'Your question, your steps, your own words', 'trails']] },
  teacher: { name: 'Teacher', steps: [['Pick a lesson for your class', 'Each one takes 10 to 20 minutes', 'academy-paths'], ['Show it on a big screen', 'Brain, neuron, synapse and channel in 3D', 'atlas-synapse'], ['Run a class experiment', 'Build your own task and share it', 'research-experiments']] },
  researcher: { name: 'Researcher', steps: [['Collect evidence for and against', 'Search papers and note each finding', 'discovery'], ['Check a mechanism in a model', 'Every run can be repeated exactly', 'simulator-hh'], ['Plan the study', 'Sample size, consent, tasks and tests', 'research']] },
  health: { name: 'Doctor or nurse', steps: [['See what is known in your region', 'And how far to trust each number', 'neuromap'], ['Find the gaps', 'Places where new research would help', 'neuromap-gaps'], ['Read the evidence', 'Synaptik does not diagnose or advise on treatment', 'discovery']] },
};
/** Asks one question, and gives a short way in. */
export function Guide({ search }: { search: () => void }) { const d = useRef<HTMLDialogElement>(null), [on, setOn] = useState(false), [who, setWho] = useState<string>(() => local.get('guide.who', '')), [p] = useProgress(), [next, setNext] = useState<Advice | null>(null), started = Object.keys(p.done).length > 0 || Object.keys(p.tries).length > 0; useEffect(() => { if (on && started) void import('../learn/library').then(m => setNext(m.advise(p, 1)[0] ?? null)); }, [on]); useEffect(() => { const f = () => setOn(true); addEventListener('synaptik-guide', f); return () => removeEventListener('synaptik-guide', f); }, []); useEffect(() => { const x = d.current; if (on && x && !x.open) x.showModal(); if (!on && x?.open) x.close(); document.documentElement.classList.toggle('guide-on', on); }, [on]); const shut = () => setOn(false), W = who ? WHO[who] : null;
  const row = ([a, b, to]: Way, i: number) => { const lesson = to === 'academy' && started && next; return <li key={a} style={{ '--i': i } as any}><a href={'#' + (lesson ? 'academy-' + next.lesson.id : to)} onClick={shut}><b>{lesson ? `Continue: ${next.lesson.title}` : a}</b><span>{b}</span></a></li>; };
  return <dialog ref={d} className="guide" aria-labelledby="guide-t" onClose={shut} data-lenis-prevent="">{on && <div className="guide-in"><header><h2 id="guide-t">What do you want to do?</h2><button className="b" onClick={shut}>Close</button></header>
    <div className="iam" role="group" aria-label="I am"><span>I am</span>{Object.entries(WHO).map(([k, w]) => <button key={k} aria-pressed={who === k} onClick={() => { const n = who === k ? '' : k; setWho(n); local.set('guide.who', n); }}>{w.name}</button>)}</div>
    {W ? <ol key={who} className="wants">{W.steps.map(row)}</ol> : <ul className="wants">{WANT.map(row)}</ul>}
    <footer>{W && <button onClick={() => { setWho(''); local.set('guide.who', ''); }}>Show everything</button>}<button onClick={() => { shut(); search(); }}>Search for a word</button><a href="#help" onClick={shut}>Help</a></footer></div>}</dialog>; }
