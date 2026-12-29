"""The control center. Every function checks permission on the server and writes to the audit log."""
import datetime as dt, json, os, re, time, uuid
from typing import Any, Literal
import httpx
from fastapi import APIRouter, HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from .. import jobs
from ..core import LABS, Core, like, page
from . import ai as ai_routes, files
from .auth import erase
from .discover import brian_ready

STARTED = time.time()


class RoleIn(BaseModel): role: str
class Suspend(BaseModel): note: str = Field(min_length=3, max_length=1000)
class Restrict(BaseModel): restricted: list[str] = Field(max_length=40); ai_daily: int | None = Field(default=None, ge=0, le=10_000)
class Confirm(BaseModel): confirm: str
class Permissions(BaseModel): permissions: list[str] = Field(max_length=60)
class Decide(BaseModel): decision: Literal["approved", "rejected", "hidden"]; note: str = Field(default="", max_length=2000)
class Handle(BaseModel): status: Literal["upheld", "dismissed"]; note: str = Field(default="", max_length=2000)
class Hide(BaseModel): hide: bool; note: str = Field(default="", max_length=2000)
class Feature(BaseModel): featured: bool
class Verify(BaseModel): verified: bool; note: str = Field(default="", max_length=1000)
class Setting(BaseModel): value: dict[str, Any]
class Key(BaseModel): key: str = Field(min_length=8, max_length=500)
class Announce(BaseModel): title: str = Field(min_length=3, max_length=200); body: str = Field(default="", max_length=1000); link: str = Field(default="", max_length=200, pattern=r"^[A-Za-z0-9-]*$")


def routes(core: Core) -> APIRouter:
    r, need = APIRouter(prefix="/api/admin"), core.need
    iso = lambda x: x.isoformat() if x else None

    # ---------- overview ----------
    @r.get("/overview", tags=["Control center"])
    def overview(u: dict = need("admin.enter")):
        core.flush()
        with core.db() as c:
            one = lambda q: c.execute(q).fetchone()["n"]
            n = {"users": one("select count(*) as n from users"), "active_today": one("select count(*) as n from active_days where day = current_date"), "active_30": one("select count(distinct user_id) as n from active_days where day > current_date - 30"), "new_7": one("select count(*) as n from users where created > now() - interval '7 days'"), "new_before_7": one("select count(*) as n from users where created between now() - interval '14 days' and now() - interval '7 days'"),
                 "projects": one("select count(*) as n from projects"), "trails": one("select count(*) as n from shared_trails where status = 'approved'"), "simulations": one("select count(*) as n from simulation_runs"), "enrollments": one("select count(*) as n from enrollments"), "lessons_finished": one("select count(*) as n from lesson_progress"), "datasets": one("select count(*) as n from datasets where status = 'published'"), "publications": one("select count(*) as n from publications p where exists (select 1 from citations q join shared_trails t on t.user_id = q.user_id and t.id = q.trail_id and t.status = 'approved' where q.publication_id = p.id)"),
                 "ai_month": one("select coalesce(sum(requests), 0)::int as n from ai_use where day >= date_trunc('month', current_date)"), "requests_24h": one("select coalesce(sum(n), 0)::int as n from api_stats where hour > now() - interval '24 hours'"), "errors_24h": one("select coalesce(sum(errors), 0)::int as n from api_stats where hour > now() - interval '24 hours'")}
            wait = {"trails": one("select count(*) as n from shared_trails where status = 'pending'"), "projects": one("select count(*) as n from projects where review = 'pending'"), "reports": one("select count(*) as n from reports where status = 'open'"), "courses_science": one("select count(*) as n from courses where status = 'science_review'"), "courses_editorial": one("select count(*) as n from courses where status = 'editorial_review'"), "texts": one("select count(*) as n from content where status in ('science_review','editorial_review')"), "datasets": one("select count(*) as n from datasets where status = 'submitted'"), "records": one("select count(*) as n from observation where status = 'draft' and checked_by is null and dataset_id is not null"), "institutions": one("select count(*) as n from orgs where verified is null and kind = 'institution' and public")}
            growth = c.execute("select d::date as day, (select count(*) from users where created < d + interval '1 day')::int as total, (select count(*) from users where created >= d and created < d + interval '1 day')::int as new from generate_series(current_date - 29, current_date, '1 day') d").fetchall()
            recent = [] if "audit.view" not in u["may"] else [{"at": iso(x["at"]), "who": x["who_name"], "action": x["action"], "target": x["target"], "result": x["result"]} for x in c.execute("select l.at, coalesce(u.name, l.who_name) as who_name, l.action, l.target, l.result from audit_log l left join users u on u.id = l.who order by l.n desc limit 12")]
            nm = c.execute("select status, count(*) as n from datasets where topic = 'neuromap' group by status").fetchall()
        return {"counts": n, "waiting": wait, "growth": [{"day": str(g["day"]), "total": g["total"], "new": g["new"]} for g in growth], "recent": recent, "neuromap": {x["status"]: x["n"] for x in nm}, "jobs": jobs.state(core), "ai_on": ai_routes.ready(core)}

    # ---------- users ----------
    @r.get("/users", tags=["Users"])
    def users(q: str = "", role: str = "", status: str = "", verified: str = "", sort: Literal["new", "name", "seen"] = "new", at: int = 0, u: dict = need("users.view")):
        n, off = page(at, 40)
        order = {"new": "u.created desc", "name": "lower(u.name)", "seen": "u.last_seen desc nulls last"}[sort]
        with core.db() as c:
            l = c.execute(f"select u.id, u.name, u.email, u.role, r.name as role_name, u.status, u.verified, u.created, u.last_seen, p.username, count(*) over () as total from users u join roles r on r.id = u.role left join profiles p on p.user_id = u.id where (u.name ilike %(q)s or u.email ilike %(q)s or p.username ilike %(q)s) and (%(r)s = '' or u.role = %(r)s) and (%(s)s = '' or u.status = %(s)s) and (%(v)s = '' or (u.verified is not null) = (%(v)s = 'yes')) order by {order} limit {n} offset {off}", {"q": like(q), "r": role, "s": status, "v": verified}).fetchall()
        return {"total": l[0]["total"] if l else 0, "users": [{**{k: x[k] for k in ("name", "email", "role", "role_name", "status", "username")}, "id": str(x["id"]), "verified": bool(x["verified"]), "created": iso(x["created"]), "seen": iso(x["last_seen"])} for x in l]}

    def target(c, id: uuid.UUID, u: dict) -> dict:
        t = c.execute("select u.*, r.rank from users u join roles r on r.id = u.role where u.id = %s for update of u", (id,)).fetchone()
        if not t:
            raise HTTPException(404, "This person was not found.")
        if t["id"] != u["id"] and t["rank"] >= u["rank"] and u["role"] != "superadmin":
            raise HTTPException(403, "You can only manage people whose role is below yours.")
        return t

    def last_boss(c, t: dict) -> None:
        if t["role"] == "superadmin" and c.execute("select count(*) as n from users where role = 'superadmin' and status = 'active' and id <> %s", (t["id"],)).fetchone()["n"] == 0:
            raise HTTPException(409, "This is the last super administrator.")

    @r.get("/users/{id}", tags=["Users"])
    def user(id: uuid.UUID, u: dict = need("users.view")):
        """Counts and account state. The private work of a person is not shown to administrators."""
        with core.db() as c:
            t = c.execute("select u.*, r.name as role_name, p.username, p.public from users u join roles r on r.id = u.role left join profiles p on p.user_id = u.id where u.id = %s", (id,)).fetchone()
            if not t:
                raise HTTPException(404, "This person was not found.")
            k = c.execute("select (select count(*) from items where user_id = %(u)s) as items, (select count(*) from shared_trails where user_id = %(u)s) as shared, (select count(*) from project_members where user_id = %(u)s) as projects, (select count(*) from comments where user_id = %(u)s) as comments, (select coalesce(sum(size), 0)::bigint from files where owner = %(u)s) as file_bytes, (select count(*) from sessions where user_id = %(u)s and expires > now()) as sessions, (select coalesce(sum(requests), 0)::int from ai_use where user_id = %(u)s and day >= date_trunc('month', current_date)) as ai_month", {"u": id}).fetchone()
            m = [{"action": x["action"], "note": x["note"], "by": x["name"], "at": iso(x["at"])} for x in c.execute("select m.action, m.note, m.at, u.name from moderation m left join users u on u.id = m.by_user where about_user = %s order by m.id desc limit 100", (id,))]
        return {**{q: t[q] for q in ("name", "email", "role", "role_name", "status", "status_note", "username", "public", "restricted", "ai_daily")}, "id": str(t["id"]), "verified": iso(t["verified"]), "two_step": t["totp_on"], "created": iso(t["created"]), "seen": iso(t["last_seen"]), "counts": k, "history": m}

    def note(c, about, action: str, text: str, u: dict) -> None:
        c.execute("insert into moderation (target, about_user, action, note, by_user) values (%s, %s, %s, %s, %s)", (f"user:{about}", about, action, text, u["id"]))

    @r.put("/users/{id}/role", status_code=204, tags=["Users"])
    def role(id: uuid.UUID, b: RoleIn, req: Request, u: dict = need("users.roles")):
        with core.db() as c:
            t = target(c, id, u); x = c.execute("select rank from roles where id = %s", (b.role,)).fetchone()
            if not x:
                raise HTTPException(422, "This role does not exist.")
            if u["role"] != "superadmin" and x["rank"] >= u["rank"]:
                raise HTTPException(403, "You can only give roles below your own.")
            if b.role != "superadmin":
                last_boss(c, t)
            c.execute("update users set role = %s where id = %s", (b.role, id))
            note(c, id, f"role: {t['role']} to {b.role}", "", u)
            core.notify(c, id, "account", "Your role changed", f"Your role is now: {b.role}.")
            core.audit(u, "role changed", f"user:{id}", before={"role": t["role"]}, after={"role": b.role}, req=req, c=c)

    @r.post("/users/{id}/suspend", status_code=204, tags=["Users"])
    def suspend(id: uuid.UUID, b: Suspend, req: Request, u: dict = need("users.manage")):
        with core.db() as c:
            t = target(c, id, u)
            if t["id"] == u["id"]:
                raise HTTPException(409, "You cannot suspend yourself.")
            last_boss(c, t)
            c.execute("update users set status = 'suspended', status_note = %s where id = %s", (b.note, id))
            c.execute("delete from sessions where user_id = %s", (id,))
            note(c, id, "suspended", b.note, u)
            core.audit(u, "user suspended", f"user:{id}", before={"status": t["status"]}, after={"status": "suspended", "note": b.note}, req=req, c=c)

    @r.post("/users/{id}/reactivate", status_code=204, tags=["Users"])
    def reactivate(id: uuid.UUID, req: Request, u: dict = need("users.manage")):
        with core.db() as c:
            t = target(c, id, u)
            c.execute("update users set status = 'active', status_note = null where id = %s", (id,))
            note(c, id, "reactivated", "", u)
            core.audit(u, "user reactivated", f"user:{id}", before={"status": t["status"]}, after={"status": "active"}, req=req, c=c)

    @r.post("/users/{id}/verify", status_code=204, tags=["Users"])
    def verify(id: uuid.UUID, req: Request, u: dict = need("users.manage")):
        """Confirms an e-mail address by hand, for a server that cannot send e-mail."""
        with core.db() as c:
            target(c, id, u)
            c.execute("update users set verified = coalesce(verified, now()) where id = %s", (id,))
            core.audit(u, "e-mail address confirmed by hand", f"user:{id}", req=req, c=c)

    @r.post("/users/{id}/sign-out", status_code=204, tags=["Users"])
    def sign_out(id: uuid.UUID, req: Request, u: dict = need("users.manage")):
        with core.db() as c:
            target(c, id, u)
            c.execute("delete from sessions where user_id = %s", (id,))
            core.audit(u, "user signed out everywhere", f"user:{id}", req=req, c=c)

    @r.put("/users/{id}/limits", status_code=204, tags=["Users"])
    def limits(id: uuid.UUID, b: Restrict, req: Request, u: dict = need("users.manage")):
        """Takes single permissions away from one person, and sets their own AI limit."""
        with core.db() as c:
            t = target(c, id, u)
            known = {p["id"] for p in c.execute("select id from permissions")}
            c.execute("update users set restricted = %s, ai_daily = %s where id = %s", ([x for x in b.restricted if x in known], b.ai_daily, id))
            note(c, id, "limits changed", ", ".join(b.restricted), u)
            core.audit(u, "limits changed", f"user:{id}", before={"restricted": t["restricted"], "ai_daily": t["ai_daily"]}, after=b.model_dump(), req=req, c=c)

    @r.delete("/users/{id}", status_code=204, tags=["Users"])
    def delete(id: uuid.UUID, b: Confirm, req: Request, u: dict = need("users.manage")):
        """Removes the person and their private work. The e-mail address has to be typed as a safety step."""
        with core.db() as c:
            t = target(c, id, u)
            if t["id"] == u["id"]:
                raise HTTPException(409, "Delete your own account under Account.")
            if b.confirm.strip().lower() != t["email"].lower():
                raise HTTPException(422, "The e-mail address does not match.")
            erase(core, c, id)
            core.audit(u, "user deleted", f"user:{id}", before={"role": t["role"], "created": t["created"]}, req=req, c=c)

    # ---------- roles ----------
    @r.get("/roles", tags=["Roles"])
    def roles(u: dict = need("admin.enter")):
        with core.db() as c:
            return {"roles": [{**x} for x in c.execute("select r.id, r.name, r.rank, r.about, r.self_service, array(select permission from role_permissions where role = r.id) as permissions, (select count(*) from users where role = r.id) as people from roles r order by rank desc, id")], "permissions": c.execute("select * from permissions order by area, id").fetchall()}

    @r.put("/roles/{id}", status_code=204, tags=["Roles"])
    def set_role(id: str, b: Permissions, req: Request, u: dict = need("roles.edit")):
        if id == "superadmin":
            raise HTTPException(409, "A super administrator can do everything. This cannot be changed.")
        with core.db() as c:
            x = c.execute("select self_service from roles where id = %s", (id,)).fetchone()
            if not x:
                raise HTTPException(404, "This role was not found.")
            area = {p["id"]: p["area"] for p in c.execute("select id, area from permissions")}
            if any(p not in area for p in b.permissions):
                raise HTTPException(422, "One of the permissions does not exist.")
            if x["self_service"] and any(area[p] in ("Administration", "Platform", "Content", "Scientific data") or p in ("moderate", "orgs.verify") for p in b.permissions):
                raise HTTPException(409, "Anyone can choose this role when they register, so it cannot carry this permission.")
            old = [p["permission"] for p in c.execute("select permission from role_permissions where role = %s", (id,))]
            c.execute("delete from role_permissions where role = %s", (id,))
            for p in set(b.permissions):
                c.execute("insert into role_permissions values (%s, %s)", (id, p))
            core.audit(u, "permissions of a role changed", f"role:{id}", before=sorted(old), after=sorted(set(b.permissions)), req=req, c=c)

    # ---------- moderation ----------
    @r.get("/moderation", tags=["Moderation"])
    def moderation(u: dict = need("moderate")):
        with core.db() as c:
            tr = [{"owner": str(x["user_id"]), "id": x["id"], "title": x["title"], "by": x["name"], "status": x["status"], "featured": x["featured"], "at": iso(x["at"]), "summary": x["summary"], "note": x["review_note"], "steps": len(x["data"]["steps"]), "sources": len(x["data"]["sources"]), "unsourced": sum(1 for l in x["data"]["links"] if l.get("type") == "evidence" and not l.get("sources"))} for x in c.execute("select t.*, u.name from shared_trails t join users u on u.id = t.user_id order by t.status = 'pending' desc, t.at desc limit 300")]
            pr = [{"id": str(x["id"]), "title": x["title"], "question": x["question"], "about": x["about"], "by": x["name"], "status": x["review"], "at": iso(x["updated"]), "note": x["review_note"]} for x in c.execute("select p.id, p.title, p.question, left(p.doc->>'about', 1000) as about, p.review, p.updated, p.review_note, u.name from projects p left join users u on u.id = p.created_by where p.visibility = 'public' order by p.review = 'pending' desc, p.updated desc limit 300")]
            rp = [{"id": str(x["id"]), "target": x["target"], "reason": x["reason"], "by": x["name"] or "a former member", "status": x["status"], "note": x["note"], "at": iso(x["created"])} for x in c.execute("select r.*, u.name from reports r left join users u on u.id = r.by_user order by r.status = 'open' desc, r.created desc limit 300")]
            cm = [{"id": str(x["id"]), "target": x["target"], "body": x["body"], "by": x["name"], "by_id": str(x["user_id"]) if x["user_id"] else None, "status": x["status"], "at": iso(x["created"])} for x in c.execute("select m.*, u.name from comments m left join users u on u.id = m.user_id where m.status <> 'deleted' order by m.created desc limit 200")]
            hist = [{"target": x["target"], "action": x["action"], "note": x["note"], "by": x["name"], "at": iso(x["at"])} for x in c.execute("select m.*, u.name from moderation m left join users u on u.id = m.by_user order by m.id desc limit 200")]
        return {"trails": tr, "projects": pr, "reports": rp, "comments": cm, "history": hist}

    @r.get("/moderation/trail/{owner}/{id}", tags=["Moderation"])
    def read_trail(owner: uuid.UUID, id: str, u: dict = need("moderate")):
        with core.db() as c:
            x = c.execute("select data from shared_trails where user_id = %s and id = %s", (owner, id)).fetchone()
        if not x:
            raise HTTPException(404, "This trail was not found.")
        return x["data"]

    def record(c, target_: str, about, action: str, text: str, u: dict) -> None:
        c.execute("insert into moderation (target, about_user, action, note, by_user) values (%s, %s, %s, %s, %s)", (target_, about, action, text, u["id"]))

    @r.post("/moderation/trail/{owner}/{id}", status_code=204, tags=["Moderation"])
    def decide_trail(owner: uuid.UUID, id: str, b: Decide, req: Request, u: dict = need("moderate")):
        if b.decision != "approved" and not b.note.strip():
            raise HTTPException(422, "Give the author a reason.")
        with core.db() as c:
            x = c.execute("select title, status from shared_trails where user_id = %s and id = %s for update", (owner, id)).fetchone()
            if not x:
                raise HTTPException(404, "This trail was not found.")
            if owner == u["id"] and u["role"] != "superadmin":
                raise HTTPException(403, "Someone else has to review your trail.")
            c.execute("update shared_trails set status = %s, review_note = %s, reviewed_by = %s, reviewed = now(), featured = featured and %s where user_id = %s and id = %s", (b.decision, b.note or None, u["id"], b.decision == "approved", owner, id))
            record(c, f"trail:{owner}:{id}", owner, f"trail {b.decision}", b.note, u)
            core.notify(c, owner, "community", f"Your trail “{x['title']}” was {b.decision}", b.note, f"trails-{id}")
            core.audit(u, f"trail {b.decision}", f"trail:{owner}:{id}", before={"status": x["status"]}, after=b.model_dump(), req=req, c=c)

    @r.post("/moderation/trail/{owner}/{id}/feature", status_code=204, tags=["Moderation"])
    def feature(owner: uuid.UUID, id: str, b: Feature, req: Request, u: dict = need("moderate")):
        with core.db() as c:
            if not c.execute("update shared_trails set featured = %s where user_id = %s and id = %s and status = 'approved'", (b.featured, owner, id)).rowcount:
                raise HTTPException(409, "Only an approved trail can be featured.")
            core.audit(u, "trail featured" if b.featured else "trail no longer featured", f"trail:{owner}:{id}", req=req, c=c)

    @r.post("/moderation/project/{id}", status_code=204, tags=["Moderation"])
    def decide_project(id: uuid.UUID, b: Decide, req: Request, u: dict = need("moderate")):
        if b.decision != "approved" and not b.note.strip():
            raise HTTPException(422, "Give the owner a reason.")
        with core.db() as c:
            x = c.execute("update projects set review = %s, review_note = %s where id = %s and visibility = 'public' returning title, created_by", ("approved" if b.decision == "approved" else "rejected", b.note or None, id)).fetchone()
            if not x:
                raise HTTPException(404, "This project was not found.")
            record(c, f"project:{id}", x["created_by"], f"project {b.decision}", b.note, u)
            if x["created_by"]:
                core.notify(c, x["created_by"], "community", f"Your project “{x['title']}” was {b.decision}", b.note, f"research-projects-{id}")
            core.audit(u, f"project {b.decision}", f"project:{id}", after=b.model_dump(), req=req, c=c)

    @r.post("/moderation/comment/{id}", status_code=204, tags=["Moderation"])
    def hide(id: uuid.UUID, b: Hide, req: Request, u: dict = need("moderate")):
        with core.db() as c:
            x = c.execute("update comments set status = %s where id = %s and status <> 'deleted' returning user_id", ("hidden" if b.hide else "shown", id)).fetchone()
            if not x:
                raise HTTPException(404, "This comment was not found.")
            record(c, f"comment:{id}", x["user_id"], "comment hidden" if b.hide else "comment shown again", b.note, u)
            if b.hide and x["user_id"]:
                core.notify(c, x["user_id"], "community", "A moderator hid one of your comments", b.note)
            core.audit(u, "comment hidden" if b.hide else "comment shown again", f"comment:{id}", after={"note": b.note}, req=req, c=c)

    @r.post("/moderation/report/{id}", status_code=204, tags=["Moderation"])
    def handle(id: uuid.UUID, b: Handle, req: Request, u: dict = need("moderate")):
        with core.db() as c:
            x = c.execute("update reports set status = %s, note = %s, handled_by = %s, handled = now() where id = %s returning target, by_user", (b.status, b.note, u["id"], id)).fetchone()
            if not x:
                raise HTTPException(404, "This report was not found.")
            record(c, x["target"], None, f"report {b.status}", b.note, u)
            if x["by_user"]:
                core.notify(c, x["by_user"], "community", "Your report was handled", b.note or ("We acted on it." if b.status == "upheld" else "We looked and found no problem."))
            core.audit(u, f"report {b.status}", x["target"], after={"note": b.note}, req=req, c=c)

    @r.get("/institutions", tags=["Institutions"])
    def institutions(u: dict = need("orgs.verify")):
        with core.db() as c:
            return [{"id": str(o["id"]), "name": o["name"], "kind": o["kind"], "website": o["website"], "about": o["about"][:400], "public": o["public"], "verified": iso(o["verified"]), "note": o["verified_note"], "members": o["n"], "by": o["name_by"], "email": o["mail"], "created": iso(o["created"])} for o in c.execute("select o.*, u.name as name_by, u.email as mail, (select count(*) from org_members where org_id = o.id) as n from orgs o left join users u on u.id = o.created_by order by o.verified is null desc, o.created desc limit 500")]

    @r.post("/institutions/{id}", status_code=204, tags=["Institutions"])
    def verify_org(id: uuid.UUID, b: Verify, req: Request, u: dict = need("orgs.verify")):
        """Confirms who an institution is. The note has to say how this was checked."""
        if b.verified and len(b.note.strip()) < 10:
            raise HTTPException(422, "Write down how you checked it, for example “Called the number on the official website on 3 March”.")
        with core.db() as c:
            if not c.execute("update orgs set verified = case when %s then now() end, verified_by = %s, verified_note = %s where id = %s", (b.verified, u["id"], b.note, id)).rowcount:
                raise HTTPException(404, "This institution was not found.")
            core.audit(u, "institution confirmed" if b.verified else "confirmation of an institution removed", f"org:{id}", after={"note": b.note}, req=req, c=c)

    @r.post("/publications/{id:path}/feature", status_code=204, tags=["Moderation"])
    def feature_paper(id: str, b: Feature, req: Request, u: dict = need("content.publish")):
        with core.db() as c:
            if not c.execute("update publications set featured = %s where id = %s", (b.featured, id)).rowcount:
                raise HTTPException(404, "This paper was not found.")
            core.audit(u, "paper featured" if b.featured else "paper no longer featured", id[:200], req=req, c=c)

    @r.get("/publications", tags=["Moderation"])
    def publications(u: dict = need("content.edit")):
        with core.db() as c:
            return [{**x, "checked": iso(x["checked"]), "first_seen": iso(x["first_seen"])} for x in c.execute("select p.*, (select count(*) from citations where publication_id = p.id) as cited from publications p order by featured desc, first_seen desc limit 500")]

    # ---------- settings ----------
    AREA = {"site": "settings.manage", "registration": "settings.manage", "maintenance": "settings.manage", "theme": "settings.manage", "limits": "settings.manage", "labs": "labs.manage", "features": "labs.manage", "moderation": "settings.manage", "ai": "ai.configure"}

    @r.get("/settings", tags=["Platform settings"])
    def settings(u: dict = need("admin.enter")):
        v = core.settings()
        with core.db() as c:
            when = {x["key"]: {"at": iso(x["updated"]), "by": x["name"]} for x in c.execute("select s.key, s.updated, u.name from settings s left join users u on u.id = s.updated_by")}
            k = c.execute("select hint, updated from secrets where name = 'ai_key'").fetchone()
        s = core.s
        return {"settings": {a: v[a] for a, p in AREA.items() if p in u["may"]}, "changed": when, "ai": {"ready": ai_routes.ready(core), "key": f"ends in {k['hint']}, saved here on {k['updated']:%d %B %Y}" if k else "set in the environment" if s.ai_key else None, "can_save_key": core.sealer.ready} if "ai.configure" in u["may"] else None,
                "mail": {"on": s.mail_on, "host": s.smtp_host or ("writes messages to a folder" if s.mail_dir else None), "from": s.smtp_from or None, "missing": [n for n, x in (("SMTP_HOST", s.smtp_host), ("SMTP_FROM", s.smtp_from)) if not x and not s.mail_dir]}}

    CHECK = {("ai", "provider"): lambda x: x in ("anthropic", "openai"), ("ai", "url"): lambda x: x == "" or bool(re.match(r"^https://[^\s@]+$|^http://(localhost|127\.0\.0\.1|host\.docker\.internal)(:\d+)?/\S*$", x)), ("site", "name"): lambda x: 1 <= len(x) <= 60, ("theme", "accent"): lambda x: x == "" or bool(re.match(r"^#[0-9a-fA-F]{6}$", x)), ("site", "links"): lambda x: isinstance(x, list) and len(x) <= 10 and all(isinstance(l, dict) and str(l.get("url", "")).startswith("https://") and 0 < len(str(l.get("name", ""))) < 60 for l in x), ("limits", "file_quota_mb"): lambda x: 1 <= x <= 100_000}

    @r.put("/settings/{key}", tags=["Platform settings"])
    def set_setting(key: str, b: Setting, req: Request, u: dict = need("admin.enter")):
        if key not in AREA:
            raise HTTPException(404, "This setting does not exist.")
        if AREA[key] not in u["may"]:
            core.audit(u, "refused", f"setting:{key}", result="refused", req=req)
            raise HTTPException(403, "Your account does not have permission for this.")
        old, new = core.settings()[key], {}

        def fit(path: str, d: Any, x: Any) -> Any:
            """A value has to have the same type as the one it replaces."""
            if isinstance(d, dict):
                return {k: fit(f"{path}.{k}", v, x[k]) if isinstance(x, dict) and k in x else v for k, v in d.items()}
            ok = isinstance(x, bool) if isinstance(d, bool) else (isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < 1e12) if isinstance(d, (int, float)) else isinstance(x, list) if isinstance(d, list) else x is None or (isinstance(x, str) and len(x) <= 2000)
            rule = CHECK.get(tuple(path.split(".")[:2])) if path.count(".") == 1 else None
            if not ok or (rule and not rule(x)):
                raise HTTPException(422, f"The value for “{path.split('.', 1)[-1].replace('_', ' ')}” is not possible.")
            return x
        new = fit(key, old, b.value)
        with core.db() as c:
            if key == "site" and new["logo"] and not c.execute("select 1 from files where id::text = %s and kind = 'picture'", (new["logo"],)).fetchone():
                raise HTTPException(422, "The logo has to be a picture that was uploaded here.")
            core.save_setting(c, key, new, u["id"])
            diff = [k for k in new if new[k] != old.get(k)]
            core.audit(u, "setting changed", f"setting:{key}", before={k: old[k] for k in diff}, after={k: new[k] for k in diff}, req=req, c=c)
        core._settings = (0, {})
        return new

    @r.put("/ai/key", status_code=204, tags=["AI settings"])
    def set_key(b: Key, req: Request, u: dict = need("ai.configure")):
        """Seals the key with SECRET_KEY and saves it. It is never shown again."""
        if not core.sealer.ready:
            raise HTTPException(503, "Set SECRET_KEY in the environment of the server first. Without it a key cannot be kept safely.")
        with core.db() as c:
            c.execute("insert into secrets (name, sealed, hint, updated_by) values ('ai_key', %s, %s, %s) on conflict (name) do update set sealed = excluded.sealed, hint = excluded.hint, updated_by = excluded.updated_by, updated = now()", (core.sealer.seal(b.key.strip(), "ai_key"), b.key.strip()[-4:], u["id"]))
            core.audit(u, "AI key saved", "secret:ai_key", req=req, c=c)

    @r.delete("/ai/key", status_code=204, tags=["AI settings"])
    def drop_key(req: Request, u: dict = need("ai.configure")):
        with core.db() as c:
            c.execute("delete from secrets where name = 'ai_key'")
            core.audit(u, "AI key deleted", "secret:ai_key", req=req, c=c)

    @r.post("/ai/test", tags=["AI settings"])
    def test_ai(req: Request, u: dict = need("ai.configure")):
        """Sends one very short question to the AI service, to see whether the settings work."""
        core.limit("aitest:" + str(u["id"]), 10, 10)
        if not core.settings()["ai"]["model"]:
            return {"ok": False, "text": "Choose a model first."}
        t = time.monotonic()
        try:
            a = ai_routes.send(core, [{"role": "user", "content": "Answer with the single word: ready"}], 20)
            return {"ok": True, "text": f"{a['model']} answered in {time.monotonic() - t:.1f} seconds."}
        except (httpx.HTTPError, ValueError, KeyError) as e:
            m = str(e) if isinstance(e, ValueError) else type(e).__name__
            return {"ok": False, "text": {"status 401": "The service refused the key.", "status 404": "The service does not know this model or address.", "status 429": "The service says that its limit is reached."}.get(m, f"The service did not give a usable answer ({m[:80]}).")}

    @r.get("/ai/use", tags=["AI settings"])
    def ai_use(u: dict = need("ai.configure")):
        with core.db() as c:
            days = [{"day": str(x["day"]), "requests": x["r"], "tokens": x["t"], "cost": float(x["c"]), "errors": x["e"]} for x in c.execute("select d::date as day, coalesce(sum(requests), 0)::int as r, coalesce(sum(tokens), 0)::bigint as t, coalesce(sum(cost), 0) as c, coalesce(sum(errors), 0)::int as e from generate_series(current_date - 29, current_date, '1 day') d left join ai_use a on a.day = d::date group by 1 order by 1")]
            top = [{"name": x["name"], "id": str(x["id"]), "requests": x["r"], "tokens": x["t"], "cost": float(x["c"])} for x in c.execute("select u.id, u.name, sum(requests)::int as r, sum(tokens)::bigint as t, sum(cost) as c from ai_use a join users u on u.id = a.user_id where day >= date_trunc('month', current_date) group by u.id, u.name order by t desc limit 15")]
            m = c.execute("select coalesce(sum(tokens), 0)::bigint as t, coalesce(sum(cost), 0) as c, coalesce(sum(requests), 0)::int as r from ai_use where day >= date_trunc('month', current_date)").fetchone()
        return {"days": days, "people": top, "month": {"tokens": m["t"], "cost": float(m["c"]), "requests": m["r"], "limit": core.settings()["ai"]["monthly_tokens"]}}

    @r.post("/announce", tags=["Platform settings"])
    def announce(b: Announce, req: Request, u: dict = need("content.publish")):
        """Puts a message into the inbox of everyone who has not switched announcements off."""
        with core.db() as c:
            n = c.execute("insert into notifications (user_id, kind, title, body, link) select id, 'announcement', %s, %s, %s from users where status = 'active' and coalesce((prefs->'notify'->'announcement'->>'app')::boolean, true)", (b.title, b.body, b.link)).rowcount
            core.audit(u, "message sent to everyone", "", after=b.model_dump() | {"people": n}, req=req, c=c)
        return {"people": n}

    # ---------- analytics: sums only ----------
    @r.get("/analytics", tags=["Analytics"])
    def analytics(days: int = 30, u: dict = need("analytics.view")):
        core.flush(); days = max(7, min(365, days))
        with core.db() as c:
            series = lambda q: [{"day": str(x["day"]), "n": x["n"]} for x in c.execute(f"select d::date as day, ({q})::int as n from generate_series(current_date - %s::int, current_date, '1 day') d", (days - 1,))]
            out = {"registrations": series("select count(*) from users where created >= d and created < d + interval '1 day'"), "active": series("select count(*) from active_days where day = d::date"), "simulations": series("select count(*) from simulation_runs where at >= d and at < d + interval '1 day'"), "trails": series("select count(*) from shared_trails where at >= d and at < d + interval '1 day'"), "lessons": series("select count(*) from lesson_progress where finished >= d and finished < d + interval '1 day'"), "ai": series("select coalesce(sum(requests), 0) from ai_use where day = d::date"), "errors": series("select coalesce(sum(errors), 0) from api_stats where hour >= d and hour < d + interval '1 day'")}
            out["areas"] = [{**x} for x in c.execute("select area, sum(n)::int as n from usage_counts where day > current_date - %s::int and what = 'open' group by area order by n desc", (days,))]
            out["models"] = [{**x} for x in c.execute("select model, engine, count(*) as n from simulation_runs where at > now() - make_interval(days => %s) group by 1, 2 order by n desc", (days,))]
            out["links"] = [{**x} for x in c.execute("select l.type, count(*) as n from trail_links l join shared_trails t on t.user_id = l.user_id and t.id = l.trail_id and t.status = 'approved' group by 1 order by n desc")]
            out["courses"] = [{**x} for x in c.execute("select c.title, count(e.user_id) as started, count(e.finished) as finished from courses c join enrollments e on e.course_id = c.id group by c.id, c.title order by started desc limit 30")]
            out["storage"] = c.execute("select pg_database_size(current_database())::bigint as database, (select coalesce(sum(size), 0)::bigint from files) as files, (select count(*) from files) as file_count, (select count(*) from items) as items").fetchone()
            out["routes"] = [{"route": x["route"], "n": x["n"], "errors": x["e"], "average_ms": round(x["a"], 1), "slowest_ms": round(x["s"], 1)} for x in c.execute("select route, sum(n)::int as n, sum(errors)::int as e, sum(ms) / greatest(sum(n), 1) as a, max(slowest) as s from api_stats where hour > now() - make_interval(days => %s) group by route order by sum(ms) desc limit 40", (days,))]
            seen = c.execute("select count(*) as all, count(*) filter (where last_seen > now() - interval '7 days') as week, count(*) filter (where last_seen > now() - interval '30 days') as month from users").fetchone()
        return out | {"returning": seen, "days": days}

    # ---------- audit ----------
    @r.get("/audit", tags=["Audit log"])
    def audit(q: str = "", result: str = "", at: int = 0, u: dict = need("audit.view")):
        n, off = page(at, 60)
        with core.db() as c:
            l = c.execute("select l.n, l.at, coalesce(u.name, l.who_name) as who_name, l.action, l.target, l.before, l.after, l.result, l.request, left(l.hash, 12) as hash, count(*) over () as total from audit_log l left join users u on u.id = l.who where (l.action ilike %(q)s or l.target ilike %(q)s or coalesce(u.name, l.who_name) ilike %(q)s) and (%(r)s = '' or l.result = %(r)s) order by l.n desc limit %(n)s offset %(o)s", {"q": like(q), "r": result, "n": n, "o": off}).fetchall()
        return {"total": l[0]["total"] if l else 0, "entries": [{k: (iso(v) if k == "at" else v) for k, v in x.items() if k != "total"} for x in l]}

    @r.get("/audit/check", tags=["Audit log"])
    def audit_check(u: dict = need("audit.view")):
        """Recalculates every fingerprint. A changed or missing entry breaks the chain."""
        return core.check_audit()

    # ---------- health ----------
    @r.get("/system", tags=["System"])
    def system(u: dict = need("system.view")):
        core.flush()
        t = time.monotonic()
        with core.db() as c:
            pg = c.execute("select split_part(version(), ' ', 2) as v, pg_database_size(current_database())::bigint as size, (select count(*) from pg_stat_activity where datname = current_database()) as connections, (select setting::int from pg_settings where name = 'max_connections') as most").fetchone()
            ms = round((time.monotonic() - t) * 1000, 1)
            mig = [{"name": x["name"], "at": iso(x["at"])} for x in c.execute("select name, at from schema_migrations order by name")]
            err = [{**x, "first_seen": iso(x["first_seen"]), "last_seen": iso(x["last_seen"])} for x in c.execute("select * from error_log order by solved, last_seen desc limit 100")]
            jl = [{"id": str(x["id"]), "kind": x["kind"], "status": x["status"], "tries": x["tries"], "error": x["error"], "created": iso(x["created"]), "finished": iso(x["finished"])} for x in c.execute("select id, kind, status, tries, error, created, finished from jobs order by status = 'failed' desc, created desc limit 60")]
            req = c.execute("select coalesce(sum(n), 0)::int as n, coalesce(sum(errors), 0)::int as e, coalesce(sum(ms) / nullif(sum(n), 0), 0) as a from api_stats where hour > now() - interval '24 hours'").fetchone()
        j, s = jobs.state(core), core.s
        def lib(n):
            import importlib.metadata as m
            try: return m.version(n)
            except m.PackageNotFoundError: return None
        disk = os.statvfs("/") if hasattr(os, "statvfs") else None
        checks = [{"name": "Web application", "ok": True, "text": f"Version {core.version}{', ' + s.release if s.release else ''}, {s.environment}, running for {_ago(time.time() - STARTED)}"}, {"name": "Database", "ok": ms < 500, "text": f"PostgreSQL {pg['v']}, answers in {ms} ms, {pg['connections']} of {pg['most']} connections"}, {"name": "Storage", "ok": not disk or disk.f_bavail / disk.f_blocks > .08, "text": f"Database {pg['size'] / 1e6:.0f} MB" + (f", {disk.f_bavail * disk.f_frsize / 1e9:.1f} GB free on this machine" if disk else "")},
                  {"name": "Background worker", "ok": j["workers"] > 0, "text": f"{j['workers']} running" if j["workers"] else "No worker is running, so e-mail and server simulations wait"}, {"name": "Queue", "ok": (j["oldest_waiting_seconds"] or 0) < 600 and j["failed"] == 0, "text": f"{j['waiting']} waiting, {j['running']} running, {j['failed']} failed"}, {"name": "E-mail", "ok": s.mail_on, "text": "Set up" if s.smtp_host else "Writes messages to a folder. For development only" if s.mail_dir else "Not set up. People cannot confirm addresses or reset passwords by themselves"},
                  {"name": "AI", "ok": ai_routes.ready(core), "text": "Set up" if ai_routes.ready(core) else "Off or not set up. Everything else works without it"}, {"name": "Brian 2", "ok": brian_ready(), "text": f"Version {lib('brian2')}" if brian_ready() else "Not installed. Simulations on the server are off"}, {"name": "Virus scanner", "ok": bool(s.clamd_host), "text": "ClamAV" if s.clamd_host else "Not set up. File types are checked, contents are not scanned"}, {"name": "Secret key", "ok": core.sealer.ready, "text": "Set" if core.sealer.ready else "Missing. Two-step sign-in and saving an AI key are off"}]
        return {"checks": checks, "requests_24h": {"n": req["n"], "errors": req["e"], "average_ms": round(req["a"], 1)}, "migrations": mig, "errors": err, "jobs": jl, "packages": {n: lib(n) for n in ("fastapi", "starlette", "pydantic", "psycopg", "httpx", "cryptography", "uvicorn")}}

    @r.post("/system/services", tags=["System"])
    def services(u: dict = need("system.view")):
        """Asks each outside service for a small answer."""
        core.limit("services", 10, 10)
        out = []
        for name, url in (("Europe PMC", "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=neuron&format=json&pageSize=1"), ("Crossref", "https://api.crossref.org/works/10.1113/jphysiol.1952.sp004764")):
            t = time.monotonic()
            try:
                x = core.web.get(url, timeout=10); ok, text = x.status_code == 200, f"{(time.monotonic() - t) * 1000:.0f} ms" if x.status_code == 200 else f"Answered with error {x.status_code}"
            except httpx.HTTPError as e:
                ok, text = False, f"Did not answer ({type(e).__name__})"
            out.append({"name": name, "ok": ok, "text": text})
        return out

    @r.post("/system/jobs/{id}/retry", status_code=204, tags=["System"])
    def retry(id: uuid.UUID, req: Request, u: dict = need("system.view")):
        with core.db() as c:
            if not c.execute("update jobs set status = 'waiting', tries = 0, error = null, run_after = now(), finished = null where id = %s and status = 'failed'", (id,)).rowcount:
                raise HTTPException(409, "Only a failed job can be started again.")
            core.audit(u, "job started again", f"job:{id}", req=req, c=c)

    @r.post("/system/errors/{id}/solved", status_code=204, tags=["System"])
    def solved(id: str, u: dict = need("system.view")):
        with core.db() as c:
            c.execute("update error_log set solved = true where id = %s", (id,))

    @r.post("/mail/test", tags=["System"])
    def test_mail(u: dict = need("settings.manage")):
        if not core.s.mail_on:
            raise HTTPException(503, "Set SMTP_HOST and SMTP_FROM in the environment of the server first.")
        with core.db() as c:
            core.mail(c, u["email"], "Synaptik can send e-mail", "This is a test message from the control center.")
        return {"to": u["email"]}

    return r


def _ago(s: float) -> str:
    d = dt.timedelta(seconds=int(s))
    return f"{d.days} days" if d.days > 1 else f"{d.seconds // 3600} h {d.seconds % 3600 // 60} min" if d.days == 0 and d.seconds > 3600 else f"{d.seconds // 60} min" if d.days == 0 else "1 day"


__all__ = ["routes", "LABS", "Jsonb", "json", "files"]
