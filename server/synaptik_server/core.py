"""What every part of the server shares: database, settings, people and permissions, limits, audit log, notifications."""
import datetime as dt, hashlib, json, re, threading, time, traceback, uuid
from typing import Annotated, Any
import httpx
from fastapi import Depends, HTTPException, Request
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from . import security as sec
from .config import Settings

COOKIE = "synaptik_session"
LABS = ["atlas", "simulator", "discovery", "research", "neuromap", "academy", "trails", "community"]
PUBLIC_PATHS = ("/api/health", "/api/site", "/api/auth/", "/api/admin/")


def default_settings(s: Settings) -> dict[str, dict]:
    return {
        "site": {"name": "Synaptik", "tagline": "Explore. Simulate. Discover.", "contact": s.contact_email, "links": [], "logo": None},
        "registration": {"open": s.open_registration, "verify_to_publish": True},
        "maintenance": {"on": False, "message": "Synaptik is being updated. Please come back in a few minutes."},
        "labs": {k: {"on": True, "sign_in": False, "note": ""} for k in LABS},
        "features": {"comments": True, "ai": True, "molecules": True, "treatments": True, "certificates": True, "cloud_simulation": True, "collaboration_requests": True},
        "moderation": {"review_trails": True, "review_projects": True},
        "ai": {"provider": "anthropic", "model": s.ai_model, "url": s.ai_url, "max_tokens": 4000, "daily_per_user": s.ai_daily_per_user, "monthly_tokens": s.ai_monthly_tokens, "per_minute": 6, "price_in": 0, "price_out": 0},
        "theme": {"accent": ""},
        "limits": {"file_quota_mb": s.file_quota_mb},
    }


class Core:
    def __init__(self, s: Settings, pool: ConnectionPool, web: httpx.Client):
        self.s, self.pool, self.web, self.sealer = s, pool, web, sec.Sealer(s.secret_key)
        self.defaults = default_settings(s)
        self._settings: tuple[float, dict] = (0, {})
        self._stats: dict[tuple[str, str], list[float]] = {}
        self._usage: dict[tuple[str, str], int] = {}
        self._lock = threading.Lock()
        self._flushed = time.monotonic()

    def db(self):
        return self.pool.connection()

    # ---------- settings ----------
    def settings(self) -> dict[str, dict]:
        at, v = self._settings
        if not v or time.monotonic() - at > 5:
            with self.db() as c:
                saved = {r["key"]: r["value"] for r in c.execute("select key, value from settings")}
            v = {k: _merge(d, saved.get(k)) for k, d in self.defaults.items()}
            self._settings = (time.monotonic(), v)
        return v

    def save_setting(self, c, key: str, value: dict, who) -> None:
        c.execute("insert into settings (key, value, updated_by) values (%s, %s, %s) on conflict (key) do update set value = excluded.value, updated_by = excluded.updated_by, updated = now()", (key, Jsonb(value), who))
        self._settings = (0, {})

    def secret(self, name: str) -> str | None:
        with self.db() as c:
            r = c.execute("select sealed from secrets where name = %s", (name,)).fetchone()
        return self.sealer.open(r["sealed"], name) if r else None

    # ---------- who is asking ----------
    def ip(self, req: Request) -> str:
        f = req.headers.get("x-forwarded-for") if self.s.behind_proxy else None
        return (f.split(",")[-1].strip() if f else req.client.host if req.client else "?")[:60]

    def user_or_none(self, req: Request) -> dict | None:
        if hasattr(req.state, "user"):
            return req.state.user
        t, u = req.cookies.get(COOKIE), None
        if t:
            with self.db() as c:
                u = c.execute("""select u.id, u.name, u.email, u.role, u.status, u.verified, u.prefs, u.restricted, u.totp_on, u.last_seen, u.created, s.id as session, r.rank, p.username, p.avatar,
                    array(select permission from role_permissions where role = u.role) as may from sessions s join users u on u.id = s.user_id join roles r on r.id = u.role left join profiles p on p.user_id = u.id
                    where s.token = %s and s.expires > now()""", (sec.token_hash(t),)).fetchone()
                if u and u["status"] == "suspended":
                    c.execute("delete from sessions where user_id = %s", (u["id"],))
                    u = None
                if u and (not u["last_seen"] or (dt.datetime.now(dt.timezone.utc) - u["last_seen"]).total_seconds() > 300):
                    c.execute("update users set last_seen = now() where id = %s", (u["id"],))
                    c.execute("update sessions set last_seen = now() where id = %s", (u["session"],))
                    c.execute("insert into active_days values (current_date, %s) on conflict do nothing", (u["id"],))
            if u:
                u["may"] = set(u["may"]) - set(u["restricted"])
        req.state.user = u
        return u

    def user(self, req: Request) -> dict:
        u = self.user_or_none(req)
        if not u:
            raise HTTPException(401, "Sign in first.")
        return u

    def need(self, *permissions: str):
        """A dependency that lets a request through only when the person has every named permission."""
        def check(req: Request) -> dict:
            u = self.user(req)
            for p in permissions:
                if p not in u["may"]:
                    self.audit(u, "refused", req.url.path, result="refused", req=req)
                    raise HTTPException(403, "Your account does not have permission for this.")
            return u
        return Depends(check)

    @property
    def User(self):
        return Annotated[dict, Depends(self.user)]

    @property
    def Maybe(self):
        return Annotated[dict | None, Depends(self.user_or_none)]

    def lab_open(self, lab: str, u: dict | None) -> None:
        """Refuses when an administrator has switched this laboratory off, or keeps it for people who are signed in."""
        v = self.settings()["labs"].get(lab, {})
        if u and "labs.preview" in u["may"]:
            return
        if not v.get("on", True):
            raise HTTPException(403, "This part of Synaptik is switched off for now.")
        if v.get("sign_in") and not u:
            raise HTTPException(401, "Sign in to use this part of Synaptik.")

    def feature(self, name: str) -> None:
        if not self.settings()["features"].get(name, True):
            raise HTTPException(403, "This feature is switched off on this server.")

    def verified(self, u: dict) -> None:
        if self.s.mail_on and self.settings()["registration"]["verify_to_publish"] and not u["verified"]:
            raise HTTPException(403, "Confirm your e-mail address first. You can ask for a new message under Account.")

    # ---------- limits ----------
    def limit(self, key: str, n: int, minutes: int) -> None:
        with self.db() as c:
            c.execute("select pg_advisory_xact_lock(hashtext(%s))", (key,))
            k = c.execute("select count(*) as n from attempts where key = %s and at > now() - make_interval(mins => %s)", (key, minutes)).fetchone()["n"]
            if k < n:
                c.execute("insert into attempts (key) values (%s)", (key,))
                return
        raise HTTPException(429, "Too many attempts. Wait a few minutes and try again.")

    # ---------- audit log: each entry carries the fingerprint of the one before it ----------
    def audit(self, u: dict | None, action: str, target: str = "", before: Any = None, after: Any = None, result: str = "done", req: Request | None = None, c=None) -> None:
        r = {"path": req.url.path, "method": req.method, "from": hashlib.sha256((self.ip(req) + self.s.secret_key).encode()).hexdigest()[:12]} if req else {}
        # Entries can never be changed, so they hold the names of the team only. Other people are shown by their account while it exists.
        name = (u["name"] if "admin.enter" in u.get("may", ()) else "a person") if u else "the server"
        row = json.loads(json.dumps([str(u["id"]) if u else None, name, action, target, before, after, result, r], default=str))

        def write(c):
            c.execute("select pg_advisory_xact_lock(74211)")
            last = c.execute("select hash from audit_log order by n desc limit 1").fetchone()
            prev = last["hash"] if last else "0" * 64
            c.execute("insert into audit_log (who, who_name, action, target, before, after, result, request, previous, hash) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                      (row[0], name, action, target, Jsonb(row[4]) if row[4] is not None else None, Jsonb(row[5]) if row[5] is not None else None, result, Jsonb(r), prev, audit_hash(prev, row)))
        if c is not None:
            write(c)
        else:
            with self.db() as own:
                write(own)

    def check_audit(self) -> dict:
        prev, n = "0" * 64, 0
        with self.db() as c:
            for r in c.execute("select n, who, who_name, action, target, before, after, result, request, previous, hash from audit_log order by n"):
                row = json.loads(json.dumps([str(r["who"]) if r["who"] else None, r["who_name"], r["action"], r["target"], r["before"], r["after"], r["result"], r["request"]], default=str))
                if r["previous"] != prev or r["hash"] != audit_hash(prev, row):
                    return {"ok": False, "entries": n, "broken_at": r["n"]}
                prev, n = r["hash"], n + 1
        return {"ok": True, "entries": n}

    # ---------- telling people things ----------
    def notify(self, c, user_id, kind: str, title: str, body: str = "", link: str = "") -> None:
        """kind: account, invitation, research, community, course, announcement. People choose which kinds they want, except account."""
        u = c.execute("select email, name, prefs, verified from users where id = %s and status = 'active'", (user_id,)).fetchone()
        if not u:
            return
        want = (u["prefs"].get("notify") or {}).get(kind, {"app": True, "mail": kind in ("invitation", "account")})
        if want.get("app", True) or kind == "account":
            c.execute("insert into notifications (user_id, kind, title, body, link) values (%s, %s, %s, %s, %s)", (user_id, kind, title[:300], body[:1000], link[:300]))
        if want.get("mail") and u["verified"] and self.s.mail_on:
            self.mail(c, u["email"], title, f"Hello {u['name']},\n\n{body or title}\n\n{self.url(link)}\n\nYou can choose which messages you get in your account settings.")

    def mail(self, c, to: str, subject: str, text: str) -> None:
        c.execute("insert into jobs (kind, payload) values ('mail', %s)", (Jsonb({"to": to, "subject": subject, "text": text}),))

    def url(self, route: str = "") -> str:
        return (self.s.site_url.rstrip("/") or "http://localhost:8000") + "/" + (("#" + route) if route else "")

    # ---------- counting: no names, no addresses ----------
    def count(self, area: str, what: str, n: int = 1) -> None:
        with self._lock:
            self._usage[(area[:40], what[:60])] = self._usage.get((area[:40], what[:60]), 0) + n

    def time_request(self, route: str, status: int, ms: float) -> None:
        hour = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat()
        with self._lock:
            x = self._stats.setdefault((hour, route[:120]), [0, 0, 0, 0])
            x[0] += 1; x[1] += status >= 500; x[2] += ms; x[3] = max(x[3], ms)
            due = time.monotonic() - self._flushed > 20
        if due:
            self.flush()

    def flush(self) -> None:
        with self._lock:
            stats, usage, self._stats, self._usage, self._flushed = self._stats, self._usage, {}, {}, time.monotonic()
        if not stats and not usage:
            return
        with self.db() as c:
            for (h, r), (n, e, ms, slow) in sorted(stats.items()):
                c.execute("insert into api_stats values (%s, %s, %s, %s, %s, %s) on conflict (hour, route) do update set n = api_stats.n + excluded.n, errors = api_stats.errors + excluded.errors, ms = api_stats.ms + excluded.ms, slowest = greatest(api_stats.slowest, excluded.slowest)", (h, r, n, e, ms, slow))
            for (a, w), n in sorted(usage.items()):
                c.execute("insert into usage_counts values (current_date, %s, %s, %s) on conflict (day, area, what) do update set n = usage_counts.n + excluded.n", (a, w, n))

    def error(self, place: str, e: BaseException | str) -> str:
        """Keeps one line per kind of error. Values from the request are never stored."""
        if isinstance(e, BaseException):
            tb = traceback.extract_tb(e.__traceback__)
            own = [f for f in tb if "synaptik_server" in f.filename] or tb[-1:]
            msg = f"{type(e).__name__} in {own[-1].name}, line {own[-1].lineno}" if own else type(e).__name__
        else:
            msg = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "(e-mail)", e)[:300]
        key = hashlib.sha256((place + msg).encode()).hexdigest()[:16]
        try:
            with self.db() as c:
                c.execute("insert into error_log (id, place, message) values (%s, %s, %s) on conflict (id) do update set n = error_log.n + 1, last_seen = now(), solved = false", (key, place[:120], msg))
        except Exception:
            pass
        return key

    # ---------- repeating a request does not repeat its effect ----------
    def once(self, c, u: dict, req: Request, make) -> Any:
        k = (req.headers.get("idempotency-key") or "")[:100]
        if not k:
            return make()
        k = f"{req.method} {req.url.path} {k}"[:250]
        c.execute("select pg_advisory_xact_lock(hashtext(%s))", (str(u["id"]) + k,))
        old = c.execute("select response from idempotency where user_id = %s and key = %s", (u["id"], k)).fetchone()
        if old:
            return old["response"]
        r = make()
        c.execute("insert into idempotency (user_id, key, response) values (%s, %s, %s)", (u["id"], k, Jsonb(json.loads(json.dumps(r, default=str)))))
        return r


def audit_hash(prev: str, row: list) -> str:
    return hashlib.sha256((prev + json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":"))).encode()).hexdigest()


def _merge(default: dict, saved: Any) -> dict:
    if not isinstance(saved, dict):
        return json.loads(json.dumps(default))
    return {k: _merge(v, saved.get(k)) if isinstance(v, dict) else saved.get(k, v) for k, v in default.items()}


def page(n: int, size: int = 50) -> tuple[int, int]:
    return size, max(0, min(n, 2000)) * size


def like(q: str) -> str:
    return "%" + q.strip()[:100].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def as_uuid(x: str) -> uuid.UUID:
    try:
        return uuid.UUID(x)
    except ValueError:
        raise HTTPException(404, "This was not found.")
