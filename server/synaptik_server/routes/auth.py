"""Accounts: registration, e-mail confirmation, sign-in, sessions, passwords, one-time codes, export and deletion."""
import base64, datetime as dt, hashlib, re, secrets as rnd, uuid
from typing import Any, Literal
from urllib.parse import quote
from fastapi import APIRouter, HTTPException, Request, Response
from psycopg import errors
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from .. import security as sec
from ..core import COOKIE, Core

EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$")
USERNAME = re.compile(r"^[a-z0-9][a-z0-9_-]{2,29}$")
RESERVED = {"admin", "administrator", "synaptik", "support", "help", "api", "moderator", "editor", "system", "root"}


class Register(BaseModel):
    email: str = Field(max_length=254)
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=10, max_length=200)
    username: str | None = Field(default=None, max_length=30)
    role: str = "user"


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)
    remember: bool = True
    code: str | None = Field(default=None, max_length=20)


class Token(BaseModel): token: str = Field(min_length=20, max_length=100)
class Forgot(BaseModel): email: str = Field(max_length=254)
class Reset(BaseModel): token: str = Field(min_length=20, max_length=100); password: str = Field(min_length=10, max_length=200)
class NewPassword(BaseModel): current: str = Field(max_length=200); password: str = Field(min_length=10, max_length=200)
class NewEmail(BaseModel): password: str = Field(max_length=200); email: str = Field(max_length=254)
class Pw(BaseModel): password: str = Field(max_length=200)
class Code(BaseModel): code: str = Field(min_length=6, max_length=20)
class Me(BaseModel): name: str | None = Field(default=None, min_length=1, max_length=80); prefs: dict[str, Any] | None = None; role: str | None = None


def public(u: dict) -> dict:
    return {"id": str(u["id"]), "name": u["name"], "email": u["email"], "role": u["role"], "verified": bool(u["verified"]), "username": u.get("username"), "avatar": str(u["avatar"]) if u.get("avatar") else None,
            "may": sorted(u.get("may", [])), "prefs": u["prefs"], "two_step": u["totp_on"], "since": u["created"].isoformat()}


def routes(core: Core) -> APIRouter:
    r, s, User, Maybe = APIRouter(prefix="/api/auth", tags=["Accounts"]), core.s, core.User, core.Maybe

    def start(c, req: Request, res: Response, uid, remember: bool = True) -> None:
        t = sec.new_token()
        c.execute("delete from sessions where expires < now()")
        c.execute("insert into sessions (token, user_id, expires, agent, remember) values (%s, %s, now() + make_interval(hours => %s), %s, %s)", (sec.token_hash(t), uid, s.session_days * 24 if remember else 12, req.headers.get("user-agent", "")[:200], remember))
        c.execute("insert into active_days values (current_date, %s) on conflict do nothing", (uid,))
        res.set_cookie(COOKIE, t, max_age=s.session_days * 86400 if remember else None, httponly=True, secure=s.secure_cookies, samesite="lax", path="/")

    def load(c, uid) -> dict:
        u = c.execute("select u.*, p.username, p.avatar, array(select permission from role_permissions where role = u.role) as may from users u left join profiles p on p.user_id = u.id where u.id = %s", (uid,)).fetchone()
        u["may"] = set(u["may"]) - set(u["restricted"])
        return u

    def send_link(c, uid, email: str, kind: str, payload: str | None = None) -> None:
        t, hours = sec.new_token(), 2 if kind == "reset" else 48
        c.execute("delete from email_tokens where user_id = %s and kind = %s", (uid, kind))
        c.execute("insert into email_tokens (token, user_id, kind, payload, expires) values (%s, %s, %s, %s, now() + make_interval(hours => %s))", (sec.token_hash(t), uid, kind, payload, hours))
        subject, line = {"verify": ("Confirm your e-mail address", "Open this link to confirm your e-mail address:"), "reset": ("Choose a new password", "Someone asked for a new password for this address. If it was you, open this link:"), "email": ("Confirm your new e-mail address", "Open this link to use this address for your Synaptik account:")}[kind]
        core.mail(c, email, subject, f"{line}\n\n{core.url('account-' + ('reset' if kind == 'reset' else 'confirm') + '-' + t)}\n\nThe link works for {hours} hours, once. If you did not ask for it, ignore this message.")

    def confirm(u: dict, pw: str) -> None:
        core.limit("pw:" + str(u["id"]), 8, 15)
        with core.db() as c:
            h = c.execute("select password from users where id = %s", (u["id"],)).fetchone()["password"]
        if not sec.check_password(pw, h):
            raise HTTPException(403, "The current password is not right.")

    def self_role(c, role: str) -> str:
        if not c.execute("select 1 from roles where id = %s and self_service", (role,)).fetchone():
            raise HTTPException(422, "Choose one of the offered roles.")
        return role

    @r.get("/me")
    def me(u: Maybe):
        """The person who is signed in, or null."""
        return {"user": public(u) if u else None}

    def first_admin(e: str) -> bool:
        """A server can start closed: only the address in ADMIN_EMAIL gets in, and only until there is a super administrator."""
        if not s.admin_email or e != s.admin_email:
            return False
        with core.db() as c:
            return not c.execute("select 1 from users where role = 'superadmin' limit 1").fetchone()

    @r.post("/register", status_code=201)
    def register(b: Register, req: Request, res: Response):
        e = b.email.strip().lower()
        if not core.settings()["registration"]["open"] and not first_admin(e):
            raise HTTPException(403, "This server does not accept new accounts now.")
        core.limit("reg:" + core.ip(req), 10, 60)
        if not EMAIL.match(e):
            raise HTTPException(422, "This e-mail address is not complete.")
        if sec.weak_password(b.password, e, b.name, e.split("@")[0]):
            raise HTTPException(422, "Choose a password that is harder to guess.")
        name = (b.username or "").strip().lower()
        if name and (not USERNAME.match(name) or name in RESERVED):
            raise HTTPException(422, "A username has 3 to 30 small letters, numbers, - or _.")
        h, boss = sec.hash_password(b.password), bool(s.admin_email and e == s.admin_email)
        try:
            with core.db() as c:
                role = "superadmin" if boss else self_role(c, b.role)
                uid = c.execute("insert into users (email, name, password, role) values (%s, %s, %s, %s) returning id", (e, b.name.strip(), h, role)).fetchone()["id"]
                c.execute("insert into profiles (user_id, username) values (%s, %s)", (uid, name or f"person-{uid.hex[:12]}"))
                if s.mail_on:
                    send_link(c, uid, e, "verify")
                core.notify(c, uid, "account", "Welcome to Synaptik", "Start with the example trail, or open the Academy." + (" We sent you a message to confirm your e-mail address." if s.mail_on else ""), "trails-seed-ion-channels")
                start(c, req, res, uid)
                u = load(c, uid)
                if boss:
                    core.audit(u, "first super administrator", f"user:{uid}", req=req, c=c)
        except errors.UniqueViolation as x:
            raise HTTPException(409, "This username is taken." if "username" in (x.diag.constraint_name or "") else "An account with this e-mail exists. Sign in instead.")
        core.count("account", "registered")
        return {"user": public(u)}

    @r.post("/login")
    def login(b: Login, req: Request, res: Response):
        e = b.email.strip().lower()
        core.limit("ip:" + core.ip(req), 30, 15)
        core.limit("login:" + e, 8, 15)
        with core.db() as c:
            u = c.execute("select * from users where lower(email) = %s", (e,)).fetchone()
        if not sec.check_password(b.password, u["password"] if u else sec.DUMMY) or not u:
            raise HTTPException(401, "The e-mail or password is not right.")
        if u["status"] == "suspended":
            raise HTTPException(403, "This account is suspended." + (f" Reason: {u['status_note']}" if u["status_note"] else "") + " Write to the administrator if you think this is a mistake.")
        if u["totp_on"]:
            if not b.code:
                return {"need_code": True}
            code, ok = re.sub(r"[\s-]", "", b.code).lower(), False
            with core.db() as c:
                secret = core.sealer.open(u["totp"], "totp") if u["totp"] else None
                step = sec.check_totp(secret.encode("latin-1"), code, u["totp_step"]) if secret else None
                if step:
                    ok = bool(c.execute("update users set totp_step = %s where id = %s and totp_step < %s returning id", (step, u["id"], step)).fetchone())
                else:
                    ok = bool(c.execute("update users set recovery = array_remove(recovery, %s) where id = %s and %s = any(recovery) returning id", (k := hashlib.sha256(code.encode()).hexdigest(), u["id"], k)).fetchone())
            if not ok:
                raise HTTPException(401, "This code is not right, or it was used already.")
        with core.db() as c:
            c.execute("delete from attempts where key = %s", ("login:" + e,))
            start(c, req, res, u["id"], b.remember)
            u = load(c, u["id"])
            if "admin.enter" in u["may"]:
                core.audit(u, "signed in", f"user:{u['id']}", req=req, c=c)
        return {"user": public(u)}

    @r.post("/logout", status_code=204)
    def logout(req: Request, res: Response):
        if t := req.cookies.get(COOKIE):
            with core.db() as c:
                c.execute("delete from sessions where token = %s", (sec.token_hash(t),))
        res.delete_cookie(COOKIE, path="/")

    # ---------- e-mail links ----------
    def use_token(c, t: str, kinds: list[str]) -> dict:
        x = c.execute("update email_tokens set used = now() where token = %s and kind = any(%s) and used is null and expires > now() returning user_id, kind, payload", (sec.token_hash(t), kinds)).fetchone()
        if not x:
            raise HTTPException(410, "This link was used already or is too old. Ask for a new one.")
        return x

    @r.post("/confirm")
    def confirm_email(b: Token, req: Request):
        core.limit("tok:" + core.ip(req), 30, 15)
        try:
            with core.db() as c:
                x = use_token(c, b.token, ["verify", "email"])
                if x["kind"] == "email":
                    c.execute("update users set email = %s, verified = now() where id = %s", (x["payload"], x["user_id"]))
                else:
                    c.execute("update users set verified = now() where id = %s", (x["user_id"],))
                core.notify(c, x["user_id"], "account", "Your e-mail address is confirmed")
        except errors.UniqueViolation:
            raise HTTPException(409, "Another account uses this address now.")
        return {"confirmed": True}

    @r.post("/confirm/again", status_code=204)
    def again(u: User):
        if u["verified"]:
            raise HTTPException(409, "Your address is confirmed already.")
        if not s.mail_on:
            raise HTTPException(503, "This server cannot send e-mail yet. An administrator can confirm your address by hand.")
        core.limit("mail:" + str(u["id"]), 4, 60)
        with core.db() as c:
            send_link(c, u["id"], u["email"], "verify")

    @r.post("/forgot", status_code=202)
    def forgot(b: Forgot, req: Request):
        """Always gives the same answer, so nobody can find out who has an account."""
        if not s.mail_on:
            raise HTTPException(503, "This server cannot send e-mail yet. Ask its administrator for help.")
        core.limit("forgot:" + core.ip(req), 6, 60)
        with core.db() as c:
            u = c.execute("select id, email from users where lower(email) = %s and status = 'active'", (b.email.strip().lower(),)).fetchone()
            if u and c.execute("select count(*) as n from email_tokens where user_id = %s and kind = 'reset' and expires > now() + interval '1 hour 55 minutes'", (u["id"],)).fetchone()["n"] == 0:
                send_link(c, u["id"], u["email"], "reset")
        return {"sent": "If an account uses this address, a message is on its way."}

    @r.post("/reset", status_code=204)
    def reset(b: Reset, req: Request):
        core.limit("tok:" + core.ip(req), 30, 15)
        if sec.weak_password(b.password):
            raise HTTPException(422, "Choose a password that is harder to guess.")
        h = sec.hash_password(b.password)
        with core.db() as c:
            x = use_token(c, b.token, ["reset"])
            c.execute("update users set password = %s, verified = coalesce(verified, now()) where id = %s", (h, x["user_id"]))
            c.execute("delete from sessions where user_id = %s", (x["user_id"],))
            core.notify(c, x["user_id"], "account", "Your password was changed", "All devices were signed out. If this was not you, write to the administrator at once.")

    # ---------- changing an account ----------
    @r.patch("/me")
    def change(b: Me, u: User):
        with core.db() as c:
            if b.name is not None:
                c.execute("update users set name = %s where id = %s", (b.name.strip() or u["name"], u["id"]))
            if b.prefs is not None:
                allowed = {k: b.prefs[k] for k in ("notify", "dashboard", "settings") if k in b.prefs}
                if len(str(allowed)) > 20000:
                    raise HTTPException(413, "These preferences are too long.")
                c.execute("update users set prefs = prefs || %s where id = %s", (Jsonb(allowed), u["id"]))
            if b.role is not None:
                if not c.execute("select 1 from roles where id = %s and self_service", (u["role"],)).fetchone():
                    raise HTTPException(403, "Your role is given by an administrator.")
                c.execute("update users set role = %s where id = %s", (self_role(c, b.role), u["id"]))
            return {"user": public(load(c, u["id"]))}

    @r.post("/password", status_code=204)
    def password(b: NewPassword, u: User, req: Request, res: Response):
        confirm(u, b.current)
        if sec.weak_password(b.password, u["email"], u["name"]):
            raise HTTPException(422, "Choose a password that is harder to guess.")
        h = sec.hash_password(b.password)
        with core.db() as c:
            c.execute("update users set password = %s where id = %s", (h, u["id"]))
            c.execute("delete from sessions where user_id = %s", (u["id"],))
            core.notify(c, u["id"], "account", "Your password was changed", "Other devices were signed out.")
            start(c, req, res, u["id"])

    @r.post("/email", status_code=202)
    def email(b: NewEmail, u: User):
        confirm(u, b.password)
        e = b.email.strip().lower()
        if not EMAIL.match(e):
            raise HTTPException(422, "This e-mail address is not complete.")
        if not s.mail_on:
            raise HTTPException(503, "This server cannot send e-mail yet, so an address cannot be changed.")
        with core.db() as c:
            if not c.execute("select 1 from users where lower(email) = %s", (e,)).fetchone():
                send_link(c, u["id"], e, "email", e)
        return {"sent": "Open the link in the message we sent to the new address."}

    @r.get("/sessions")
    def sessions(u: User):
        with core.db() as c:
            return [{"id": str(x["id"]), "device": device(x["agent"]), "started": x["created"].isoformat(), "seen": x["last_seen"].isoformat(), "expires": x["expires"].isoformat(), "this": x["id"] == u["session"]} for x in c.execute("select id, agent, created, last_seen, expires from sessions where user_id = %s and expires > now() order by last_seen desc", (u["id"],))]

    @r.delete("/sessions/{id}", status_code=204)
    def end_session(id: uuid.UUID, u: User):
        with core.db() as c:
            c.execute("delete from sessions where id = %s and user_id = %s", (id, u["id"]))

    @r.delete("/sessions", status_code=204)
    def end_others(u: User):
        with core.db() as c:
            c.execute("delete from sessions where user_id = %s and id <> %s", (u["id"], u["session"]))

    # ---------- two-step sign-in ----------
    @r.post("/two-step/start")
    def two_start(b: Pw, u: User):
        confirm(u, b.password)
        if not core.sealer.ready:
            raise HTTPException(503, "This server has no SECRET_KEY, so two-step sign-in cannot be used yet.")
        if u["totp_on"]:
            raise HTTPException(409, "Two-step sign-in is on already.")
        key = rnd.token_bytes(20)
        with core.db() as c:
            c.execute("update users set totp = %s where id = %s", (core.sealer.seal(key.decode("latin-1"), "totp"), u["id"]))
        k = base64.b32encode(key).decode()
        site = core.settings()["site"]["name"]
        return {"key": k, "link": f"otpauth://totp/{quote(site)}:{quote(u['email'])}?secret={k}&issuer={quote(site)}"}

    @r.post("/two-step/finish")
    def two_finish(b: Code, u: User, req: Request):
        core.limit("two:" + str(u["id"]), 10, 15)
        with core.db() as c:
            x = c.execute("select totp, totp_on from users where id = %s", (u["id"],)).fetchone()
            key = core.sealer.open(x["totp"], "totp") if x["totp"] and not x["totp_on"] else None
            step = sec.check_totp(key.encode("latin-1"), re.sub(r"\s", "", b.code)) if key else None
            if not step:
                raise HTTPException(422, "This code is not right. Check the clock on your phone and try the newest code.")
            codes = [f"{rnd.token_hex(2)}-{rnd.token_hex(2)}-{rnd.token_hex(2)}" for _ in range(8)]
            c.execute("update users set totp_on = true, totp_step = %s, recovery = %s where id = %s", (step, [hashlib.sha256(q.replace("-", "").encode()).hexdigest() for q in codes], u["id"]))
            core.audit(u, "turned on two-step sign-in", f"user:{u['id']}", req=req, c=c)
        return {"recovery": codes}

    @r.delete("/two-step", status_code=204)
    def two_off(b: Pw, u: User, req: Request):
        confirm(u, b.password)
        with core.db() as c:
            c.execute("update users set totp_on = false, totp = null, recovery = '{}' where id = %s", (u["id"],))
            core.audit(u, "turned off two-step sign-in", f"user:{u['id']}", req=req, c=c)

    # ---------- a person's own data ----------
    @r.get("/export")
    def export(u: User, res: Response):
        core.limit("export:" + str(u["id"]), 6, 60)
        q = {"account": "select id, email, name, role, verified, created, prefs from users where id = %s", "profile": "select username, bio, affiliation, research, learning, links, public, show, portfolio from profiles where user_id = %s", "work": "select id, kind, title, updated, data from items where user_id = %s",
             "shared_trails": "select id, title, status, at from shared_trails where user_id = %s", "projects": "select p.id, p.title, p.question, p.doc, m.role from projects p join project_members m on m.project_id = p.id where m.user_id = %s", "comments": "select target, body, created from comments where user_id = %s",
             "files": "select id, name, mime, size, created from files where owner = %s", "courses": "select course_id, started, finished from enrollments where user_id = %s", "certificates": "select code, course_title, issued from certificates where user_id = %s", "notifications": "select kind, title, body, created from notifications where user_id = %s", "ai_use": "select day, requests, tokens from ai_use where user_id = %s"}
        with core.db() as c:
            out = {k: c.execute(v, (u["id"],)).fetchall() for k, v in q.items()}
        res.headers["Content-Disposition"] = 'attachment; filename="synaptik-my-data.json"'
        return {"made": dt.datetime.now(dt.timezone.utc), **out}

    @r.delete("/account", status_code=204)
    def delete_account(b: Pw, u: User, req: Request, res: Response):
        confirm(u, b.password)
        with core.db() as c:
            erase(core, c, u["id"])
            core.audit(u, "deleted own account", f"user:{u['id']}", req=req, c=c)
        res.delete_cookie(COOKIE, path="/")
    return r


def erase(core: Core, c, uid) -> None:
    """Removes a person and their private work. Groups, projects and institutions with other members go to one of them."""
    if c.execute("select role from users where id = %s", (uid,)).fetchone()["role"] == "superadmin" and c.execute("select count(*) as n from users where role = 'superadmin' and status = 'active' and id <> %s", (uid,)).fetchone()["n"] == 0:
        raise HTTPException(409, "This is the last super administrator. Give this role to someone else first.")
    for table, key in (("groups", "group_id"), ("projects", "project_id"), ("orgs", "org_id")):
        members = {"groups": "group_members", "projects": "project_members", "orgs": "org_members"}[table]
        c.execute(f"delete from {table} t where exists (select 1 from {members} m where m.{key} = t.id and m.user_id = %s and m.role = 'owner') and not exists (select 1 from {members} m where m.{key} = t.id and m.user_id <> %s)", (uid, uid))
        c.execute(f"update {members} set role = 'owner' where ({key}, user_id) in (select distinct on (m.{key}) m.{key}, m.user_id from {members} m join {members} o on o.{key} = m.{key} and o.user_id = %s and o.role = 'owner' where m.user_id <> %s and not exists (select 1 from {members} x where x.{key} = m.{key} and x.role = 'owner' and x.user_id <> %s) order by m.{key}, m.role)", (uid, uid, uid))
    c.execute("update observation set extracted_by = null where extracted_by = %s and status <> 'published'", (uid,))
    try:
        c.execute("delete from users where id = %s", (uid,))
    except errors.ForeignKeyViolation:
        raise HTTPException(409, "This person signed published evidence. Withdraw those records or let another editor sign them first.")


def device(agent: str) -> str:
    a = agent.lower()
    system = next((n for k, n in (("android", "Android"), ("iphone", "iPhone"), ("ipad", "iPad"), ("windows", "Windows"), ("mac os", "Mac"), ("linux", "Linux")) if k in a), "Unknown device")
    browser = next((n for k, n in (("edg/", "Edge"), ("firefox", "Firefox"), ("opr/", "Opera"), ("chrome", "Chrome"), ("safari", "Safari")) if k in a), "")
    return f"{browser} on {system}" if browser else system


__all__ = ["routes", "erase", "Literal"]
