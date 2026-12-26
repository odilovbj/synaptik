-- Synaptik platform: roles, permissions, profiles, organisations, projects, community, content, courses, datasets, jobs, audit.

-- ---------- roles and permissions ----------
create table roles (id text primary key, name text not null, rank int not null, self_service boolean not null default false, about text not null);
insert into roles (id, name, rank, self_service, about) values
 ('superadmin','Super administrator',100,false,'Everything, including roles and permissions'),
 ('admin','Administrator',90,false,'Runs the platform day to day'),
 ('editor','Scientific editor',70,false,'Datasets, evidence, courses and texts'),
 ('moderator','Research moderator',60,false,'Reviews what people publish'),
 ('researcher','Researcher',30,true,'Own projects and institutions'),
 ('educator','Educator',30,true,'Own classes and institutions'),
 ('student','Student',20,true,'Learning and own work'),
 ('user','Standard user',10,true,'Own work');
create table permissions (id text primary key, name text not null, area text not null);
insert into permissions (id, name, area) values
 ('admin.enter','Open the control center','Administration'),
 ('users.view','See the list of users','Administration'),
 ('users.manage','Suspend, reactivate and delete users','Administration'),
 ('users.roles','Change roles','Administration'),
 ('roles.edit','Change what a role may do','Administration'),
 ('content.edit','Write and edit texts','Content'),
 ('content.science','Give the scientific review of a text or course','Content'),
 ('content.publish','Give the editorial review and publish','Content'),
 ('courses.manage','Write courses and lessons','Content'),
 ('labs.manage','Switch laboratories and features on and off','Laboratories'),
 ('labs.preview','Use laboratories that are not public yet','Laboratories'),
 ('moderate','Review trails, projects, comments and reports','Community'),
 ('orgs.create','Create an institution or class','Community'),
 ('orgs.verify','Confirm the identity of an institution','Community'),
 ('trails.publish','Offer a trail for publication','Community'),
 ('projects.create','Create research projects','Research'),
 ('data.edit','Add and edit scientific datasets','Scientific data'),
 ('data.review','Check records written by someone else','Scientific data'),
 ('data.publish','Publish and archive datasets','Scientific data'),
 ('ai.configure','Set up AI and its limits','Platform'),
 ('settings.manage','Change platform settings','Platform'),
 ('analytics.view','See platform statistics','Platform'),
 ('audit.view','Read the audit log','Platform'),
 ('system.view','See system health and errors','Platform');
create table role_permissions (role text not null references roles on delete cascade, permission text not null references permissions on delete cascade, primary key (role, permission));
insert into role_permissions select 'superadmin', id from permissions;
insert into role_permissions select 'admin', id from permissions where id <> 'roles.edit';
insert into role_permissions select 'editor', unnest(array['admin.enter','content.edit','content.science','content.publish','courses.manage','labs.preview','data.edit','data.review','data.publish','analytics.view','orgs.create','trails.publish','projects.create']);
insert into role_permissions select 'moderator', unnest(array['admin.enter','moderate','users.view','labs.preview','orgs.create','trails.publish','projects.create']);
insert into role_permissions select r, p from unnest(array['researcher','educator']) r, unnest(array['orgs.create','trails.publish','projects.create']) p;
insert into role_permissions select r, p from unnest(array['student','user']) r, unnest(array['trails.publish','projects.create']) p;

-- ---------- users, profiles, sessions ----------
alter table users drop constraint users_role_check;
update users set role = case role when 'admin' then 'superadmin' when 'curator' then 'editor' else 'user' end;
alter table users alter column role set default 'user', add constraint users_role foreign key (role) references roles (id),
  add column status text not null default 'active' check (status in ('active','suspended')), add column status_note text, add column verified timestamptz, add column last_seen timestamptz,
  add column prefs jsonb not null default '{}', add column restricted text[] not null default '{}', add column totp bytea, add column totp_on boolean not null default false, add column totp_step bigint not null default 0, add column recovery text[] not null default '{}', add column ai_daily int;
create table profiles (user_id uuid primary key references users on delete cascade, username text not null check (username ~ '^[a-z0-9][a-z0-9_-]{2,29}$'), bio text not null default '' check (length(bio) <= 2000), affiliation text not null default '' check (length(affiliation) <= 200),
  research text[] not null default '{}', learning text[] not null default '{}', links jsonb not null default '[]', public boolean not null default false, show jsonb not null default '{"bio":true,"affiliation":true,"interests":true,"trails":true,"projects":true,"portfolio":false}', portfolio text not null default '' check (length(portfolio) <= 6000), avatar uuid, updated timestamptz not null default now());
create unique index profiles_username on profiles (username);
insert into profiles (user_id, username) select id, 'person-' || left(replace(id::text, '-', ''), 12) from users;
alter table sessions add column id uuid not null default gen_random_uuid(), add column agent text not null default '', add column last_seen timestamptz not null default now(), add column remember boolean not null default true;
create unique index sessions_id on sessions (id);
create table email_tokens (token bytea primary key, user_id uuid not null references users on delete cascade, kind text not null check (kind in ('verify','reset','email')), payload text, expires timestamptz not null, used timestamptz);
create table active_days (day date not null, user_id uuid not null references users on delete cascade, primary key (day, user_id));

-- ---------- files: kept in the database, so one backup holds everything ----------
create table files (id uuid primary key default gen_random_uuid(), owner uuid not null references users on delete cascade, name text not null check (length(name) between 1 and 200), kind text not null, mime text not null, size int not null, sha256 text not null, version int not null default 1, previous uuid references files on delete set null, scan text not null default 'not scanned', created timestamptz not null default now());
create index files_owner on files (owner);
create table file_data (id uuid primary key references files on delete cascade, data bytea not null);
alter table profiles add foreign key (avatar) references files on delete set null;

-- ---------- saved work: earlier versions, and tables made from it for search and statistics ----------
create table item_versions (user_id uuid not null, id text not null, at timestamptz not null, title text not null, data jsonb not null, primary key (user_id, id, at), foreign key (user_id, id) references items (user_id, id) on delete cascade);
alter table items drop constraint items_kind_check;
alter table items add constraint items_kind_check check (kind in ('trail','simulation','dataset','project','notebook','reference','session','annotation','progress','settings','notice','portfolio','research','experiment','chat','hypothesis','repro','analysis'));
create index items_kind on items (kind);
create table trail_nodes (user_id uuid not null, trail_id text not null, node_id text not null, kind text not null, title text not null, author text not null, target text, primary key (user_id, trail_id, node_id), foreign key (user_id, trail_id) references items (user_id, id) on delete cascade);
create table trail_links (user_id uuid not null, trail_id text not null, link_id text not null, from_node text not null, to_node text not null, type text not null check (type in ('exact','evidence','analogy','context')), primary key (user_id, trail_id, link_id), foreign key (user_id, trail_id) references items (user_id, id) on delete cascade);
create index trail_nodes_target on trail_nodes (target);
create table simulation_runs (id uuid primary key default gen_random_uuid(), user_id uuid not null references users on delete cascade, item_id text, model text not null, engine text not null, model_version text not null default '1', params jsonb not null, fingerprint text, at timestamptz not null default now());
create index simulation_runs_at on simulation_runs (at);

-- ---------- institutions and classes ----------
create table orgs (id uuid primary key default gen_random_uuid(), slug text not null unique check (slug ~ '^[a-z0-9][a-z0-9-]{2,39}$'), name text not null check (length(name) between 2 and 120), kind text not null check (kind in ('institution','class','team')), about text not null default '' check (length(about) <= 3000), website text, public boolean not null default false, verified timestamptz, verified_by uuid references users on delete set null, verified_note text, created_by uuid references users on delete set null, created timestamptz not null default now());
create table org_members (org_id uuid not null references orgs on delete cascade, user_id uuid not null references users on delete cascade, role text not null check (role in ('owner','manager','member')), share_progress boolean not null default false, joined timestamptz not null default now(), primary key (org_id, user_id));

-- ---------- research projects ----------
create table projects (id uuid primary key default gen_random_uuid(), title text not null check (length(title) between 1 and 200), question text not null default '', doc jsonb not null default '{}', rev int not null default 1, status text not null default 'active' check (status in ('active','archived')), visibility text not null default 'private' check (visibility in ('private','public')), review text not null default 'none' check (review in ('none','pending','approved','rejected')), review_note text, org_id uuid references orgs on delete set null, created_by uuid references users on delete set null, created timestamptz not null default now(), updated timestamptz not null default now());
create table project_members (project_id uuid not null references projects on delete cascade, user_id uuid not null references users on delete cascade, role text not null check (role in ('owner','editor','reader')), primary key (project_id, user_id));
create index project_members_user on project_members (user_id);
create table project_log (id bigserial primary key, project_id uuid not null references projects on delete cascade, user_id uuid references users on delete set null, did text not null, at timestamptz not null default now());
create table project_files (project_id uuid not null references projects on delete cascade, file_id uuid not null references files on delete cascade, primary key (project_id, file_id));
create table invitations (id uuid primary key default gen_random_uuid(), token bytea not null unique, kind text not null check (kind in ('project','org')), target uuid not null, email text not null, role text not null, invited_by uuid references users on delete cascade, created timestamptz not null default now(), expires timestamptz not null, answered timestamptz, accepted boolean);
create index invitations_email on invitations (lower(email));

-- ---------- publishing, discussion, moderation ----------
alter table shared_trails add column status text not null default 'pending' check (status in ('pending','approved','rejected','hidden')), add column reviewed_by uuid references users on delete set null, add column review_note text, add column reviewed timestamptz, add column featured boolean not null default false, add column summary text not null default '';
update shared_trails set status = 'approved';
create table shared_trail_versions (user_id uuid not null, id text not null, n int not null, title text not null, data jsonb not null, at timestamptz not null default now(), primary key (user_id, id, n), foreign key (user_id, id) references shared_trails (user_id, id) on delete cascade);
create table comments (id uuid primary key default gen_random_uuid(), target text not null check (length(target) <= 200), user_id uuid references users on delete cascade, parent uuid references comments on delete cascade, body text not null check (length(body) between 1 and 4000), status text not null default 'shown' check (status in ('shown','hidden','deleted')), created timestamptz not null default now(), edited timestamptz);
create index comments_target on comments (target, created);
create table reports (id uuid primary key default gen_random_uuid(), target text not null, reason text not null check (length(reason) between 3 and 2000), by_user uuid references users on delete set null, status text not null default 'open' check (status in ('open','upheld','dismissed')), handled_by uuid references users on delete set null, note text, created timestamptz not null default now(), handled timestamptz);
create table moderation (id bigserial primary key, target text not null, about_user uuid references users on delete cascade, action text not null, note text, by_user uuid references users on delete set null, at timestamptz not null default now());
create table collaboration_requests (id uuid primary key default gen_random_uuid(), from_user uuid not null references users on delete cascade, to_user uuid not null references users on delete cascade, project_id uuid references projects on delete cascade, message text not null check (length(message) between 5 and 2000), status text not null default 'open' check (status in ('open','accepted','declined')), created timestamptz not null default now(), answered timestamptz);

create table notifications (id uuid primary key default gen_random_uuid(), user_id uuid not null references users on delete cascade, kind text not null, title text not null, body text not null default '', link text not null default '', created timestamptz not null default now(), read timestamptz);
create index notifications_user on notifications (user_id, created desc);

-- ---------- texts that editors manage ----------
create table content (id uuid primary key default gen_random_uuid(), kind text not null check (kind in ('homepage','announcement','news','article','faq','laboratory','resource','help','legal','featured')), slug text not null, title text not null, body text not null default '', data jsonb not null default '{}', sort int not null default 0, status text not null default 'draft' check (status in ('draft','science_review','editorial_review','published','archived')), live jsonb, science_by uuid references users on delete set null, published timestamptz, starts timestamptz, ends timestamptz, updated_by uuid references users on delete set null, updated timestamptz not null default now(), created timestamptz not null default now(), unique (kind, slug));
create table content_revisions (content_id uuid not null references content on delete cascade, n int not null, title text not null, body text not null, data jsonb not null, by_user uuid references users on delete set null, at timestamptz not null default now(), primary key (content_id, n));

-- ---------- Academy: Draft, scientific review, editorial review, published ----------
create table courses (id text primary key check (id ~ '^[a-z0-9][a-z0-9-]{1,59}$'), title text not null, about text not null default '', path text not null default '', level text not null default 'Beginner' check (level in ('Beginner','Intermediate','Advanced')), objectives jsonb not null default '[]', needs jsonb not null default '[]', byline text not null default '', source text not null default 'editor' check (source in ('built-in','editor')),
  status text not null default 'draft' check (status in ('draft','science_review','editorial_review','published','archived')), live jsonb, author uuid references users on delete set null, science_by uuid references users on delete set null, science_at timestamptz, editor_by uuid references users on delete set null, published timestamptz, updated timestamptz not null default now());
create table course_modules (id uuid primary key default gen_random_uuid(), course_id text not null references courses on delete cascade, n int not null, title text not null, unique (course_id, n));
create table lessons (id text primary key check (id ~ '^[a-z0-9][a-z0-9-]{1,120}$'), module_id uuid not null references course_modules on delete cascade, n int not null, title text not null, intro text not null default '', minutes int not null default 10, doc jsonb not null default '{}', built_in boolean not null default false);
create table course_revisions (course_id text not null references courses on delete cascade, n int not null, doc jsonb not null, by_user uuid references users on delete set null, at timestamptz not null default now(), primary key (course_id, n));
create table editorial_reviews (id bigserial primary key, target text not null, stage text not null check (stage in ('submitted','scientific','editorial')), decision text not null check (decision in ('sent','approved','returned')), note text not null default '', by_user uuid references users on delete set null, at timestamptz not null default now());
create index editorial_reviews_target on editorial_reviews (target, at);
create table enrollments (course_id text not null references courses on delete cascade, user_id uuid not null references users on delete cascade, started timestamptz not null default now(), finished timestamptz, primary key (course_id, user_id));
create table lesson_progress (user_id uuid not null references users on delete cascade, lesson_id text not null, finished timestamptz not null default now(), primary key (user_id, lesson_id));
create table certificates (code text primary key, user_id uuid not null references users on delete cascade, course_id text not null, course_title text not null, person text not null, issued timestamptz not null default now(), unique (user_id, course_id));

-- ---------- scientific datasets with versions ----------
create table datasets (id uuid primary key default gen_random_uuid(), slug text not null unique check (slug ~ '^[a-z0-9][a-z0-9-]{2,79}$'), title text not null check (length(title) between 3 and 300), about text not null default '', topic text not null default 'neuromap' check (topic in ('neuromap','recordings','imaging','molecular','behaviour','other')), licence text not null default '', source_title text not null default '', source_url text not null default '', source_doi text, released date, status text not null default 'draft' check (status in ('draft','submitted','rejected','published','archived')), status_note text, created_by uuid references users on delete set null, created timestamptz not null default now(), updated timestamptz not null default now());
create table dataset_versions (dataset_id uuid not null references datasets on delete cascade, n int not null, note text not null default '', file_id uuid references files on delete set null, columns jsonb not null default '[]', rows int not null default 0, quality jsonb not null default '{}', status text not null default 'draft' check (status in ('draft','published','archived')), created_by uuid references users on delete set null, created timestamptz not null default now(), published timestamptz, primary key (dataset_id, n));
alter table observation add column dataset_id uuid references datasets on delete cascade, add column dataset_version int, add column verification text not null default 'not verified' check (verification in ('not verified','source opened','source and value checked')), add column rejected_note text;
alter table source add column released date;
create index observation_dataset on observation (dataset_id, dataset_version);
create index observation_place on observation (condition_code, geography_id, status);

-- ---------- publications people cite ----------
create table publications (id text primary key, doi text, pmid text, title text not null, authors text not null default '', journal text not null default '', year int, retracted boolean not null default false, checked timestamptz, featured boolean not null default false, first_seen timestamptz not null default now());
create table citations (publication_id text not null references publications on delete cascade, user_id uuid not null, trail_id text not null, primary key (publication_id, user_id, trail_id), foreign key (user_id, trail_id) references shared_trails (user_id, id) on delete cascade);

-- ---------- platform settings, secrets, jobs, audit, monitoring ----------
create table settings (key text primary key, value jsonb not null, updated_by uuid references users on delete set null, updated timestamptz not null default now());
create table secrets (name text primary key, sealed bytea not null, hint text not null, updated_by uuid references users on delete set null, updated timestamptz not null default now());
create table jobs (id uuid primary key default gen_random_uuid(), kind text not null, payload jsonb not null default '{}', user_id uuid references users on delete cascade, status text not null default 'waiting' check (status in ('waiting','running','done','failed','cancelled')), tries int not null default 0, result jsonb, error text, run_after timestamptz not null default now(), created timestamptz not null default now(), started timestamptz, finished timestamptz);
create index jobs_next on jobs (status, run_after);
create table workers (id text primary key, seen timestamptz not null default now(), started timestamptz not null default now());
create table idempotency (user_id uuid not null references users on delete cascade, key text not null, response jsonb not null, at timestamptz not null default now(), primary key (user_id, key));
create table usage_counts (day date not null, area text not null, what text not null, n int not null default 0, primary key (day, area, what));
create table api_stats (hour timestamptz not null, route text not null, n int not null default 0, errors int not null default 0, ms double precision not null default 0, slowest double precision not null default 0, primary key (hour, route));
create table error_log (id text primary key, place text not null, message text not null, n int not null default 1, first_seen timestamptz not null default now(), last_seen timestamptz not null default now(), solved boolean not null default false);
alter table ai_use add column tokens_in bigint not null default 0, add column tokens_out bigint not null default 0, add column cost numeric(12,6) not null default 0, add column errors int not null default 0;

create table audit_log (n bigserial primary key, at timestamptz not null default clock_timestamp(), who uuid, who_name text not null, action text not null, target text not null default '', before jsonb, after jsonb, result text not null default 'done', request jsonb not null default '{}', previous text not null, hash text not null);
create function audit_is_append_only() returns trigger language plpgsql as $$ begin raise exception 'The audit log cannot be changed.'; end $$;
create trigger audit_no_change before update or delete on audit_log for each row execute function audit_is_append_only();
create trigger audit_no_truncate before truncate on audit_log for each statement execute function audit_is_append_only();
