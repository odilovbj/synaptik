"""Synaptik server: accounts, saved work, sharing, groups, literature search, optional AI, and the web app itself."""
import contextlib, datetime as dt, json, os, pathlib, re, uuid
from typing import Annotated, Any, Literal
import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import errors
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from . import security as sec
from .config import Settings
from .db import make_pool, migrate

EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$"); COOKIE = "synaptik_session"; MAX_BODY = 3_000_000
KIND = Literal["trail", "simulation", "dataset", "project", "notebook", "reference", "session", "annotation", "progress", "settings", "notice", "portfolio"]
class Register(BaseModel): email: str = Field(max_length=254); name: str = Field(min_length=1, max_length=80); password: str = Field(min_length=10, max_length=200)
class Login(BaseModel): email: str = Field(max_length=254); password: str = Field(max_length=200)
class NewPassword(BaseModel): current: str = Field(max_length=200); password: str = Field(min_length=10, max_length=200)
class Pw(BaseModel): password: str = Field(max_length=200)
class Item(BaseModel): id: str = Field(max_length=120); kind: KIND; title: str = Field(max_length=1000); updated: dt.datetime; data: Any
class Share(BaseModel): title: str = Field(max_length=500); json_: str = Field(alias="json", max_length=2_000_000)
class GroupIn(BaseModel): name: str = Field(min_length=1, max_length=80)
class Member(BaseModel): email: str = Field(max_length=254); role: Literal["editor", "reader"] = "editor"
class GroupTrail(BaseModel): data: dict[str, Any]; rev: int = Field(ge=0)
class Ask(BaseModel): prompt: str = Field(min_length=1, max_length=60_000); web: bool = False
class Obs(BaseModel):
    condition_code: str = Field(max_length=80); measure: str = Field(max_length=80); unit: str = Field(max_length=80); value: float | None = None; low: float | None = None; high: float | None = None; interval_note: str | None = None
    geography_id: str; geography_level: Literal["country", "region", "district"]; period_start: int; period_end: int; population: str | None = None; case_definition: str | None = None; method: str | None = None
    evidence_class: Literal["measured_local", "national_modeled", "regional_modeled", "registered", "insufficient"]; source_title: str = Field(max_length=500); source_url: str = Field(max_length=1000, pattern=r"^https://"); source_doi: str | None = None; source_licence: str = Field(max_length=200)

def is_trail(d: Any) -> bool:
    return isinstance(d, dict) and d.get("format") == "synaptik-trail" and d.get("version") == 1 and all(isinstance(d.get(k), list) for k in ("steps", "links", "runs", "sources"))

def create_app(s: Settings | None = None, http: httpx.Client | None = None) -> FastAPI:
    s = s or Settings()
    if not s.database_url: raise RuntimeError("Set DATABASE_URL. See .env.example.")
    pool = make_pool(s.database_url); migrate(pool); web = http or httpx.Client(timeout=30, headers={"User-Agent": f"Synaptik/1.0 ({s.contact_email or 'no contact set'})"})
    @contextlib.asynccontextmanager
    async def life(_: FastAPI):
        yield
        pool.close(); web.close()
    app = FastAPI(title="Synaptik", version="1.0.0", lifespan=life, docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")

    @app.middleware("http")
    async def guard(req: Request, call):
        if req.url.path.startswith("/api/"):
            # A custom header cannot be sent by another site without permission, which stops cross-site request forgery.
            if req.method not in ("GET", "HEAD", "OPTIONS") and req.headers.get("x-synaptik") != "1": return JSONResponse({"detail": "Missing request header."}, 403)
            size = req.headers.get("content-length")
            if req.method in ("POST", "PUT") and size is None: return JSONResponse({"detail": "Length required."}, 411)
            if size and (not size.isdigit() or int(size) > MAX_BODY): return JSONResponse({"detail": "This item is larger than 3 MB. Export it to a file instead."}, 413)
        r: Response = await call(req); h = r.headers
        h["X-Content-Type-Options"] = "nosniff"; h["Referrer-Policy"] = "same-origin"; h["X-Frame-Options"] = "DENY"; h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if s.secure_cookies: h["Strict-Transport-Security"] = "max-age=31536000"
        if req.url.path.startswith("/api/"): h["Cache-Control"] = "no-store"
        if not req.url.path.startswith("/api/docs"): h["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self' https://eutils.ncbi.nlm.nih.gov https://api.crossref.org; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        return r

    def user_or_none(req: Request) -> dict | None:
        t = req.cookies.get(COOKIE)
        if not t: return None
        with pool.connection() as c: return c.execute("select u.id, u.name, u.email, u.role from sessions s join users u on u.id = s.user_id where s.token = %s and s.expires > now()", (sec.token_hash(t),)).fetchone()
    def user(u: Annotated[dict | None, Depends(user_or_none)]) -> dict:
        if not u: raise HTTPException(401, "Sign in first.")
        return u
    U = Annotated[dict, Depends(user)]; public = lambda u: {"id": str(u["id"]), "name": u["name"], "email": u["email"], "role": u["role"]}
    def ip(req: Request) -> str:
        f = req.headers.get("x-forwarded-for") if s.behind_proxy else None
        return (f.split(",")[-1].strip() if f else req.client.host if req.client else "?")[:60]
    def limit(key: str, n: int, minutes: int):
        with pool.connection() as c:
            c.execute("delete from attempts where at < now() - interval '1 day'")
            k = c.execute("select count(*) as n from attempts where key = %s and at > now() - make_interval(mins => %s)", (key, minutes)).fetchone()["n"]
            if k < n: c.execute("insert into attempts (key) values (%s)", (key,)); return
        raise HTTPException(429, "Too many attempts. Wait a few minutes and try again.")
    def start(c, res: Response, uid):
        t = sec.new_token(); c.execute("delete from sessions where expires < now()"); c.execute("insert into sessions (token, user_id, expires) values (%s, %s, now() + make_interval(days => %s))", (sec.token_hash(t), uid, s.session_days))
        res.set_cookie(COOKIE, t, max_age=s.session_days * 86400, httponly=True, secure=s.secure_cookies, samesite="lax", path="/")

    @app.get("/api/health")
    def health():
        with pool.connection() as c: c.execute("select 1")
        return {"service": "synaptik", "version": app.version, "ai": s.ai_on, "literature": True, "registration": s.open_registration, "brian2": brian_ready()}

    # ---------- accounts ----------
    @app.get("/api/auth/me")
    def me(u: Annotated[dict | None, Depends(user_or_none)]): return {"user": public(u) if u else None}
    @app.post("/api/auth/register", status_code=201)
    def register(b: Register, req: Request, res: Response):
        if not s.open_registration: raise HTTPException(403, "This server does not accept new accounts. Ask its administrator.")
        e = b.email.strip().lower(); limit("reg:" + ip(req), 10, 60)
        if not EMAIL.match(e): raise HTTPException(422, "This e-mail address is not complete.")
        if b.password.lower() in (e, b.name.lower()) or len(set(b.password)) < 5: raise HTTPException(422, "Choose a password that is harder to guess.")
        h = sec.hash_password(b.password)
        try:
            with pool.connection() as c:
                u = c.execute("insert into users (email, name, password, role) values (%s, %s, %s, %s) returning id, name, email, role", (e, b.name.strip(), h, "admin" if s.admin_email and e == s.admin_email else "member")).fetchone(); start(c, res, u["id"])
        except errors.UniqueViolation: raise HTTPException(409, "An account with this e-mail exists. Sign in instead.")
        return {"user": public(u)}
    @app.post("/api/auth/login")
    def login(b: Login, req: Request, res: Response):
        e = b.email.strip().lower(); limit("ip:" + ip(req), 30, 15); limit("login:" + e, 8, 15)
        with pool.connection() as c: u = c.execute("select * from users where lower(email) = %s", (e,)).fetchone()
        if not sec.check_password(b.password, u["password"] if u else sec.DUMMY) or not u: raise HTTPException(401, "The e-mail or password is not right.")
        with pool.connection() as c: c.execute("delete from attempts where key = %s", ("login:" + e,)); start(c, res, u["id"])
        return {"user": public(u)}
    @app.post("/api/auth/logout", status_code=204)
    def logout(req: Request, res: Response):
        if t := req.cookies.get(COOKIE):
            with pool.connection() as c: c.execute("delete from sessions where token = %s", (sec.token_hash(t),))
        res.delete_cookie(COOKIE, path="/")
    def confirm(u: dict, pw: str):
        limit("pw:" + str(u["id"]), 8, 15)
        with pool.connection() as c: h = c.execute("select password from users where id = %s", (u["id"],)).fetchone()["password"]
        if not sec.check_password(pw, h): raise HTTPException(403, "The current password is not right.")
    @app.post("/api/auth/password", status_code=204)
    def password(b: NewPassword, u: U, res: Response):
        confirm(u, b.current); h = sec.hash_password(b.password)
        with pool.connection() as c: c.execute("update users set password = %s where id = %s", (h, u["id"])); c.execute("delete from sessions where user_id = %s", (u["id"],)); start(c, res, u["id"])
    @app.delete("/api/auth/account", status_code=204)
    def delete_account(b: Pw, u: U, res: Response):
        confirm(u, b.password)
        with pool.connection() as c:
            c.execute("delete from groups g where exists (select 1 from group_members m where m.group_id = g.id and m.user_id = %s and m.role = 'owner') and not exists (select 1 from group_members m where m.group_id = g.id and m.user_id <> %s)", (u["id"], u["id"]))
            c.execute("update observation set extracted_by = null where extracted_by = %s and status <> 'published'", (u["id"],))
            try: c.execute("delete from users where id = %s", (u["id"],))
            except errors.ForeignKeyViolation: raise HTTPException(409, "You signed published evidence. Ask the administrator to transfer it first.")
        res.delete_cookie(COOKIE, path="/")

    # ---------- saved work ----------
    row = lambda r: {"id": r["id"], "kind": r["kind"], "title": r["title"], "updated": r["updated"].isoformat(), "data": r["data"]}
    @app.get("/api/items")
    def items(u: U):
        with pool.connection() as c: return [row(r) for r in c.execute("select id, kind, title, updated, data from items where user_id = %s order by updated desc", (u["id"],))]
    @app.put("/api/items/{id}", status_code=204)
    def put_item(id: str, b: Item, u: U):
        if b.id != id: raise HTTPException(422, "The item identifiers do not match.")
        with pool.connection() as c:
            n = c.execute("select count(*) as n, coalesce(sum(pg_column_size(data)), 0) as size from items where user_id = %s and id <> %s", (u["id"], id)).fetchone()
            if n["n"] >= 5000 or n["size"] > 200_000_000: raise HTTPException(413, "Your account is full. Export and delete some work first.")
            c.execute("insert into items (user_id, id, kind, title, updated, data) values (%s, %s, %s, %s, %s, %s) on conflict (user_id, id) do update set kind = excluded.kind, title = excluded.title, updated = excluded.updated, data = excluded.data where items.updated <= excluded.updated", (u["id"], id, b.kind, b.title, b.updated, Jsonb(b.data)))
    @app.delete("/api/items/{id}", status_code=204)
    def del_item(id: str, u: U):
        with pool.connection() as c: c.execute("delete from items where user_id = %s and id = %s", (u["id"], id))

    # ---------- sharing ----------
    @app.get("/api/shared")
    def shared(u: U):
        with pool.connection() as c: return [{"id": r["id"], "title": r["title"], "at": r["at"].isoformat(), "owner": r["name"], "ownerId": str(r["user_id"]), "mine": r["user_id"] == u["id"], "json": json.dumps(r["data"])} for r in c.execute("select t.*, u.name from shared_trails t join users u on u.id = t.user_id order by at desc limit 200")]
    @app.put("/api/shared/{id}", status_code=204)
    def share(id: str, b: Share, u: U):
        try: d = json.loads(b.json_)
        except ValueError: d = None
        if not is_trail(d) or d.get("id") != id: raise HTTPException(422, "This is not a Synaptik trail.")
        with pool.connection() as c:
            if c.execute("select count(*) as n from shared_trails where user_id = %s and id <> %s", (u["id"], id)).fetchone()["n"] >= 50: raise HTTPException(409, "You can share up to 50 trails.")
            c.execute("insert into shared_trails (user_id, id, title, data) values (%s, %s, %s, %s) on conflict (user_id, id) do update set title = excluded.title, data = excluded.data, at = now()", (u["id"], id, b.title, Jsonb(d)))
    @app.delete("/api/shared/{id}", status_code=204)
    def unshare(id: str, u: U):
        with pool.connection() as c: c.execute("delete from shared_trails where user_id = %s and id = %s", (u["id"], id))

    # ---------- groups: several people, one trail, no silent overwriting ----------
    def role(c, g: uuid.UUID, u: dict) -> str:
        r = c.execute("select role from group_members where group_id = %s and user_id = %s", (g, u["id"])).fetchone()
        if not r: raise HTTPException(404, "This group was not found.")
        return r["role"]
    @app.get("/api/groups")
    def groups(u: U):
        with pool.connection() as c:
            out = []
            for g in c.execute("select g.id, g.name, m.role from groups g join group_members m on m.group_id = g.id where m.user_id = %s order by g.created", (u["id"],)).fetchall():
                m = c.execute("select u.id, u.name, m.role from group_members m join users u on u.id = m.user_id where group_id = %s order by m.role desc, u.name", (g["id"],)).fetchall(); t = c.execute("select t.id, t.title, t.updated, coalesce(u.name, 'a former member') as by from group_trails t left join users u on u.id = t.saved_by where group_id = %s order by t.updated desc", (g["id"],)).fetchall()
                out.append({"id": str(g["id"]), "name": g["name"], "role": g["role"], "members": [{"id": str(x["id"]), "name": x["name"], "role": x["role"]} for x in m], "trails": [{"id": x["id"], "title": x["title"], "by": x["by"], "updated": x["updated"].isoformat()} for x in t]})
            return out
    @app.post("/api/groups", status_code=201)
    def new_group(b: GroupIn, u: U):
        with pool.connection() as c:
            if c.execute("select count(*) as n from group_members where user_id = %s and role = 'owner'", (u["id"],)).fetchone()["n"] >= 20: raise HTTPException(409, "You can own up to 20 groups.")
            g = c.execute("insert into groups (name) values (%s) returning id", (b.name.strip(),)).fetchone()["id"]; c.execute("insert into group_members values (%s, %s, 'owner')", (g, u["id"])); return {"id": str(g)}
    @app.post("/api/groups/{g}/members", status_code=204)
    def add_member(g: uuid.UUID, b: Member, u: U):
        limit("member:" + str(u["id"]), 30, 60)
        with pool.connection() as c:
            if role(c, g, u) != "owner": raise HTTPException(403, "Only the owner can add members.")
            m = c.execute("select id from users where lower(email) = %s", (b.email.strip().lower(),)).fetchone()
            if not m: raise HTTPException(404, "Nobody with this e-mail has an account here.")
            c.execute("insert into group_members values (%s, %s, %s) on conflict (group_id, user_id) do update set role = excluded.role where group_members.role <> 'owner'", (g, m["id"], b.role))
    @app.delete("/api/groups/{g}/members/{m}", status_code=204)
    def drop_member(g: uuid.UUID, m: uuid.UUID, u: U):
        with pool.connection() as c:
            if role(c, g, u) != "owner" and m != u["id"]: raise HTTPException(403, "Only the owner can remove other members.")
            c.execute("delete from group_members where group_id = %s and user_id = %s and role <> 'owner'", (g, m))
    @app.get("/api/groups/{g}/trails/{id}")
    def get_group_trail(g: uuid.UUID, id: str, u: U):
        with pool.connection() as c:
            role(c, g, u); t = c.execute("select data, rev from group_trails where group_id = %s and id = %s", (g, id)).fetchone()
            if not t: raise HTTPException(404, "This trail was not found.")
            return t
    @app.put("/api/groups/{g}/trails/{id}")
    def put_group_trail(g: uuid.UUID, id: str, b: GroupTrail, u: U):
        if not is_trail(b.data) or b.data.get("id") != id: raise HTTPException(422, "This is not a Synaptik trail.")
        title = str(b.data.get("title", ""))[:500]
        with pool.connection() as c:
            if role(c, g, u) == "reader": raise HTTPException(403, "You can read this group but not change it.")
            if b.rev == 0: r = c.execute("insert into group_trails (group_id, id, title, data, saved_by) values (%s, %s, %s, %s, %s) on conflict do nothing returning rev", (g, id, title, Jsonb(b.data), u["id"])).fetchone()
            else: r = c.execute("update group_trails set title = %s, data = %s, saved_by = %s, updated = now(), rev = rev + 1 where group_id = %s and id = %s and rev = %s returning rev", (title, Jsonb(b.data), u["id"], g, id, b.rev)).fetchone()
            if not r: raise HTTPException(409, "Someone else changed this trail. Export your version, open the group's copy, and add your changes to it.")
            return r

    # ---------- literature ----------
    def paper(x: dict) -> dict:
        t = [str(q) for q in ((x.get("pubTypeList") or {}).get("pubType") or [])]; kind = next((q for w in ("retracted", "retraction", "meta-analysis", "review", "randomized", "preprint") for q in t if w in q.lower()), None); src = x.get("source", "")
        a = [q.strip().rstrip(".") for q in (x.get("authorString") or "").split(",") if q.strip()]; clean = lambda v: re.sub(r"\s+", " ", re.sub(r"</?[a-z][^>]*>", " ", v or "")).strip()
        return {"id": f"pmid:{x['pmid']}" if x.get("pmid") else f"{src}:{x.get('id')}", "pmid": x.get("pmid"), "doi": x.get("doi"), "title": clean(x.get("title")).rstrip("."), "authors": ", ".join(a) if len(a) <= 6 else ", ".join(a[:3]) + f" and {len(a) - 3} others", "journal": ((x.get("journalInfo") or {}).get("journal") or {}).get("isoabbreviation") or ("Preprint" if src == "PPR" else ""), "year": int(x["pubYear"]) if str(x.get("pubYear", "")).isdigit() else None, "abstract": clean(x.get("abstractText")), "source": "Europe PMC", "type": "Preprint" if src == "PPR" else kind, "open": x.get("isOpenAccess") == "Y"}
    @app.get("/api/literature")
    def literature(q: str, req: Request, n: int = 20):
        q = q.strip()[:400]; n = max(1, min(50, n))
        if not q: raise HTTPException(422, "Type some words to search for.")
        k = f"{n}:{q.lower()}"
        with pool.connection() as c: hit = c.execute("select data from literature_cache where q = %s and at > now() - interval '1 day'", (k,)).fetchone()
        if hit: return hit["data"]
        limit("lit:" + ip(req), 60, 10); query = f'DOI:"{q}"' if re.match(r"^10\.\d{4,9}/\S+$", q) else q
        try: r = web.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params={"query": query, "format": "json", "resultType": "core", "pageSize": n}); r.raise_for_status(); j = r.json()
        except (httpx.HTTPError, ValueError): raise HTTPException(502, "Europe PMC did not answer. Try again in a moment.")
        d = {"papers": [paper(x) for x in (j.get("resultList") or {}).get("result", [])], "total": j.get("hitCount", 0), "via": "Europe PMC"}
        with pool.connection() as c: c.execute("delete from literature_cache where at < now() - interval '7 days'"); c.execute("insert into literature_cache (q, data) values (%s, %s) on conflict (q) do update set data = excluded.data, at = now()", (k, Jsonb(d)))
        return d
    @app.get("/api/verify")
    def verify(doi: str, req: Request):
        if not re.match(r"^10\.\d{4,9}/\S+$", doi) or len(doi) > 300: raise HTTPException(422, "This is not a complete DOI.")
        limit("doi:" + ip(req), 60, 10)
        from urllib.parse import quote
        try: r = web.get("https://api.crossref.org/works/" + quote(doi, safe=""), params={"mailto": s.contact_email} if s.contact_email else None)
        except httpx.HTTPError: raise HTTPException(502, "Crossref did not answer. Try again later.")
        if r.status_code == 404: return {"found": False}
        if r.status_code != 200: raise HTTPException(502, "Crossref did not answer. Try again later.")
        m = r.json()["message"]; return {"found": True, "title": (m.get("title") or [""])[0], "retracted": any(re.search("retract|withdraw", x.get("type", ""), re.I) for x in m.get("updated-by", []))}

    # ---------- AI: off without a key, counted before it is spent ----------
    @app.post("/api/ai")
    def ai(b: Ask, u: U):
        if not s.ai_on: raise HTTPException(503, "This server has no AI key yet.")
        with pool.connection() as c:
            if c.execute("select coalesce(sum(tokens), 0) as n from ai_use where day >= date_trunc('month', current_date)").fetchone()["n"] >= s.ai_monthly_tokens: raise HTTPException(429, "This server has reached its AI limit for the month.")
            r = c.execute("insert into ai_use (day, user_id, requests) values (current_date, %s, 1) on conflict (day, user_id) do update set requests = ai_use.requests + 1 where ai_use.requests < %s returning requests", (u["id"], s.ai_daily_per_user)).fetchone()
            if not r or s.ai_daily_per_user < 1: raise HTTPException(429, f"You have used today's {s.ai_daily_per_user} AI requests on this server.")
        try: r = web.post(s.ai_url, timeout=120, headers={"x-api-key": s.ai_key, "anthropic-version": "2023-06-01"}, json={"model": s.ai_model, "max_tokens": 4000, "system": "You help inside Synaptik, a neuroscience learning and research tool. Never invent papers, DOIs, quotations or data. Never give personal medical advice.", "messages": [{"role": "user", "content": b.prompt}]})
        except httpx.HTTPError: raise HTTPException(502, "The AI service did not answer. Try again.")
        if r.status_code != 200: raise HTTPException(502, "The AI service refused the request. The administrator can find the reason in its console.")
        j = r.json(); use = j.get("usage", {}); n = int(use.get("input_tokens", 0)) + int(use.get("output_tokens", 0))
        with pool.connection() as c: c.execute("update ai_use set tokens = tokens + %s where day = current_date and user_id = %s", (n, u["id"]))
        return {"text": "".join(x.get("text", "") for x in j.get("content", []) if x.get("type") == "text"), "sources": [], "model": j.get("model", s.ai_model)}

    # ---------- evidence registry ----------
    def curator(u: dict):
        if u["role"] not in ("curator", "admin"): raise HTTPException(403, "Only curators can do this.")
    @app.get("/api/evidence")
    def evidence():
        with pool.connection() as c: return c.execute("select o.id, condition_code, measure, unit, value::float, low::float, high::float, interval_note, geography_id, period_start, period_end, population, case_definition, method, evidence_class, s.title as source, s.url, s.doi, s.licence from observation o join source s on s.id = o.source_id where status = 'published' order by o.created desc limit 1000").fetchall()
    @app.post("/api/evidence", status_code=201)
    def add_evidence(b: Obs, u: U):
        curator(u)
        try:
            with pool.connection() as c:
                src = c.execute("insert into source (title, url, doi, licence, retrieved_on) values (%s, %s, %s, %s, current_date) returning id", (b.source_title, b.source_url, b.source_doi, b.source_licence)).fetchone()["id"]; d = b.model_dump(exclude={"source_title", "source_url", "source_doi", "source_licence"}) | {"source_id": src, "extracted_by": u["id"]}
                cols = list(d); return {"id": str(c.execute(f"insert into observation ({', '.join(cols)}) values ({', '.join(['%s'] * len(cols))}) returning id", list(d.values())).fetchone()["id"])}
        except errors.CheckViolation as e: raise HTTPException(422, {"national_stays_national": "A national estimate cannot be attached to a region.", "regional_stays_regional": "A regional estimate needs a region.", "a_gap_has_no_number": "A gap carries no number, and every other class needs one."}.get(e.diag.constraint_name or "", "This record breaks an evidence rule."))
        except errors.ForeignKeyViolation: raise HTTPException(422, "This place is not in the registry.")
    @app.post("/api/evidence/{id}/{step}", status_code=204)
    def advance(id: uuid.UUID, step: Literal["check", "publish", "withdraw"], u: U):
        curator(u)
        try:
            with pool.connection() as c:
                o = c.execute("select extracted_by, checked_by from observation where id = %s for update", (id,)).fetchone()
                if not o: raise HTTPException(404, "This record was not found.")
                if step == "check":
                    if o["extracted_by"] == u["id"]: raise HTTPException(403, "A second person has to check this record.")
                    c.execute("update observation set checked_by = %s where id = %s", (u["id"], id))
                elif step == "publish":
                    if u["role"] != "admin": raise HTTPException(403, "Only an administrator can publish.")
                    c.execute("update observation set signed_off_by = %s, status = 'published' where id = %s", (u["id"], id))
                else: c.execute("update observation set status = 'withdrawn' where id = %s", (id,))
        except errors.CheckViolation: raise HTTPException(422, "This record is not complete. It needs a population, a method, a case definition, an uncertainty note and a check by a second person.")

    # ---------- a second opinion on a simulation ----------
    @app.post("/api/simulate/brian2")
    def brian(b: dict[str, float], req: Request, u: U):
        if not brian_ready(): raise HTTPException(503, "Brian 2 is not installed on this server.")
        limit("sim:" + str(u["id"]), 20, 10); lim = {"gNa": (0, 300), "gK": (0, 200), "gL": (0, 5), "I": (-20, 100), "ENa": (0, 100), "EK": (-120, 0), "EL": (-100, 0), "C": (.2, 5)}
        if set(b) != set(lim) or any(not (lo <= b[k] <= hi) for k, (lo, hi) in lim.items()): raise HTTPException(422, "These settings are outside the range that can be checked.")
        from .brian_hh import run
        return run(b)

    if s.static_dir and pathlib.Path(s.static_dir, "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=os.path.join(s.static_dir, "assets")), name="assets"); app.mount("/data", StaticFiles(directory=os.path.join(s.static_dir, "data")), name="data")
        @app.get("/", include_in_schema=False)
        def index(): return FileResponse(os.path.join(s.static_dir, "index.html"), headers={"Cache-Control": "no-cache"})
    return app

def brian_ready() -> bool:
    import importlib.util
    return importlib.util.find_spec("brian2") is not None
