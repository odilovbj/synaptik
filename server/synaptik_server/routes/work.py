"""Saved work, earlier versions, sharing with everyone, and small groups that edit the same trails."""
import datetime as dt, json, re, uuid
from typing import Any, Literal
from fastapi import APIRouter, HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from ..core import Core

KINDS = ("trail", "simulation", "dataset", "project", "notebook", "reference", "session", "annotation", "progress", "settings", "notice", "portfolio", "research", "experiment", "chat", "hypothesis", "repro", "analysis")
KIND = Literal["trail", "simulation", "dataset", "project", "notebook", "reference", "session", "annotation", "progress", "settings", "notice", "portfolio", "research", "experiment", "chat", "hypothesis", "repro", "analysis"]
LINK_TYPES = ("exact", "evidence", "analogy", "context")


class Item(BaseModel): id: str = Field(max_length=120); kind: KIND; title: str = Field(max_length=1000); updated: dt.datetime; data: Any
class Share(BaseModel): title: str = Field(max_length=500); json_: str = Field(alias="json", max_length=2_000_000); summary: str = Field(default="", max_length=600)
class GroupIn(BaseModel): name: str = Field(min_length=1, max_length=80)
class Member(BaseModel): email: str = Field(max_length=254); role: Literal["editor", "reader"] = "editor"
class GroupTrail(BaseModel): data: dict[str, Any]; rev: int = Field(ge=0)


def is_trail(d: Any) -> bool:
    return isinstance(d, dict) and d.get("format") == "synaptik-trail" and d.get("version") == 1 and all(isinstance(d.get(k), list) for k in ("steps", "links", "runs", "sources"))


def index_trail(c, uid, tid: str, d: dict) -> None:
    """Writes the steps and links of a trail into their own tables, for search and statistics."""
    c.execute("delete from trail_nodes where user_id = %s and trail_id = %s", (uid, tid))
    c.execute("delete from trail_links where user_id = %s and trail_id = %s", (uid, tid))
    seen = set()
    for s in d["steps"][:500]:
        if isinstance(s, dict) and s.get("id") and s["id"] not in seen:
            seen.add(s["id"])
            c.execute("insert into trail_nodes values (%s, %s, %s, %s, %s, %s, %s)", (uid, tid, str(s["id"])[:80], str(s.get("kind", "note"))[:30], str(s.get("title", ""))[:500], str(s.get("by", "person"))[:10], str(s["go"])[:120] if s.get("go") else None))
    done = set()
    for x in d["links"][:500]:
        if isinstance(x, dict) and x.get("id") and x["id"] not in done and x.get("type") in LINK_TYPES:
            done.add(x["id"])
            c.execute("insert into trail_links values (%s, %s, %s, %s, %s, %s)", (uid, tid, str(x["id"])[:80], str(x.get("from", ""))[:80], str(x.get("to", ""))[:80], x["type"]))


def note_publications(c, uid, tid: str, d: dict) -> None:
    c.execute("delete from citations where user_id = %s and trail_id = %s", (uid, tid))
    for s in d["sources"][:300]:
        if not isinstance(s, dict) or not (s.get("doi") or str(s.get("id", "")).startswith("pmid:")):
            continue
        pid = ("doi:" + str(s["doi"]).lower()) if s.get("doi") else str(s["id"])
        y = re.search(r"\b(19|20)\d\d\b", str(s.get("citation", "")))
        c.execute("insert into publications (id, doi, pmid, title, year) values (%s, %s, %s, %s, %s) on conflict (id) do nothing", (pid[:300], s.get("doi"), str(s["id"])[5:] if str(s.get("id", "")).startswith("pmid:") else None, str(s.get("citation", ""))[:1000], int(y.group()) if y else None))
        c.execute("insert into citations values (%s, %s, %s) on conflict do nothing", (pid[:300], uid, tid))


def routes(core: Core) -> APIRouter:
    r, User, Maybe = APIRouter(prefix="/api"), core.User, core.Maybe
    row = lambda x: {"id": x["id"], "kind": x["kind"], "title": x["title"], "updated": x["updated"].isoformat(), "data": x["data"]}

    @r.get("/items", tags=["Saved work"])
    def items(u: User):
        with core.db() as c:
            return [row(x) for x in c.execute("select id, kind, title, updated, data from items where user_id = %s order by updated desc", (u["id"],))]

    @r.put("/items/{id}", status_code=204, tags=["Saved work"])
    def put_item(id: str, b: Item, u: User):
        if b.id != id:
            raise HTTPException(422, "The item identifiers do not match.")
        with core.db() as c:
            n = c.execute("select count(*) as n, coalesce(sum(pg_column_size(data)), 0) as size from items where user_id = %s and id <> %s", (u["id"], id)).fetchone()
            if n["n"] >= 5000 or n["size"] > 200_000_000:
                raise HTTPException(413, "Your account is full. Export and delete some work first.")
            old = c.execute("select kind, title, updated, data from items where user_id = %s and id = %s for update", (u["id"], id)).fetchone()
            if old and old["updated"] > b.updated:
                return
            if old and old["data"] != b.data and old["kind"] not in ("progress", "settings", "chat"):
                last = c.execute("select max(at) as at from item_versions where user_id = %s and id = %s", (u["id"], id)).fetchone()["at"]
                if not last or (b.updated - last).total_seconds() > 600:
                    c.execute("insert into item_versions values (%s, %s, %s, %s, %s) on conflict do nothing", (u["id"], id, old["updated"], old["title"], Jsonb(old["data"])))
                    c.execute("delete from item_versions where user_id = %s and id = %s and at not in (select at from item_versions where user_id = %s and id = %s order by at desc limit 12)", (u["id"], id, u["id"], id))
            c.execute("insert into items (user_id, id, kind, title, updated, data) values (%s, %s, %s, %s, %s, %s) on conflict (user_id, id) do update set kind = excluded.kind, title = excluded.title, updated = excluded.updated, data = excluded.data", (u["id"], id, b.kind, b.title, b.updated, Jsonb(b.data)))
            if b.kind == "trail" and is_trail(b.data):
                index_trail(c, u["id"], id, b.data)
            if b.kind == "simulation" and isinstance(b.data, dict) and b.data.get("model") and not old:
                c.execute("insert into simulation_runs (user_id, item_id, model, engine, model_version, params) values (%s, %s, %s, 'browser', %s, %s)", (u["id"], id, str(b.data["model"])[:40], str(b.data.get("version", "1"))[:20], Jsonb(b.data.get("p") or {})))
            if b.kind == "progress" and isinstance(b.data, dict) and isinstance(b.data.get("done"), dict):
                for k in list(b.data["done"])[:500]:
                    c.execute("insert into lesson_progress (user_id, lesson_id) values (%s, %s) on conflict do nothing", (u["id"], str(k)[:80]))

    @r.delete("/items/{id}", status_code=204, tags=["Saved work"])
    def del_item(id: str, u: User):
        with core.db() as c:
            c.execute("delete from items where user_id = %s and id = %s", (u["id"], id))

    @r.get("/items/{id}/versions", tags=["Saved work"])
    def versions(id: str, u: User):
        with core.db() as c:
            return [{"at": x["at"].isoformat(), "title": x["title"], "data": x["data"]} for x in c.execute("select at, title, data from item_versions where user_id = %s and id = %s order by at desc", (u["id"], id))]

    # ---------- trails for everyone ----------
    @r.get("/shared", tags=["Published trails"])
    def shared(u: Maybe):
        core.lab_open("trails", u)
        me = u["id"] if u else None
        with core.db() as c:
            return [{"id": x["id"], "title": x["title"], "at": x["at"].isoformat(), "owner": x["name"], "username": x["username"] if x["public"] else None, "ownerId": str(x["user_id"]), "mine": x["user_id"] == me, "status": x["status"], "note": x["review_note"] if x["user_id"] == me else None, "featured": x["featured"], "summary": x["summary"], "json": json.dumps(x["data"])}
                    for x in c.execute("select t.*, u.name, p.username, p.public from shared_trails t join users u on u.id = t.user_id left join profiles p on p.user_id = u.id where t.status = 'approved' or t.user_id = %s order by t.featured desc, t.at desc limit 200", (me,))]

    @r.put("/shared/{id}", tags=["Published trails"])
    def share(id: str, b: Share, req: Request, u: dict = core.need("trails.publish")):
        core.verified(u)
        try:
            d = json.loads(b.json_)
        except ValueError:
            d = None
        if not is_trail(d) or d.get("id") != id:
            raise HTTPException(422, "This is not a Synaptik trail.")
        review = core.settings()["moderation"]["review_trails"] and "moderate" not in u["may"]
        with core.db() as c:
            if c.execute("select count(*) as n from shared_trails where user_id = %s and id <> %s", (u["id"], id)).fetchone()["n"] >= 50:
                raise HTTPException(409, "You can share up to 50 trails.")
            if not c.execute("select 1 from items where user_id = %s and id = %s", (u["id"], id)).fetchone():
                c.execute("insert into items (user_id, id, kind, title, updated, data) values (%s, %s, 'trail', %s, now(), %s)", (u["id"], id, b.title, Jsonb(d)))
                index_trail(c, u["id"], id, d)
            status = "pending" if review else "approved"
            c.execute("insert into shared_trails (user_id, id, title, data, status, summary) values (%s, %s, %s, %s, %s, %s) on conflict (user_id, id) do update set title = excluded.title, data = excluded.data, status = excluded.status, summary = excluded.summary, at = now(), reviewed = null, reviewed_by = null, review_note = null", (u["id"], id, b.title, Jsonb(d), status, b.summary))
            c.execute("insert into shared_trail_versions (user_id, id, n, title, data) select %s, %s, coalesce(max(n), 0) + 1, %s, %s from shared_trail_versions where user_id = %s and id = %s", (u["id"], id, b.title, Jsonb(d), u["id"], id))
            note_publications(c, u["id"], id, d)
            if review:
                for m in c.execute("select u.id from users u join role_permissions p on p.role = u.role and p.permission = 'moderate' where u.status = 'active' limit 50").fetchall():
                    core.notify(c, m["id"], "community", "A trail is waiting for review", b.title, "")
        core.count("trails", "offered")
        return {"status": status}

    @r.delete("/shared/{id}", status_code=204, tags=["Published trails"])
    def unshare(id: str, u: User):
        with core.db() as c:
            c.execute("delete from shared_trails where user_id = %s and id = %s", (u["id"], id))

    @r.get("/shared/{owner}/{id}/versions", tags=["Published trails"])
    def shared_versions(owner: uuid.UUID, id: str, u: Maybe):
        core.lab_open("trails", u)
        with core.db() as c:
            if not c.execute("select 1 from shared_trails where user_id = %s and id = %s and (status = 'approved' or user_id = %s)", (owner, id, u["id"] if u else None)).fetchone():
                raise HTTPException(404, "This trail was not found.")
            return [{"n": x["n"], "at": x["at"].isoformat(), "title": x["title"], "json": json.dumps(x["data"])} for x in c.execute("select n, at, title, data from shared_trail_versions where user_id = %s and id = %s order by n desc limit 30", (owner, id))]

    # ---------- groups: several people, one trail, no silent overwriting ----------
    def role(c, g: uuid.UUID, u: dict) -> str:
        x = c.execute("select role from group_members where group_id = %s and user_id = %s", (g, u["id"])).fetchone()
        if not x:
            raise HTTPException(404, "This group was not found.")
        return x["role"]

    @r.get("/groups", tags=["Groups"])
    def groups(u: User):
        with core.db() as c:
            out = []
            for g in c.execute("select g.id, g.name, m.role from groups g join group_members m on m.group_id = g.id where m.user_id = %s order by g.created", (u["id"],)).fetchall():
                m = c.execute("select u.id, u.name, m.role from group_members m join users u on u.id = m.user_id where group_id = %s order by m.role desc, u.name", (g["id"],)).fetchall()
                t = c.execute("select t.id, t.title, t.updated, coalesce(u.name, 'a former member') as by from group_trails t left join users u on u.id = t.saved_by where group_id = %s order by t.updated desc", (g["id"],)).fetchall()
                out.append({"id": str(g["id"]), "name": g["name"], "role": g["role"], "members": [{"id": str(x["id"]), "name": x["name"], "role": x["role"]} for x in m], "trails": [{"id": x["id"], "title": x["title"], "by": x["by"], "updated": x["updated"].isoformat()} for x in t]})
            return out

    @r.post("/groups", status_code=201, tags=["Groups"])
    def new_group(b: GroupIn, u: User, req: Request):
        with core.db() as c:
            def make():
                if c.execute("select count(*) as n from group_members where user_id = %s and role = 'owner'", (u["id"],)).fetchone()["n"] >= 20:
                    raise HTTPException(409, "You can own up to 20 groups.")
                g = c.execute("insert into groups (name) values (%s) returning id", (b.name.strip(),)).fetchone()["id"]
                c.execute("insert into group_members values (%s, %s, 'owner')", (g, u["id"]))
                return {"id": str(g)}
            return core.once(c, u, req, make)

    @r.post("/groups/{g}/members", status_code=204, tags=["Groups"])
    def add_member(g: uuid.UUID, b: Member, u: User):
        core.limit("member:" + str(u["id"]), 30, 60)
        with core.db() as c:
            if role(c, g, u) != "owner":
                raise HTTPException(403, "Only the owner can add members.")
            m = c.execute("select id from users where lower(email) = %s", (b.email.strip().lower(),)).fetchone()
            if not m:
                raise HTTPException(404, "Nobody with this e-mail has an account here.")
            c.execute("insert into group_members values (%s, %s, %s) on conflict (group_id, user_id) do update set role = excluded.role where group_members.role <> 'owner'", (g, m["id"], b.role))
            name = c.execute("select name from groups where id = %s", (g,)).fetchone()["name"]
            core.notify(c, m["id"], "invitation", f"{u['name']} added you to the group {name}", "You can work on the same trails there.", "account-groups")

    @r.delete("/groups/{g}/members/{m}", status_code=204, tags=["Groups"])
    def drop_member(g: uuid.UUID, m: uuid.UUID, u: User):
        with core.db() as c:
            if role(c, g, u) != "owner" and m != u["id"]:
                raise HTTPException(403, "Only the owner can remove other members.")
            c.execute("delete from group_members where group_id = %s and user_id = %s and role <> 'owner'", (g, m))

    @r.delete("/groups/{g}", status_code=204, tags=["Groups"])
    def drop_group(g: uuid.UUID, u: User):
        with core.db() as c:
            if role(c, g, u) != "owner":
                raise HTTPException(403, "Only the owner can delete the group.")
            c.execute("delete from groups where id = %s", (g,))

    @r.get("/groups/{g}/trails/{id}", tags=["Groups"])
    def get_group_trail(g: uuid.UUID, id: str, u: User):
        with core.db() as c:
            role(c, g, u)
            t = c.execute("select data, rev from group_trails where group_id = %s and id = %s", (g, id)).fetchone()
            if not t:
                raise HTTPException(404, "This trail was not found.")
            return t

    @r.put("/groups/{g}/trails/{id}", tags=["Groups"])
    def put_group_trail(g: uuid.UUID, id: str, b: GroupTrail, u: User):
        if not is_trail(b.data) or b.data.get("id") != id:
            raise HTTPException(422, "This is not a Synaptik trail.")
        title = str(b.data.get("title", ""))[:500]
        with core.db() as c:
            if role(c, g, u) == "reader":
                raise HTTPException(403, "You can read this group but not change it.")
            if b.rev == 0:
                x = c.execute("insert into group_trails (group_id, id, title, data, saved_by) values (%s, %s, %s, %s, %s) on conflict do nothing returning rev", (g, id, title, Jsonb(b.data), u["id"])).fetchone()
            else:
                x = c.execute("update group_trails set title = %s, data = %s, saved_by = %s, updated = now(), rev = rev + 1 where group_id = %s and id = %s and rev = %s returning rev", (title, Jsonb(b.data), u["id"], g, id, b.rev)).fetchone()
            if not x:
                raise HTTPException(409, "Someone saved a newer version. Open the group's version, compare it with yours, and save again.")
            return {"rev": x["rev"]}
    return r
