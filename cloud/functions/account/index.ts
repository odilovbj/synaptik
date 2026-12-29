import { handle } from './handle.ts';
const E = Deno.env, first = (name: string) => { try { return JSON.parse(E.get(name) ?? '{}').default as string | undefined; } catch { return undefined; } };
const env = { url: E.get('SUPABASE_URL')!, secret: E.get('SUPABASE_SERVICE_ROLE_KEY') || first('SUPABASE_SECRET_KEYS')!, publishable: first('SUPABASE_PUBLISHABLE_KEYS') || E.get('SUPABASE_ANON_KEY')! };
Deno.serve((req: Request) => handle(req, env, fetch));
