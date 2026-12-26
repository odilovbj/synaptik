"""Research projects that several people can work on, and invitations by e-mail."""
import json, uuid
from typing import Any, Literal
from fastapi import APIRouter, HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from .. import security as sec
from ..core import Core, like, page


class New(BaseModel): title: str = Field(min_length=1, max_length=200); question: str = Field(default="", max_length=1000); doc: dict[str, Any] = {}; org: uuid.UUID | None = None
class Change(BaseModel): title: str = Field(min_length=1, max_length=200); question: str = Field(default="", max_length=1000); doc: dict[str, Any]; rev: int; did: str = Field(default="changed the project", max_length=200)
class Status(BaseModel): status: Literal["active", "archived"]
class Visibility(BaseModel): public: bool
class Invite(BaseModel): email: str = Field(max_length=254); role: Literal["editor", "reader"] = "editor"
class Role(BaseModel): role: Literal["owner", "editor", "reader"]
class Answer(BaseModel): accept: bool


def routes(core: Core) -> APIRouter:
    r, User, Maybe = APIRouter(prefix="/api"), core.User, core.Maybe

    def mine(c, id: uuid.UUID, u: dict | None, *roles: str) -> dict:
        p = c.execute("select p.*, m.role, o.name as org_name from projects p left join project_members m on m.project_id = p.id and m.user_id = %s left join orgs o on o.id = p.org_id where p.id = %s", (u["id"] if u else None, id)).fetchone()
        if not p or (not p["role"] and not (p["visibility"] == "public" and p["review"] == "approved") and not (u and "moderate" in u["may"] and p["visibility"] == "public")):
            raise HTTPException(404, "This project was not found.")
        if roles and p["role"] not in roles:
            raise HTTPException(403, "Your role in this project does not allow this.")
        return p

    def log(c, id, u, did: str) -> None:
        c.execute("insert into project_log (project_id, user_id, did) values (%s, %s, %s)", (id, u["id"], did[:300]))

    def full(c, p: dict) -> dict:
        members = c.execute("select u.id, u.name, m.role, q.username, q.public from project_members m join users u on u.id = m.user_id left join profiles q on q.user_id = u.id where project_id = %s order by m.role = 'owner' desc, u.name", (p["id"],)).fetchall()
        own = bool(p["role"])
        return {"id": str(p["id"]), "title": p["title"], "question": p["question"], "doc": p["doc"], "rev": p["rev"], "status": p["status"], "public": p["visibility"] == "public", "review": p["review"], "review_note": p["review_note"] if own else None, "role": p["role"], "org": {"id": str(p["org_id"]), "name": p["org_name"]} if p["org_id"] else None, "updated": p["updated"].isoformat(), "created": p["created"].isoformat(),
                "members": [{"id": str(m["id"]) if own else None, "name": m["name"], "role": m["role"], "username": m["username"] if m["public"] else None} for m in members],
                "log": [{"who": x["name"] or "a former member", "did": x["did"], "at": x["at"].isoformat()} for x in c.execute("select l.did, l.at, u.name from project_log l left join users u on u.id = l.user_id where project_id = %s order by l.id desc limit 100", (p["id"],))] if own else [],
                "files": [{"id": str(f["id"]), "name": f["name"], "size": f["size"], "version": f["version"], "by": f["by"], "created": f["created"].isoformat()} for f in c.execute("select f.id, f.name, f.size, f.version, f.created, u.name as by from project_files q join files f on f.id = q.file_id join users u on u.id = f.owner where q.project_id = %s order by f.created desc", (p["id"],))] if own else [],
                "invited": [{"id": str(i["id"]), "email": i["email"], "role": i["role"]} for i in c.execute("select id, email, role from invitations where kind = 'project' and target = %s and answered is null and expires > now()", (p["id"],))] if p["role"] == "owner" else []}

    def check_doc(d: dict) -> dict:
        if len(json.dumps(d)) > 2_500_000:
            raise HTTPException(413, "This project is larger than 2.5 MB. Move large data into files.")
        return d

    @r.get("/projects", tags=["Projects"])
    def projects(u: User):
        with core.db() as c:
            return [{"id": str(p["id"]), "title": p["title"], "question": p["question"], "status": p["status"], "public": p["visibility"] == "public", "review": p["review"], "role": p["role"], "members": p["n"], "updated": p["updated"].isoformat(), "progress": p["progress"]} for p in c.execute("select p.*, m.role, (select count(*) from project_members where project_id = p.id) as n, p.doc->'tasks' as progress from projects p join project_members m on m.project_id = p.id where m.user_id = %s order by p.status, p.updated desc", (u["id"],))]

    @r.post("/projects", status_code=201, tags=["Projects"])
    def new(b: New, req: Request, u: dict = core.need("projects.create")):
        core.lab_open("research", u)
        with core.db() as c:
            def make():
                if c.execute("select count(*) as n from project_members where user_id = %s and role = 'owner'", (u["id"],)).fetchone()["n"] >= 200:
                    raise HTTPException(409, "You can own up to 200 projects.")
                if b.org and not c.execute("select 1 from org_members where org_id = %s and user_id = %s", (b.org, u["id"])).fetchone():
                    raise HTTPException(403, "You are not a member of this institution.")
                p = c.execute("insert into projects (title, question, doc, org_id, created_by) values (%s, %s, %s, %s, %s) returning id", (b.title.strip(), b.question, Jsonb(check_doc(b.doc)), b.org, u["id"])).fetchone()["id"]
                c.execute("insert into project_members values (%s, %s, 'owner')", (p, u["id"]))
                log(c, p, u, "created the project")
                return full(c, mine(c, p, u))
            out = core.once(c, u, req, make)
        core.count("research", "project created")
        return out

    @r.get("/projects/{id}", tags=["Projects"])
    def one(id: uuid.UUID, u: Maybe):
        with core.db() as c:
            return full(c, mine(c, id, u))

    @r.put("/projects/{id}", tags=["Projects"])
    def change(id: uuid.UUID, b: Change, u: User):
        with core.db() as c:
            p = mine(c, id, u, "owner", "editor")
            if p["status"] == "archived":
                raise HTTPException(409, "This project is archived. Its owner can open it again.")
            again = p["visibility"] == "public" and core.settings()["moderation"]["review_projects"] and (p["title"], p["question"], p["doc"].get("about"), p["doc"].get("method")) != (b.title.strip(), b.question, b.doc.get("about"), b.doc.get("method"))
            x = c.execute("update projects set title = %s, question = %s, doc = %s, rev = rev + 1, updated = now(), review = case when %s then 'pending' else review end where id = %s and rev = %s returning id", (b.title.strip(), b.question, Jsonb(check_doc(b.doc)), again, id, b.rev)).fetchone()
            if not x:
                raise HTTPException(409, "Someone else changed this project a moment ago. Load the newest version, then make your change again.")
            log(c, id, u, b.did)
            return full(c, mine(c, id, u))

    @r.post("/projects/{id}/status", tags=["Projects"])
    def status(id: uuid.UUID, b: Status, u: User):
        with core.db() as c:
            mine(c, id, u, "owner")
            c.execute("update projects set status = %s, updated = now() where id = %s", (b.status, id))
            log(c, id, u, "archived the project" if b.status == "archived" else "opened the project again")
            return full(c, mine(c, id, u))

    @r.post("/projects/{id}/public", tags=["Projects"])
    def public(id: uuid.UUID, b: Visibility, u: User):
        """Only the title, question, description, method and member names of a public project are for everyone."""
        with core.db() as c:
            mine(c, id, u, "owner")
            if b.public:
                if "trails.publish" not in u["may"]:
                    raise HTTPException(403, "Your account cannot publish.")
                core.verified(u)
            review = "none" if not b.public else "pending" if core.settings()["moderation"]["review_projects"] and "moderate" not in u["may"] else "approved"
            c.execute("update projects set visibility = %s, review = %s, review_note = null, updated = now() where id = %s", ("public" if b.public else "private", review, id))
            log(c, id, u, "offered the project to the public" if b.public else "made the project private")
            return full(c, mine(c, id, u))

    @r.delete("/projects/{id}", status_code=204, tags=["Projects"])
    def delete(id: uuid.UUID, u: User):
        with core.db() as c:
            mine(c, id, u, "owner")
            c.execute("delete from projects where id = %s", (id,))

    # ---------- people ----------
    @r.post("/projects/{id}/invite", status_code=201, tags=["Projects"])
    def invite(id: uuid.UUID, b: Invite, u: User):
        core.limit("invite:" + str(u["id"]), 30, 60)
        with core.db() as c:
            p = mine(c, id, u, "owner")
            out = make_invitation(core, c, u, "project", id, b.email, b.role, p["title"])
            log(c, id, u, "invited a person")
            return out

    @r.put("/projects/{id}/members/{who}", tags=["Projects"])
    def member(id: uuid.UUID, who: uuid.UUID, b: Role, u: User):
        with core.db() as c:
            mine(c, id, u, "owner")
            if b.role != "owner" and who == u["id"] and c.execute("select count(*) as n from project_members where project_id = %s and role = 'owner'", (id,)).fetchone()["n"] < 2:
                raise HTTPException(409, "A project needs an owner. Make someone else an owner first.")
            if not c.execute("update project_members set role = %s where project_id = %s and user_id = %s", (b.role, id, who)).rowcount:
                raise HTTPException(404, "This person is not in the project.")
            log(c, id, u, "changed a role")
            return full(c, mine(c, id, u))

    @r.delete("/projects/{id}/members/{who}", status_code=204, tags=["Projects"])
    def leave(id: uuid.UUID, who: uuid.UUID, u: User):
        with core.db() as c:
            p = mine(c, id, u, "owner", "editor", "reader")
            if p["role"] != "owner" and who != u["id"]:
                raise HTTPException(403, "Only an owner can remove other people.")
            if c.execute("select count(*) filter (where role = 'owner' and user_id <> %s) as n from project_members where project_id = %s", (who, id)).fetchone()["n"] == 0:
                raise HTTPException(409, "A project needs an owner. Make someone else an owner first, or delete the project.")
            c.execute("delete from project_members where project_id = %s and user_id = %s", (id, who))
            log(c, id, u, "left the project" if who == u["id"] else "removed a person")

    # ---------- invitations, also for institutions ----------
    @r.get("/invitations", tags=["Invitations"])
    def invitations(u: User):
        with core.db() as c:
            return [{"id": str(i["id"]), "kind": i["kind"], "role": i["role"], "from": i["name"], "title": i["title"], "created": i["created"].isoformat()} for i in c.execute("select i.*, u.name, coalesce(p.title, o.name) as title from invitations i left join users u on u.id = i.invited_by left join projects p on i.kind = 'project' and p.id = i.target left join orgs o on i.kind = 'org' and o.id = i.target where lower(i.email) = %s and i.answered is null and i.expires > now() and coalesce(p.title, o.name) is not null order by i.created desc", (u["email"].lower(),))]

    def answer(c, i: dict | None, u: dict, yes: bool) -> dict:
        if not i:
            raise HTTPException(410, "This invitation was answered already or is too old.")
        c.execute("update invitations set answered = now(), accepted = %s where id = %s", (yes, i["id"]))
        if yes and i["kind"] == "project":
            if not c.execute("select 1 from projects where id = %s", (i["target"],)).fetchone():
                raise HTTPException(410, "This project does not exist any more.")
            c.execute("insert into project_members values (%s, %s, %s) on conflict do nothing", (i["target"], u["id"], i["role"]))
            log(c, i["target"], u, "joined the project")
        if yes and i["kind"] == "org":
            c.execute("insert into org_members (org_id, user_id, role) values (%s, %s, %s) on conflict do nothing", (i["target"], u["id"], i["role"]))
        if i["invited_by"]:
            core.notify(c, i["invited_by"], "research", f"{u['name']} {'accepted' if yes else 'declined'} your invitation", "", f"research-projects-{i['target']}" if i["kind"] == "project" else "community-orgs")
        return {"kind": i["kind"], "target": str(i["target"]), "accepted": yes}

    @r.post("/invitations/{id}", tags=["Invitations"])
    def respond(id: uuid.UUID, b: Answer, u: User):
        with core.db() as c:
            i = c.execute("select * from invitations where id = %s and lower(email) = %s and answered is null and expires > now() for update", (id, u["email"].lower())).fetchone()
            if i and core.s.mail_on and not u["verified"]:
                raise HTTPException(403, "Confirm your e-mail address first, so we know that this invitation is for you.")
            return answer(c, i, u, b.accept)

    @r.post("/invitations/link/{token}", tags=["Invitations"])
    def respond_link(token: str, b: Answer, u: User):
        """The secret in the link was sent to one address, so it works for whoever signs in with it."""
        with core.db() as c:
            return answer(c, c.execute("select * from invitations where token = %s and answered is null and expires > now() for update", (sec.token_hash(token[:100]),)).fetchone(), u, b.accept)

    @r.delete("/invitations/{id}", status_code=204, tags=["Invitations"])
    def withdraw(id: uuid.UUID, u: User):
        with core.db() as c:
            c.execute("delete from invitations i where id = %s and answered is null and (invited_by = %s or exists (select 1 from project_members m where m.project_id = i.target and m.user_id = %s and m.role = 'owner'))", (id, u["id"], u["id"]))

    @r.get("/public/projects", tags=["Community"])
    def discover(u: Maybe, q: str = "", at: int = 0):
        core.lab_open("community", u)
        n, off = page(at, 30)
        with core.db() as c:
            l = c.execute("select p.id, p.title, p.question, p.updated, left(p.doc->>'about', 400) as about, o.name as org, array(select u.name from project_members m join users u on u.id = m.user_id where m.project_id = p.id order by m.role = 'owner' desc limit 6) as people, count(*) over () as total from projects p left join orgs o on o.id = p.org_id where p.visibility = 'public' and p.review = 'approved' and (p.title ilike %s or p.question ilike %s) order by p.updated desc limit %s offset %s", (like(q), like(q), n, off)).fetchall()
            return {"total": l[0]["total"] if l else 0, "projects": [{k: (str(v) if k == "id" else v.isoformat() if k == "updated" else v) for k, v in x.items() if k != "total"} for x in l]}
    return r


def make_invitation(core: Core, c, u: dict, kind: str, target, email: str, role: str, title: str) -> dict:
    e = email.strip().lower()
    if "@" not in e:
        raise HTTPException(422, "This e-mail address is not complete.")
    table, key = ("project_members", "project_id") if kind == "project" else ("org_members", "org_id")
    x = c.execute(f"select u.id, exists (select 1 from {table} where {key} = %s and user_id = u.id) as member from users u where lower(email) = %s", (target, e)).fetchone()
    if x and x["member"]:
        raise HTTPException(409, "This person is a member already.")
    c.execute("delete from invitations where kind = %s and target = %s and lower(email) = %s and answered is null", (kind, target, e))
    t = sec.new_token()
    i = c.execute("insert into invitations (token, kind, target, email, role, invited_by, expires) values (%s, %s, %s, %s, %s, %s, now() + interval '14 days') returning id", (sec.token_hash(t), kind, target, e, role, u["id"])).fetchone()["id"]
    link = core.url("invitation-" + t)
    if x:
        core.notify(c, x["id"], "invitation", f"{u['name']} invites you to “{title}”", "Open your invitations to accept or decline.", "workspace-inbox")
    elif core.s.mail_on:
        core.mail(c, e, f"{u['name']} invites you to “{title}” in Synaptik", f"{u['name']} would like to work with you in Synaptik.\n\nOpen this link to answer. It works for 14 days:\n{link}\n\nIf you do not know this person, ignore this message.")
    # The answer does not say whether the address has an account.
    return {"id": str(i), "link": link, "mailed": core.s.mail_on}
