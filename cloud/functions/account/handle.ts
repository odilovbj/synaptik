/** Joining, recovering and leaving. Everything else goes from the browser to the database directly, where row level security decides.
 *  Joining needs an invitation, so this function works without a signed-in person and checks each request itself. */
export interface Env { url: string; secret: string; publishable: string }
type Fetch = (url: string, init?: RequestInit) => Promise<Response>;
const EMAIL = /^[^\s@]{1,64}@[^\s@]{1,180}\.[^\s@]{2,}$/, COMMON = /^(.)\1+$|password|qwerty|1234567|synaptik|11111|abcdef/i;
const HEAD = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'authorization, apikey, content-type', 'Access-Control-Allow-Methods': 'POST, OPTIONS' };
const say = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { ...HEAD, 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
class No extends Error { constructor(public status: number, m: string) { super(m); } }
export const tidyCode = (c: string) => c.toUpperCase().replace(/[^A-Z0-9]/g, '');
export const hash = async (s: string) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].map(b => b.toString(16).padStart(2, '0')).join('');
/** 20 letters and numbers without look-alikes: about 98 bits. */
export const newCode = () => { const A = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'; let s = ''; while (s.length < 20) for (const b of crypto.getRandomValues(new Uint8Array(32))) if (b < 248 && s.length < 20) s += A[b % 31]; return s.match(/.{5}/g)!.join('-'); };
const text = (v: unknown, most: number) => typeof v === 'string' && v.length <= most ? v : '';
function password(v: unknown, email: string): string { const p = text(v, 200); if (p.length < 10) throw new No(422, 'The password needs at least 10 characters.'); const own = email.split('@')[0].toLowerCase(); if (COMMON.test(p) || own.length > 3 && p.toLowerCase().includes(own)) throw new No(422, 'Choose a password that is harder to guess.'); return p; }

export async function handle(req: Request, env: Env, fetch: Fetch): Promise<Response> {
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: HEAD });
  if (req.method !== 'POST') return say(405, { error: 'Only POST.' });
  const root = { apikey: env.secret, Authorization: 'Bearer ' + env.secret, 'Content-Type': 'application/json' };
  const call = (path: string, method: string, body?: unknown) => fetch(env.url + path, { method, headers: root, body: body === undefined ? undefined : JSON.stringify(body) });
  const rpc = async (name: string, body: unknown) => { const r = await call('/rest/v1/rpc/' + name, 'POST', body); if (!r.ok) throw new Error(`${name} ${r.status}`); const t = await r.text(); return t ? JSON.parse(t) : null; };
  const brake = async (key: string, most: number, minutes: number) => { if (await rpc('site_try', { p_key: await hash(key), p_most: most, p_minutes: minutes }) !== true) throw new No(429, 'Too many attempts. Wait an hour and try again.'); };
  const ip = (req.headers.get('x-forwarded-for') ?? '').split(',')[0].trim() || 'unknown';
  try {
    const raw = await req.text(); if (raw.length > 5000) throw new No(413, 'This request is too large.');
    let b: any; try { b = JSON.parse(raw); } catch { throw new No(400, 'This request cannot be read.'); }
    const email = text(b?.email, 254).trim().toLowerCase();

    if (b?.do === 'join') {
      await brake('join:' + ip, 10, 60);
      const name = text(b.name, 80).trim(), code = tidyCode(text(b.code, 60)); if (!name) throw new No(422, 'Write your name.'); if (!EMAIL.test(email)) throw new No(422, 'This e-mail address is not complete.');
      const pw = password(b.password, email), key = await hash(code);
      if (!code || await rpc('site_invite_take', { p_hash: key }) !== true) throw new No(403, 'This invitation code is not right, or it was used up.');
      let id = '';
      try {
        const r = await call('/auth/v1/admin/users', 'POST', { email, password: pw, email_confirm: true }), j = await r.json().catch(() => null);
        if (!r.ok) throw r.status === 422 && /exist|registered/i.test(JSON.stringify(j)) ? new No(409, 'An account with this e-mail exists. Sign in instead.') : r.status === 422 ? new No(422, 'Choose a password that is harder to guess.') : new Error('create ' + r.status);
        id = j.id; const recovery = newCode();
        const p = await call('/rest/v1/site_people', 'POST', { id, name, recovery: await hash(tidyCode(recovery)) }); if (!p.ok) throw new Error('person ' + p.status);
        return say(201, { recovery });
      } catch (e) { if (id) await call('/auth/v1/admin/users/' + id, 'DELETE').catch(() => {}); await rpc('site_invite_give_back', { p_hash: key }).catch(() => {}); throw e; }
    }

    if (b?.do === 'recover') {
      await brake('recover:' + ip, 10, 60); await brake('recover:' + email, 5, 60);
      const pw = password(b.password, email), fresh = newCode();
      const id = await rpc('site_recover', { p_email: email, p_hash: await hash(tidyCode(text(b.recovery, 60))), p_new: await hash(tidyCode(fresh)) });
      if (!id) throw new No(403, 'The e-mail or the recovery code is not right.');
      const r = await call('/auth/v1/admin/users/' + id, 'PUT', { password: pw });
      if (!r.ok) { /* the old code has to keep working */ await call('/rest/v1/site_people?id=eq.' + id, 'PATCH', { recovery: await hash(tidyCode(text(b.recovery, 60))) }); throw r.status === 422 ? new No(422, 'Choose a password that is harder to guess.') : new Error('password ' + r.status); }
      return say(200, { recovery: fresh });
    }

    if (b?.do === 'leave') {
      await brake('leave:' + ip, 10, 60);
      const token = (req.headers.get('authorization') ?? '').replace(/^Bearer /i, ''), me = await fetch(env.url + '/auth/v1/user', { headers: { apikey: env.publishable, Authorization: 'Bearer ' + token } }); if (!me.ok) throw new No(401, 'Sign in again first.');
      const u = await me.json(), ok = await fetch(env.url + '/auth/v1/token?grant_type=password', { method: 'POST', headers: { apikey: env.publishable, 'Content-Type': 'application/json' }, body: JSON.stringify({ email: u.email, password: text(b.password, 200) }) });
      if (!ok.ok) throw new No(403, 'The password is not right.');
      const r = await call('/auth/v1/admin/users/' + u.id, 'DELETE'); if (!r.ok) throw new Error('delete ' + r.status);
      return say(200, { gone: true });
    }
    throw new No(400, 'This request is not known.');
  } catch (e) { if (e instanceof No) return say(e.status, { error: e.message }); console.error('account:', (e as Error).message); return say(500, { error: 'Something went wrong on the server. Try again in a minute.' }); }
}
