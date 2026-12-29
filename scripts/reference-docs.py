"""Writes docs/API.md and docs/DATABASE.md from the running code and the real database, so that they cannot drift.
Run: python scripts/reference-docs.py   (needs server/requirements-dev.txt)"""
import pathlib, re, sys
root = pathlib.Path(__file__).resolve().parent.parent; sys.path[:0] = [str(root / "server/tests"), str(root / "server")]
from conftest import pg
from synaptik_server.app import create_app
from synaptik_server.config import Settings
from starlette.testclient import TestClient
g = getattr(pg, "__wrapped__", None) or pg.__pytest_wrapped__.obj; it = g(); url = next(it)
app = create_app(Settings(database_url=url, secure_cookies=False, environment="test", secret_key="only-to-write-documents-0123456789"))
with TestClient(app) as c:
    api = app.openapi(); L = ["# API", "", "Written by `scripts/reference-docs.py`. The running server shows the same with every field at `/api/docs`.", "", "- All answers are JSON. Errors have the form `{\"detail\": \"a sentence for people\"}`.", "- Sign-in is a cookie that scripts of other pages cannot read.", "- Every request that changes something needs the header `X-Synaptik: 1`.", "- A header `Idempotency-Key` makes a repeated request harmless.", "- 401: not signed in. 403: signed in, not allowed. 409: someone else changed it. 422: something is missing. 429: too many requests.", ""]
    tags: dict = {}
    for path, ms in api["paths"].items():
        for m, o in ms.items():
            tags.setdefault((o.get("tags") or ["Other"])[0], []).append((path, m.upper(), re.sub(r"\s+", " ", (o.get("description") or o.get("summary") or "")).strip()))
    for t in sorted(tags):
        L += [f"## {t}", "", "| Request | What it does |", "| --- | --- |", *[f"| `{m} {p}` | {d.replace('|', '/')} |" for p, m, d in sorted(tags[t])], ""]
    (root / "docs/API.md").write_text("\n".join(L))
    with app.state.core.db() if hasattr(app.state, "core") else __import__("psycopg").connect(url, row_factory=__import__("psycopg.rows", fromlist=["dict_row"]).dict_row) as db:
        cols = db.execute("select table_name as t, column_name as c, data_type as d, is_nullable as n from information_schema.columns where table_schema='public' order by table_name, ordinal_position").fetchall()
        fk = db.execute("select conrelid::regclass::text as t, a.attname as c, confrelid::regclass::text as r from pg_constraint k join pg_attribute a on a.attrelid=k.conrelid and a.attnum=any(k.conkey) where contype='f'").fetchall()
        ref = {(x["t"], x["c"]): x["r"] for x in fk}; by: dict = {}
        for x in cols: by.setdefault(x["t"], []).append(x)
        about = {x["t"]: x["d"] for x in db.execute("select relname as t, obj_description(oid) as d from pg_class where relkind='r' and relnamespace='public'::regnamespace").fetchall()}
        M = ["# Database", "", "Written by `scripts/reference-docs.py` from a freshly migrated PostgreSQL.", "", f"{len(by)} tables. Migrations are the numbered files in `server/migrations`. They run at start, in order, each once and inside a transaction. Never change a file that has run: add a new one.", "", "| Migration | Holds |", "| --- | --- |", "| `001_accounts_and_work.sql` | People, sessions, saved work, shared trails, groups |", "| `002_evidence_registry.sql` | Sources, places and observations for NeuroMap, with the evidence rules as constraints |", "| `003_platform.sql` | Roles and permissions, profiles, e-mail links, two-step sign-in, files, jobs, projects, institutions, moderation, courses and reviews, datasets and versions, settings, sealed secrets, audit chain, statistics |", ""]
        for t in sorted(by):
            M += [f"## {t}", "", *( [about[t], ""] if about.get(t) else []), "| Column | Type | Points to |", "| --- | --- | --- |", *[f"| `{x['c']}` | {x['d']}{'' if x['n'] == 'YES' else ', required'} | {('`' + ref[(t, x['c'])] + '`') if (t, x['c']) in ref else ''} |" for x in by[t]], ""]
        (root / "docs/DATABASE.md").write_text("\n".join(M))
print(sum(len(v) for v in tags.values()), "requests;", len(by), "tables"); next(it, None)
