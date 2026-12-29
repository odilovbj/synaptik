import { deviceBackend, setPlatform, type Account, type Backend } from './platform'; import type { Item } from './types';
/** Accounts for the public website, which has no server of its own. The browser talks to a Supabase project.
 *  The key below is made to be public: it opens nothing by itself. What a person may read or change is decided in the database (cloud/migrations). */
const HOME = { url: 'https://tashgbcqskbujgzmsxhi.supabase.co', key: 'sb_publishable_RkJ22lGN30wEQE58d8Fcpg_txT5UsP8' };
/** Only the real website uses it. On a developer's own computer the tests can name a stand-in; anywhere else that address is ignored, so that no link can send a password elsewhere. */
export function cloudAt(): typeof HOME | null { if (location.hostname === 'odilovbj.github.io') return HOME; if (/^(127\.0\.0\.1|localhost)$/.test(location.hostname)) { const u = new URLSearchParams(location.search).get('cloud'); if (u && /^http:\/\/127\.0\.0\.1:\d+$/.test(u)) return { url: u, key: 'test' }; } return null; }
let at = HOME;
interface Session { access: string; refresh: string; until: number; id: string; email: string; name: string }
/** "Stay signed in" keeps the pass in this browser. Without it the pass ends with the window. */
const SEAT = 'synaptik.session'; let now: Session | null = null;
const read = (): Session | null => { try { return JSON.parse(sessionStorage.getItem(SEAT) ?? localStorage.getItem(SEAT) ?? 'null'); } catch { return now; } };
const keep = (s: Session | null, stay = !sessionValue()) => { now = s; try { localStorage.removeItem(SEAT); sessionStorage.removeItem(SEAT); if (s) (stay ? localStorage : sessionStorage).setItem(SEAT, JSON.stringify(s)); } catch { /* storage is blocked: the pass lives as long as this page */ } };
function sessionValue() { try { return sessionStorage.getItem(SEAT); } catch { return null; } }
export class CloudError extends Error { constructor(m: string, public status = 0) { super(m); } }
const OFF = 'Synaptik cannot reach its account service. Check your internet connection.';
async function send(path: string, o: { method?: string; body?: unknown; token?: string; headers?: Record<string, string>; keepalive?: boolean } = {}) {
  let r: Response; try { r = await fetch(at.url + path, { method: o.method ?? (o.body === undefined ? 'GET' : 'POST'), keepalive: o.keepalive, headers: { apikey: at.key, ...(o.token ? { Authorization: 'Bearer ' + o.token } : {}), ...(o.body === undefined ? {} : { 'Content-Type': 'application/json' }), ...o.headers }, body: o.body === undefined ? undefined : JSON.stringify(o.body) }); } catch { throw new CloudError(OFF); }
  const t = await r.text(); let j: any = null; try { j = t ? JSON.parse(t) : null; } catch { /* not JSON */ }
  if (!r.ok) throw new CloudError(typeof j?.error === 'string' && path.startsWith('/functions') ? j.error : j?.code === 'P0001' ? j.message : r.status === 429 ? 'Too many attempts. Wait a few minutes and try again.' : `The account service answered with error ${r.status}.`, r.status); return j; }
const seat = (j: any, name: string): Session => ({ access: j.access_token, refresh: j.refresh_token, until: Date.now() + (j.expires_in ?? 3600) * 1000, id: j.user.id, email: j.user.email ?? '', name });
/** A pass lasts an hour. Two windows must not renew it at the same moment, so one waits and then uses what the other got. */
async function token(): Promise<string> { const s = read(); if (!s) throw new CloudError('Sign in again.', 401); now = s; if (s.until - Date.now() > 60_000) return s.access;
  const renew = async () => { const l = read(); if (!l) throw new CloudError('Sign in again.', 401); if (l.until - Date.now() > 60_000) { now = l; return l.access; } try { const n = seat(await send('/auth/v1/token?grant_type=refresh_token', { body: { refresh_token: l.refresh } }), l.name); keep(n); return n.access; } catch (e: any) { if (e.status === 400 || e.status === 401 || e.status === 403) { out(); throw new CloudError('You were signed out. Sign in again to go on saving.', 401); } throw e; } };
  return navigator.locks ? navigator.locks.request('synaptik-session', renew) as Promise<string> : renew(); }
const db = async (path: string, o: Parameters<typeof send>[1] = {}) => send('/rest/v1/' + path, { ...o, token: await token() });
// ---------- saved work ----------
/** Work that could not be sent waits in this browser, for this person only, and goes out at the next start. */
const box = (id: string) => 'synaptik.waiting.' + id, waiting = (id: string): Record<string, Item> => { try { return JSON.parse(localStorage.getItem(box(id)) ?? '{}'); } catch { return {}; } }, wait = (id: string, k: string, i?: Item) => { try { const w = waiting(id); if (i === undefined) delete w[k]; else w[k] = i; if (Object.keys(w).length) localStorage.setItem(box(id), JSON.stringify(w)); else localStorage.removeItem(box(id)); return true; } catch { return false; } };
const row = (i: Item) => ({ id: i.id, kind: i.kind, title: i.title, updated: i.updated, data: i.data });
const push = (i: Item) => { const body = row(i); return db('site_items?on_conflict=user_id,id', { body, headers: { Prefer: 'resolution=merge-duplicates,return=minimal' }, keepalive: JSON.stringify(body).length < 60_000 }); };
const drop = (id: string) => db('site_items?id=eq.' + encodeURIComponent(id), { method: 'DELETE' });
const backend = (who: string): Backend => ({
  async list() { for (const [k, i] of Object.entries(waiting(who))) { try { await push(i); wait(who, k); } catch (e: any) { if (!e.status || e.status === 401 || e.status >= 500) throw e; } }
    const all: Item[] = [], step = 200; for (let from = 0; ; from += step) { const l = await db(`site_items?select=id,kind,title,updated,data&order=id&limit=${step}&offset=${from}`) as Item[]; all.push(...l.map(i => ({ ...i, updated: new Date(i.updated).toISOString() }))); if (l.length < step) return all; } },
  async put(i) { const s = read(); if (s && s.id !== who) throw new CloudError('This work belongs to another account.'); try { await push(i); wait(who, i.id); } catch (e: any) { if (e.status && e.status < 500 && e.status !== 401 && e.status !== 429) throw e; throw new CloudError(wait(who, i.id, i) ? `${e.message} Your last changes are kept in this browser and are sent later.` : e.message, e.status); } },
  async del(id) { await drop(id); wait(who, id); } });
// ---------- signing in and out ----------
const show = (s: Session) => setPlatform({ account: { id: s.id, name: s.name, email: s.email, verified: true } as Account, backend: backend(s.id) });
function out() { keep(null); setPlatform({ account: null, backend: deviceBackend }); }
async function enter(j: any, stay: boolean): Promise<string> { const p = await send(`/rest/v1/site_people?select=name&id=eq.${j.user.id}`, { token: j.access_token }) as { name: string }[]; if (!p.length) throw new CloudError('This account has no invitation, so it cannot be used here.'); const s = seat(j, p[0].name); keep(s, stay); show(s); return s.name; }
export async function signIn(email: string, password: string, stay: boolean): Promise<string> { let j: any; try { j = await send('/auth/v1/token?grant_type=password', { body: { email: email.trim(), password } }); } catch (e: any) { throw e.status === 400 || e.status === 422 ? new CloudError('The e-mail or the password is not right.', 400) : e; } return enter(j, stay); }
export const join = async (b: { code: string; name: string; email: string; password: string }): Promise<string> => (await send('/functions/v1/account', { body: { do: 'join', ...b, email: b.email.trim() } })).recovery;
export const recover = async (b: { email: string; recovery: string; password: string }): Promise<string> => (await send('/functions/v1/account', { body: { do: 'recover', ...b, email: b.email.trim() } })).recovery;
export async function signOut() { try { await send('/auth/v1/logout?scope=local', { method: 'POST', body: {}, token: await token() }); } catch { /* signed out here in any case */ } out(); }
export async function rename(name: string) { await db('site_people?id=eq.' + now!.id, { method: 'PATCH', body: { name }, headers: { Prefer: 'return=minimal' } }); const s = { ...now!, name }; keep(s); show(s); }
const check = async (password: string) => { try { return await send('/auth/v1/token?grant_type=password', { body: { email: now!.email, password } }); } catch (e: any) { throw e.status === 400 ? new CloudError('The current password is not right.', 400) : e; } };
export async function changePassword(old: string, fresh: string) { await token(); const j = await check(old); try { await send('/auth/v1/user', { method: 'PUT', token: j.access_token, body: { password: fresh, current_password: old } }); } catch (e: any) { throw e.status === 422 ? new CloudError('Choose a different password, with at least 10 characters, that is harder to guess.') : e; } keep(seat(j, now!.name)); await send('/auth/v1/logout?scope=others', { method: 'POST', body: {}, token: j.access_token }).catch(() => {}); }
export async function leave(password: string) { const id = (await token(), now!.id); await send('/functions/v1/account', { body: { do: 'leave', password }, token: await token() }); try { localStorage.removeItem(box(id)); } catch { /* nothing kept */ } out(); }
/** Called once at the start. Returns false when this copy of the site has no accounts. */
export function startCloud(): boolean { const c = cloudAt(); if (!c) return false; at = c; setPlatform({ mode: 'cloud' }); now = read(); if (now) show(now);
  addEventListener('storage', (e: any) => { if (e.key !== SEAT) return; const s = read(); if (!s) { now = null; setPlatform({ account: null, backend: deviceBackend }); } else if (s.id !== now?.id) { now = s; show(s); } else now = s; }); return true; }
