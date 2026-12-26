"""People, institutions and classes, comments, reports, requests to work together, notifications."""
import json, re, uuid
from typing import Any, Literal
from fastapi import APIRouter, HTTPException, Request
from psycopg import errors
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from ..core import Core, like, page
from .auth import RESERVED, USERNAME
from .projects import make_invitation

SHOW = ("bio", "affiliation", "interests", "trails", "projects", "portfolio")
TARGET = re.compile(r"^(trail:[0-9a-f-]{36}:[\w-]{1,120}|project:[0-9a-f-]{36}|dataset:[0-9a-f-]{36})$")


class Profile(BaseModel):
    username: str = Field(max_length=30); bio: str = Field(default="", max_length=2000); affiliation: str = Field(default="", max_length=200); research: list[str] = Field(default=[], max_length=12); learning: list[str] = Field(default=[], max_length=12)
    links: list[str] = Field(default=[], max_length=5); public: bool = False; show: dict[str, bool] = {}; portfolio: str = Field(default="", max_length=6000); avatar: uuid.UUID | None = None


class Org(BaseModel): name: str = Field(min_length=2, max_length=120); kind: Literal["institution", "class", "team"] = "institution"; about: str = Field(default="", max_length=3000); website: str | None = Field(default=None, max_length=300, pattern=r"^https://\S+$"); public: bool = False
class OrgInvite(BaseModel): email: str = Field(max_length=254); role: Literal["manager", "member"] = "member"
class OrgRole(BaseModel): role: Literal["owner", "manager", "member"]
class Progress(BaseModel): share: bool
class Comment(BaseModel): target: str = Field(max_length=200); body: str = Field(min_length=1, max_length=4000); parent: uuid.UUID | None = None
class Edit(BaseModel): body: str = Field(min_length=1, max_length=4000)
class Report(BaseModel): target: str = Field(max_length=200); reason: str = Field(min_length=3, max_length=2000)
class Collab(BaseModel): username: str = Field(max_length=30); message: str = Field(min_length=5, max_length=2000); project: uuid.UUID | None = None
class Answer(BaseModel): accept: bool
class Read(BaseModel): ids: list[uuid.UUID] | None = Field(default=None, max_length=500)


def routes(core: Core) -> APIRouter:
    r, User, Maybe = APIRouter(prefix="/api"), core.User, core.Maybe

    # ---------- profiles ----------
    def view(c, p: dict, own: bool) -> dict:
        s = {k: own or bool(p["show"].get(k)) for k in SHOW}
        out: dict[str, Any] = {"username": p["username"], "name": p["name"], "role": p["role_name"] if p["role"] in ("researcher", "educator", "student") else None, "avatar": str(p["avatar"]) if p["avatar"] else None, "since": p["created"].isoformat()}
        if s["bio"]: out |= {"bio": p["bio"], "links": p["links"]}
        if s["affiliation"]: out["affiliation"] = p["affiliation"]
        if s["interests"]: out |= {"research": p["research"], "learning": p["learning"]}
        if s["portfolio"]: out["portfolio"] = p["portfolio"]
        if s["trails"]: out["trails"] = [{"owner": str(p["user_id"]), "id": t["id"], "title": t["title"], "at": t["at"].isoformat()} for t in c.execute("select id, title, at from shared_trails where user_id = %s and status = 'approved' order by at desc", (p["user_id"],))]
        if s["projects"]: out["projects"] = [{"id": str(x["id"]), "title": x["title"], "role": x["role"]} for x in c.execute("select p.id, p.title, m.role from projects p join project_members m on m.project_id = p.id where m.user_id = %s and p.visibility = 'public' and p.review = 'approved'", (p["user_id"],))]
        out["contributions"] = c.execute("select (select count(*) from shared_trails where user_id = %(u)s and status = 'approved') as trails, (select count(*) from comments where user_id = %(u)s and status = 'shown') as comments, (select count(*) from observation where extracted_by = %(u)s and status = 'published') as records", {"u": p["user_id"]}).fetchone()
        return out

    PROFILE = "select p.*, u.name, u.role, u.created, r.name as role_name from profiles p join users u on u.id = p.user_id join roles r on r.id = u.role"

    @r.get("/profile", tags=["Profiles"])
    def my_profile(u: User):
        with core.db() as c:
            p = c.execute(PROFILE + " where p.user_id = %s", (u["id"],)).fetchone()
            return view(c, p, True) | {"public": p["public"], "show": {k: bool(p["show"].get(k)) for k in SHOW}}

    @r.put("/profile", tags=["Profiles"])
    def save_profile(b: Profile, u: User):
        name = b.username.strip().lower()
        if not USERNAME.match(name) or name in RESERVED:
            raise HTTPException(422, "A username has 3 to 30 small letters, numbers, - or _.")
        if any(not re.match(r"^https://[^\s<>\"]{3,300}$", x) for x in b.links):
            raise HTTPException(422, "A link has to start with https://.")
        tidy = lambda l: [x.strip()[:60] for x in l if x.strip()]
        try:
            with core.db() as c:
                if b.avatar and not c.execute("select 1 from files where id = %s and owner = %s and kind = 'picture' and size < 400000", (b.avatar, u["id"])).fetchone():
                    raise HTTPException(422, "A profile picture has to be a small picture of your own.")
                c.execute("update profiles set username = %s, bio = %s, affiliation = %s, research = %s, learning = %s, links = %s, public = %s, show = %s, portfolio = %s, avatar = %s, updated = now() where user_id = %s", (name, b.bio, b.affiliation, tidy(b.research), tidy(b.learning), Jsonb(b.links), b.public, Jsonb({k: bool(b.show.get(k)) for k in SHOW}), b.portfolio, b.avatar, u["id"]))
        except errors.UniqueViolation:
            raise HTTPException(409, "This username is taken.")
        return my_profile(u)

    @r.get("/people", tags=["Profiles"])
    def people(u: Maybe, q: str = "", at: int = 0):
        core.lab_open("community", u)
        n, off = page(at, 30)
        with core.db() as c:
            l = c.execute(PROFILE.replace("select p.*", "select count(*) over () as total, p.*") + " where p.public and u.status = 'active' and (u.name ilike %(q)s or p.username ilike %(q)s or ((p.show->>'interests')::boolean and array_to_string(p.research || p.learning, ' ') ilike %(q)s) or ((p.show->>'affiliation')::boolean and p.affiliation ilike %(q)s)) order by p.updated desc limit %(n)s offset %(o)s", {"q": like(q), "n": n, "o": off}).fetchall()
            return {"total": l[0]["total"] if l else 0, "people": [{k: v for k, v in view(c, p, False).items() if k in ("username", "name", "role", "avatar", "affiliation", "research", "contributions")} for p in l]}

    @r.get("/people/{username}", tags=["Profiles"])
    def person(username: str, u: Maybe):
        core.lab_open("community", u)
        with core.db() as c:
            p = c.execute(PROFILE + " where p.username = %s and u.status = 'active'", (username.lower(),)).fetchone()
            if not p or not (p["public"] or (u and p["user_id"] == u["id"])):
                raise HTTPException(404, "This person has no public profile.")
            return view(c, p, False) | {"me": bool(u and p["user_id"] == u["id"])}

    # ---------- requests to work together ----------
    @r.post("/collaboration", status_code=201, tags=["Community"])
    def ask(b: Collab, u: User):
        core.feature("collaboration_requests"); core.verified(u)
        core.limit("collab:" + str(u["id"]), 10, 60 * 24)
        with core.db() as c:
            p = c.execute("select p.user_id from profiles p join users u on u.id = p.user_id where p.username = %s and p.public and u.status = 'active'", (b.username.lower(),)).fetchone()
            if not p or p["user_id"] == u["id"]:
                raise HTTPException(404, "This person has no public profile.")
            if c.execute("select 1 from collaboration_requests where from_user = %s and to_user = %s and status = 'open'", (u["id"], p["user_id"])).fetchone():
                raise HTTPException(409, "You have asked this person already. Wait for an answer.")
            if b.project and not c.execute("select 1 from project_members where project_id = %s and user_id = %s and role = 'owner'", (b.project, u["id"])).fetchone():
                raise HTTPException(403, "Only an owner can offer a place in a project.")
            c.execute("insert into collaboration_requests (from_user, to_user, project_id, message) values (%s, %s, %s, %s)", (u["id"], p["user_id"], b.project, b.message))
            core.notify(c, p["user_id"], "community", f"{u['name']} would like to work with you", b.message[:400], "workspace-inbox")

    @r.get("/collaboration", tags=["Community"])
    def asked(u: User):
        with core.db() as c:
            return [{"id": str(x["id"]), "from": x["a"], "from_username": x["au"], "to": x["b"], "mine": x["from_user"] == u["id"], "message": x["message"], "status": x["status"], "project": x["title"], "at": x["created"].isoformat(), "reply_to": x["mail"] if x["status"] == "accepted" else None}
                    for x in c.execute("select r.*, a.name as a, q.username as au, b.name as b, p.title, case when r.from_user = %(u)s then b.email else a.email end as mail from collaboration_requests r join users a on a.id = r.from_user join users b on b.id = r.to_user left join profiles q on q.user_id = a.id and q.public left join projects p on p.id = r.project_id where %(u)s in (r.from_user, r.to_user) order by r.created desc limit 100", {"u": u["id"]})]

    @r.post("/collaboration/{id}", status_code=204, tags=["Community"])
    def reply(id: uuid.UUID, b: Answer, u: User):
        with core.db() as c:
            x = c.execute("update collaboration_requests set status = %s, answered = now() where id = %s and to_user = %s and status = 'open' returning from_user, project_id", ("accepted" if b.accept else "declined", id, u["id"])).fetchone()
            if not x:
                raise HTTPException(404, "This request was not found.")
            if b.accept and x["project_id"]:
                c.execute("insert into project_members values (%s, %s, 'editor') on conflict do nothing", (x["project_id"], u["id"]))
                c.execute("insert into project_log (project_id, user_id, did) values (%s, %s, 'joined the project')", (x["project_id"], u["id"]))
            core.notify(c, x["from_user"], "community", f"{u['name']} {'said yes' if b.accept else 'cannot join now'}", "You can see each other's e-mail address now." if b.accept else "", "workspace-inbox")

    # ---------- institutions, classes, teams ----------
    def org(c, id: uuid.UUID, u: dict | None, *roles: str) -> dict:
        o = c.execute("select o.*, m.role from orgs o left join org_members m on m.org_id = o.id and m.user_id = %s where o.id = %s", (u["id"] if u else None, id)).fetchone()
        if not o or not (o["role"] or o["public"]):
            raise HTTPException(404, "This institution was not found.")
        if roles and o["role"] not in roles:
            raise HTTPException(403, "Your role does not allow this.")
        return o

    def org_view(c, o: dict) -> dict:
        lead = o["role"] in ("owner", "manager")
        out = {"id": str(o["id"]), "name": o["name"], "kind": o["kind"], "about": o["about"], "website": o["website"], "public": o["public"], "verified": bool(o["verified"]), "role": o["role"], "created": o["created"].isoformat()}
        if o["role"]:
            out["members"] = [{"id": str(m["id"]), "name": m["name"], "role": m["role"], "me": None, "lessons": m["lessons"] if lead and m["share_progress"] else None, "shares": m["share_progress"]} for m in c.execute("select u.id, u.name, m.role, m.share_progress, (select count(*) from lesson_progress where user_id = u.id) as lessons from org_members m join users u on u.id = m.user_id where org_id = %s order by m.role = 'owner' desc, m.role = 'manager' desc, u.name", (o["id"],))]
            out["projects"] = [{"id": str(p["id"]), "title": p["title"], "updated": p["updated"].isoformat(), "mine": p["mine"]} for p in c.execute("select p.id, p.title, p.updated, exists (select 1 from project_members m where m.project_id = p.id and m.user_id = any(select user_id from org_members where org_id = p.org_id)) as mine from projects p where org_id = %s order by updated desc limit 100", (o["id"],))]
            if lead:
                out["invited"] = [{"id": str(i["id"]), "email": i["email"], "role": i["role"]} for i in c.execute("select id, email, role from invitations where kind = 'org' and target = %s and answered is null and expires > now()", (o["id"],))]
                out["usage"] = c.execute("select count(distinct a.user_id) as active_30_days, (select count(*) from simulation_runs s join org_members m on m.user_id = s.user_id and m.org_id = %(o)s and m.share_progress where s.at > now() - interval '30 days') as simulations_30_days, (select count(*) from projects where org_id = %(o)s) as projects from org_members m join active_days a on a.user_id = m.user_id and a.day > current_date - 30 where m.org_id = %(o)s", {"o": o["id"]}).fetchone()
        return out

    @r.get("/orgs", tags=["Institutions"])
    def orgs(u: Maybe, q: str = ""):
        core.lab_open("community", u)
        with core.db() as c:
            return [{"id": str(o["id"]), "name": o["name"], "kind": o["kind"], "about": o["about"][:300], "verified": bool(o["verified"]), "role": o["role"], "members": o["n"]} for o in c.execute("select o.*, m.role, (select count(*) from org_members where org_id = o.id) as n from orgs o left join org_members m on m.org_id = o.id and m.user_id = %s where (o.public or m.role is not null) and o.name ilike %s order by m.role is null, o.name limit 200", (u["id"] if u else None, like(q)))]

    @r.post("/orgs", status_code=201, tags=["Institutions"])
    def new_org(b: Org, req: Request, u: dict = core.need("orgs.create")):
        core.verified(u)
        with core.db() as c:
            def make():
                if c.execute("select count(*) as n from org_members where user_id = %s and role = 'owner'", (u["id"],)).fetchone()["n"] >= 10:
                    raise HTTPException(409, "You can own up to 10 institutions and classes.")
                slug = (re.sub(r"[^a-z0-9]+", "-", b.name.lower()).strip("-")[:28] or "org") + "-" + uuid.uuid4().hex[:6]
                o = c.execute("insert into orgs (slug, name, kind, about, website, public, created_by) values (%s, %s, %s, %s, %s, %s, %s) returning id", (slug, b.name.strip(), b.kind, b.about, b.website, b.public, u["id"])).fetchone()["id"]
                c.execute("insert into org_members (org_id, user_id, role) values (%s, %s, 'owner')", (o, u["id"]))
                return {"id": str(o)}
            return core.once(c, u, req, make)

    @r.get("/orgs/{id}", tags=["Institutions"])
    def one_org(id: uuid.UUID, u: Maybe):
        with core.db() as c:
            return org_view(c, org(c, id, u))

    @r.put("/orgs/{id}", tags=["Institutions"])
    def save_org(id: uuid.UUID, b: Org, u: User):
        with core.db() as c:
            o = org(c, id, u, "owner", "manager")
            # A confirmed institution that changes its name has to be confirmed again.
            c.execute("update orgs set name = %s, kind = %s, about = %s, website = %s, public = %s, verified = case when name = %s and website is not distinct from %s then verified end where id = %s", (b.name.strip(), b.kind, b.about, b.website, b.public, b.name.strip(), b.website, o["id"]))
            return org_view(c, org(c, id, u))

    @r.delete("/orgs/{id}", status_code=204, tags=["Institutions"])
    def drop_org(id: uuid.UUID, u: User):
        with core.db() as c:
            org(c, id, u, "owner")
            c.execute("delete from orgs where id = %s", (id,))

    @r.post("/orgs/{id}/invite", status_code=201, tags=["Institutions"])
    def org_invite(id: uuid.UUID, b: OrgInvite, u: User):
        core.limit("invite:" + str(u["id"]), 60, 60)
        with core.db() as c:
            return make_invitation(core, c, u, "org", id, b.email, b.role, org(c, id, u, "owner", "manager")["name"])

    @r.put("/orgs/{id}/members/{who}", tags=["Institutions"])
    def org_role(id: uuid.UUID, who: uuid.UUID, b: OrgRole, u: User):
        with core.db() as c:
            org(c, id, u, "owner")
            if b.role != "owner" and c.execute("select count(*) as n from org_members where org_id = %s and role = 'owner' and user_id <> %s", (id, who)).fetchone()["n"] == 0:
                raise HTTPException(409, "It needs an owner. Make someone else an owner first.")
            c.execute("update org_members set role = %s where org_id = %s and user_id = %s", (b.role, id, who))
            return org_view(c, org(c, id, u))

    @r.delete("/orgs/{id}/members/{who}", status_code=204, tags=["Institutions"])
    def org_leave(id: uuid.UUID, who: uuid.UUID, u: User):
        with core.db() as c:
            o = org(c, id, u, "owner", "manager", "member")
            if who != u["id"] and o["role"] == "member":
                raise HTTPException(403, "Only an owner or manager can remove people.")
            if c.execute("select count(*) as n from org_members where org_id = %s and role = 'owner' and user_id <> %s", (id, who)).fetchone()["n"] == 0:
                raise HTTPException(409, "It needs an owner. Make someone else an owner first.")
            if o["role"] == "manager" and c.execute("select 1 from org_members where org_id = %s and user_id = %s and role = 'owner'", (id, who)).fetchone():
                raise HTTPException(403, "A manager cannot remove an owner.")
            c.execute("delete from org_members where org_id = %s and user_id = %s", (id, who))

    @r.post("/orgs/{id}/progress", status_code=204, tags=["Institutions"])
    def org_progress(id: uuid.UUID, b: Progress, u: User):
        """Leaders see how many lessons a member finished only when that member allows it."""
        with core.db() as c:
            org(c, id, u, "owner", "manager", "member")
            c.execute("update org_members set share_progress = %s where org_id = %s and user_id = %s", (b.share, id, u["id"]))

    # ---------- comments ----------
    def commentable(c, t: str, u: dict | None) -> tuple[str, uuid.UUID | None]:
        """Gives the title and the owner of what is discussed, when this person may read it."""
        if not TARGET.match(t):
            raise HTTPException(422, "Comments cannot be added here.")
        k, a, *b = t.split(":", 2)
        me = u["id"] if u else None
        if k == "trail": x = c.execute("select title, user_id as owner from shared_trails where user_id = %s and id = %s and (status = 'approved' or user_id = %s)", (a, b[0], me)).fetchone()
        elif k == "project": x = c.execute("select p.title, p.created_by as owner from projects p where p.id = %s and ((p.visibility = 'public' and p.review = 'approved') or exists (select 1 from project_members m where m.project_id = p.id and m.user_id = %s))", (a, me)).fetchone()
        else: x = c.execute("select title, created_by as owner from datasets where id = %s and status = 'published'", (a,)).fetchone()
        if not x:
            raise HTTPException(404, "This was not found.")
        return x["title"], x["owner"]

    @r.get("/comments", tags=["Community"])
    def comments(target: str, u: Maybe):
        core.feature("comments")
        with core.db() as c:
            commentable(c, target, u)
            return [{"id": str(x["id"]), "parent": str(x["parent"]) if x["parent"] else None, "by": x["name"], "username": x["username"], "mine": bool(u and x["user_id"] == u["id"]), "body": x["body"] if x["status"] == "shown" else None, "status": x["status"], "at": x["created"].isoformat(), "edited": bool(x["edited"])}
                    for x in c.execute("select m.*, u.name, p.username from comments m join users u on u.id = m.user_id left join profiles p on p.user_id = u.id and p.public where target = %s order by created limit 500", (target,))]

    @r.post("/comments", status_code=201, tags=["Community"])
    def comment(b: Comment, u: User, req: Request):
        core.feature("comments"); core.verified(u)
        core.limit("comment:" + str(u["id"]), 20, 10)
        if len(re.findall(r"https?://", b.body)) > 4:
            raise HTTPException(422, "A comment can have up to four links.")
        with core.db() as c:
            def make():
                title, owner = commentable(c, b.target, u)
                up = c.execute("select user_id from comments where id = %s and target = %s", (b.parent, b.target)).fetchone() if b.parent else None
                if b.parent and not up:
                    raise HTTPException(404, "The comment you answer was not found.")
                x = c.execute("insert into comments (target, user_id, parent, body) values (%s, %s, %s, %s) returning id", (b.target, u["id"], b.parent, b.body.strip())).fetchone()["id"]
                for who in {owner, up["user_id"] if up else None} - {None, u["id"]}:
                    core.notify(c, who, "community", f"{u['name']} wrote about “{title}”", b.body[:300], "community-" + b.target.replace(":", "--"))
                return {"id": str(x)}
            return core.once(c, u, req, make)

    @r.put("/comments/{id}", status_code=204, tags=["Community"])
    def edit_comment(id: uuid.UUID, b: Edit, u: User):
        with core.db() as c:
            if not c.execute("update comments set body = %s, edited = now() where id = %s and user_id = %s and status = 'shown'", (b.body.strip(), id, u["id"])).rowcount:
                raise HTTPException(404, "This comment was not found.")

    @r.delete("/comments/{id}", status_code=204, tags=["Community"])
    def delete_comment(id: uuid.UUID, u: User):
        with core.db() as c:
            if not c.execute("update comments set body = '(deleted)', status = 'deleted' where id = %s and user_id = %s", (id, u["id"])).rowcount:
                raise HTTPException(404, "This comment was not found.")

    @r.post("/reports", status_code=201, tags=["Community"])
    def report(b: Report, u: User):
        core.limit("report:" + str(u["id"]), 10, 60)
        if not (TARGET.match(b.target) or re.match(r"^(comment:[0-9a-f-]{36}|person:[a-z0-9_-]{3,30}|org:[0-9a-f-]{36})$", b.target)):
            raise HTTPException(422, "This cannot be reported.")
        with core.db() as c:
            c.execute("insert into reports (target, reason, by_user) values (%s, %s, %s)", (b.target, b.reason.strip(), u["id"]))
            for m in c.execute("select u.id from users u join role_permissions p on p.role = u.role and p.permission = 'moderate' where u.status = 'active' limit 50").fetchall():
                core.notify(c, m["id"], "community", "A new report", b.reason[:200], "")
        return {"thanks": "A moderator will look at it."}

    # ---------- notifications ----------
    @r.get("/notifications", tags=["Notifications"])
    def notifications(u: User, unread: bool = False, at: int = 0):
        n, off = page(at, 50)
        with core.db() as c:
            l = c.execute("select id, kind, title, body, link, created, read from notifications where user_id = %s and (not %s or read is null) order by created desc limit %s offset %s", (u["id"], unread, n, off)).fetchall()
            k = c.execute("select count(*) filter (where read is null) as unread, count(*) as total from notifications where user_id = %s", (u["id"],)).fetchone()
            inv = c.execute("select count(*) as n from invitations where lower(email) = %s and answered is null and expires > now()", (u["email"].lower(),)).fetchone()["n"]
        return {"unread": k["unread"], "total": k["total"], "invitations": inv, "list": [json.loads(json.dumps(dict(x), default=str)) for x in l]}

    @r.post("/notifications/read", status_code=204, tags=["Notifications"])
    def read(b: Read, u: User):
        with core.db() as c:
            c.execute("update notifications set read = now() where user_id = %s and read is null and (%s::uuid[] is null or id = any(%s::uuid[]))", (u["id"], b.ids, b.ids))

    @r.delete("/notifications/{id}", status_code=204, tags=["Notifications"])
    def forget(id: uuid.UUID, u: User):
        with core.db() as c:
            c.execute("delete from notifications where id = %s and user_id = %s", (id, u["id"]))
    return r
