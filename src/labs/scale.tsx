import type { Stage } from '../ui/brain';
import { go } from '../core/router';

/** The four steps of the Atlas, on one ruler. Each step to the right is ten times smaller. */
export const LEVELS = [{ id: 'brain', name: 'Whole brain', size: 'about 17 cm', e: -0.77 }, { id: 'neuron', name: 'One neuron', size: 'about 1 mm', e: -3 }, { id: 'synapse', name: 'One synapse', size: 'about 1 µm', e: -6 }, { id: 'channel', name: 'One channel', size: 'about 10 nm', e: -8 }];
const X = (e: number) => (0.15 - e) / 8.65 * 100, DEC: [number, string][] = [[-1, '10 cm'], [-2, '1 cm'], [-3, '1 mm'], [-4, '100 µm'], [-5, '10 µm'], [-6, '1 µm'], [-7, '100 nm'], [-8, '10 nm']];
export function Levels({ at }: { at: string }) {
  const i = LEVELS.findIndex(l => l.id === at), pick = (k: number) => { document.documentElement.dataset.dive = k > i ? 'in' : 'out'; const l = LEVELS[k].id; go(l === 'brain' ? 'atlas' : 'atlas-' + l); };
  return <div className="levels" role="tablist" aria-label="Scale" onKeyDown={e => { const k = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : -1; if (k >= 0 && k < 4) { e.preventDefault(); pick(k); (e.currentTarget.querySelectorAll('[role=tab]')[k] as HTMLElement).focus(); } }}>
    <div className="ruler" aria-hidden="true">{DEC.map(([e, n]) => <i key={e} style={{ left: X(e) + '%' }}><span>{n}</span></i>)}<b style={{ left: X(LEVELS[i].e) + '%' }} /></div>
    {LEVELS.map((l, k) => <button key={l.id} role="tab" aria-selected={k === i} tabIndex={k === i ? 0 : -1} style={{ '--x': X(l.e) + '%' } as any} onClick={() => pick(k)}><b>{l.name}</b><span>{l.size}</span></button>)}</div>;
}
/** A true scale bar: `um` is how many micrometres one screen pixel covers at the middle of the scene. */
export function ScaleBar({ um }: { um: number }) { if (!um) return null; const want = um * 130, m = 10 ** Math.floor(Math.log10(want)), v = [5, 2, 1].find(x => x * m <= want)! * m, t = v >= 1000 ? `${v / 1000} mm` : v >= 1 ? `${Math.round(v)} µm` : v >= 0.001 ? `${Math.round(v * 1000)} nm` : `${(v * 1000).toPrecision(1)} nm`; return <div className="bar3" role="img" aria-label={`Scale bar: ${t}`} style={{ width: v / um }}><span>{t}</span></div>; }
export const turnKeys = (stage: React.RefObject<Stage | null>) => (e: React.KeyboardEvent) => { const s = stage.current, k = e.key; if (!s) return; if (k === 'ArrowLeft') s.turn(-0.15, 0); else if (k === 'ArrowRight') s.turn(0.15, 0); else if (k === 'ArrowUp') s.turn(0, 0.12); else if (k === 'ArrowDown') s.turn(0, -0.12); else if (k === '+' || k === '=') s.zoom(0.86); else if (k === '-') s.zoom(1.16); else return; e.preventDefault(); };
