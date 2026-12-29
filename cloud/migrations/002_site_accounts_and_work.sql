-- Accounts for the public website (GitHub Pages). The browser talks to these tables directly, so the rules here are the protection.
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

create table public.site_people (
  id uuid primary key references auth.users(id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 1 and 80),
  recovery text not null,
  joined timestamptz not null default now()
);
create table public.site_items (
  user_id uuid not null default auth.uid() references public.site_people(id) on delete cascade,
  id text not null check (char_length(id) between 1 and 120),
  kind text not null constraint site_items_kind_check check (kind in ('trail','simulation','dataset','project','notebook','reference','session','annotation','progress','settings','notice','portfolio','research','experiment','chat','hypothesis','repro','analysis')),
  title text not null check (char_length(title) <= 1000),
  updated timestamptz not null,
  data jsonb not null check (pg_column_size(data) <= 3000000),
  primary key (user_id, id)
);
alter table public.site_people enable row level security;
alter table public.site_items enable row level security;

create policy "own row" on public.site_people for select to authenticated using (id = (select auth.uid()));
create policy "own name" on public.site_people for update to authenticated using (id = (select auth.uid())) with check (id = (select auth.uid()));
create policy "own work, read" on public.site_items for select to authenticated using (user_id = (select auth.uid()));
create policy "own work, add" on public.site_items for insert to authenticated with check (user_id = (select auth.uid()));
create policy "own work, change" on public.site_items for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "own work, delete" on public.site_items for delete to authenticated using (user_id = (select auth.uid()));

revoke all on public.site_people, public.site_items from anon, authenticated;
grant select (id, name, joined), update (name) on public.site_people to authenticated;
grant select, insert, update, delete on public.site_items to authenticated;

-- The newest version of an item wins, and one person cannot fill the database.
create function private.site_items_guard() returns trigger language plpgsql security definer set search_path = '' as $$
declare n int; b bigint;
begin
  if tg_op = 'UPDATE' then
    new.user_id := old.user_id;
    if new.updated < old.updated then return null; end if;
  end if;
  select count(*), coalesce(sum(pg_column_size(data)), 0) into n, b from public.site_items where user_id = new.user_id and id <> new.id;
  if n >= 2000 or b + pg_column_size(new.data) > 15000000 then
    raise exception 'Your account is full. Download a backup and delete some work first.' using errcode = 'P0001';
  end if;
  return new;
end $$;
create trigger site_items_guard before insert or update on public.site_items for each row execute function private.site_items_guard();

-- Invitations and a brake on guessing. Only the function "account" reaches them.
create table private.site_invites (code_hash text primary key, label text not null, used int not null default 0, most int not null, expires timestamptz);
create table private.site_tries (key text not null, at timestamptz not null default now());
create index on private.site_tries (key, at);

create function public.site_try(p_key text, p_most int, p_minutes int) returns boolean language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  perform pg_advisory_xact_lock(hashtext(p_key));
  delete from private.site_tries where at < now() - interval '1 day';
  select count(*) into n from private.site_tries where key = p_key and at > now() - make_interval(mins => p_minutes);
  if n >= p_most then return false; end if;
  insert into private.site_tries (key) values (p_key);
  return true;
end $$;
create function public.site_invite_take(p_hash text) returns boolean language sql security definer set search_path = '' as $$
  with x as (update private.site_invites set used = used + 1 where code_hash = p_hash and used < most and (expires is null or expires > now()) returning 1) select exists (select 1 from x) $$;
create function public.site_invite_give_back(p_hash text) returns void language sql security definer set search_path = '' as $$
  update private.site_invites set used = greatest(0, used - 1) where code_hash = p_hash $$;
create function public.site_recover(p_email text, p_hash text, p_new text) returns uuid language plpgsql security definer set search_path = '' as $$
declare u uuid;
begin
  select p.id into u from public.site_people p join auth.users a on a.id = p.id where lower(a.email) = lower(p_email) and p.recovery = p_hash for update of p;
  if u is null then return null; end if;
  update public.site_people set recovery = p_new where id = u;
  delete from auth.sessions where user_id = u;
  return u;
end $$;
revoke all on function public.site_try(text,int,int), public.site_invite_take(text), public.site_invite_give_back(text), public.site_recover(text,text,text) from public, anon, authenticated;
grant execute on function public.site_try(text,int,int), public.site_invite_take(text), public.site_invite_give_back(text), public.site_recover(text,text,text) to service_role;
grant select, insert, update, delete on public.site_people, public.site_items to service_role;
