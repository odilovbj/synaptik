import { useSyncExternalStore } from 'react'; import { calm } from './store'; import { flushSync } from 'react-dom';
let route = location.hash.slice(1); const subs = new Set<() => void>();
const lab = (r: string) => r.split('-')[0];
addEventListener('hashchange', () => { const next = location.hash.slice(1), big = lab(next) !== lab(route), go = () => flushSync(() => { route = next; subs.forEach(f => f()); }); const d = document as any; const root = document.documentElement, dive = root.dataset.dive; if (big) delete root.dataset.dive; if ((big || dive) && d.startViewTransition && !calm()) { let ran = false; const t = d.startViewTransition(() => { ran = true; go(); }), done = () => { if (route === next) delete root.dataset.dive; }; /* a slow computer changes the page at once; a skipped picture is not an error */ setTimeout(() => { if (!ran) t.skipTransition(); }, 450); t.ready.catch(() => {}); t.updateCallbackDone.catch(() => {}); t.finished.then(done, done); } else { delete root.dataset.dive; go(); } if (big) { scrollTo(0, 0); requestAnimationFrame(() => document.getElementById('main')?.focus({ preventScroll: true })); } });
export const useRoute = () => useSyncExternalStore(f => { subs.add(f); return () => { subs.delete(f); }; }, () => route);
export const go = (r: string) => { location.hash = r; };
/** "atlas-hippocampus" has the page "atlas" and the rest "hippocampus". */
export const split = (r: string): [string, string] => { const i = r.indexOf('-'); return i < 0 ? [r, ''] : [r.slice(0, i), r.slice(i + 1)]; };
/** A search for papers, as an address. */
export const papersFor = (q: string) => 'discovery-find-' + q.trim().toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
