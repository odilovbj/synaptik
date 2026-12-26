"""Texts that editors manage, and what every visitor needs to know about this site."""
import json, re, uuid
from typing import Any, Literal
from fastapi import APIRouter, HTTPException, Request
from psycopg import errors
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from ..core import Core
from .ai import ready as ai_ready
from .discover import brian_ready

KINDS = ("homepage", "announcement", "news", "article", "faq", "laboratory", "resource", "help", "legal", "featured")
SCIENCE = ("article", "resource")  # scientific texts also need a scientific review
Kind = Literal["homepage", "announcement", "news", "article", "faq", "laboratory", "resource", "help", "legal", "featured"]


class Text(BaseModel):
    kind: Kind; slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,79}$"); title: str = Field(min_length=1, max_length=300); body: str = Field(default="", max_length=60_000); data: dict[str, Any] = {}; sort: int = 0; starts: str | None = None; ends: str | None = None


class Decision(BaseModel): approve: bool; note: str = Field(default="", max_length=3000)


def routes(core: Core) -> APIRouter:
    r, Maybe, need = APIRouter(prefix="/api"), core.Maybe, core.need
    LIVE = "x.status <> 'archived' and x.live is not null and (x.starts is null or x.starts <= now()) and (x.ends is null or x.ends > now())"

    @r.get("/site", tags=["Platform"])
    def site(u: Maybe):
        """Name, laboratories, features and texts of this site. Contains no secrets."""
        v = core.settings()
        with core.db() as c:
            texts = c.execute(f"select kind, slug, live, published from content x where {LIVE} and kind in ('homepage','announcement','laboratory','faq','featured') order by sort, published desc").fetchall()
            featured = c.execute("select t.user_id, t.id, t.title, t.summary, u.name from shared_trails t join users u on u.id = t.user_id where featured and t.status = 'approved' order by at desc limit 6").fetchall()
            papers = c.execute("select id, doi, pmid, title, year from publications where featured order by first_seen desc limit 12").fetchall()
            legal = c.execute(f"select slug, live->>'title' as title from content x where {LIVE} and kind = 'legal' order by sort").fetchall()
        preview = bool(u and "labs.preview" in u["may"])
        pick = lambda k: [{"slug": t["slug"], **t["live"], "at": t["published"].isoformat() if t["published"] else None} for t in texts if t["kind"] == k]
        return {"service": "synaptik", "site": v["site"], "theme": v["theme"], "maintenance": v["maintenance"], "registration": v["registration"]["open"], "mail": core.s.mail_on, "secret": core.sealer.ready,
                "labs": {k: {"on": x["on"], "sign_in": x["sign_in"], "note": x["note"], "preview": preview and not x["on"]} for k, x in v["labs"].items()}, "features": v["features"] | {"ai": ai_ready(core)}, "brian2": brian_ready(), "review": v["moderation"],
                "homepage": {t["slug"]: t for t in pick("homepage")}, "announcements": pick("announcement"), "laboratories": {t["slug"]: t for t in pick("laboratory")}, "faq": pick("faq"), "featured": pick("featured"), "legal": legal,
                "featured_trails": [{"owner": str(t["user_id"]), "id": t["id"], "title": t["title"], "summary": t["summary"], "by": t["name"]} for t in featured], "featured_papers": papers}

    @r.get("/texts", tags=["Platform"])
    def texts(kind: Literal["news", "article", "resource", "help", "legal", "faq"]):
        with core.db() as c:
            return [{"kind": kind, "slug": t["slug"], **t["live"], "at": t["published"].isoformat(), "reviewed_by": t["name"]} for t in c.execute(f"select slug, live, published, u.name from content x left join users u on u.id = x.science_by where {LIVE} and kind = %s order by sort, published desc limit 200", (kind,))]

    # ---------- editing ----------
    def full(c, id: uuid.UUID) -> dict:
        t = c.execute("select x.*, u.name as by from content x left join users u on u.id = x.updated_by where x.id = %s", (id,)).fetchone()
        if not t:
            raise HTTPException(404, "This text was not found.")
        return out(t) | {"revisions": [{**q, "at": q["at"].isoformat()} for q in c.execute("select r.n, r.title, r.body, r.data, r.at, u.name as by from content_revisions r left join users u on u.id = r.by_user where content_id = %s order by n desc", (id,))], "reviews": [{**q, "at": q["at"].isoformat()} for q in c.execute("select e.stage, e.decision, e.note, e.at, u.name as by from editorial_reviews e left join users u on u.id = e.by_user where target = %s order by e.at desc", (f"text:{id}",))]}

    def out(t: dict) -> dict:
        d = {k: t[k] for k in ("kind", "slug", "title", "body", "data", "sort", "status", "live")} | {"by": t["by"]}
        return d | {"id": str(t["id"]), "updated": t["updated"].isoformat(), "starts": t["starts"].isoformat() if t["starts"] else None, "ends": t["ends"].isoformat() if t["ends"] else None, "changed": t["live"] is not None and t["live"] != {"title": t["title"], "body": t["body"], "data": t["data"]}}

    @r.get("/admin/texts", tags=["Content administration"])
    def all_texts(u: dict = need("content.edit")):
        with core.db() as c:
            return [out(t) for t in c.execute("select x.*, u.name as by from content x left join users u on u.id = x.updated_by order by kind, sort, updated desc limit 2000")]

    @r.get("/admin/texts/{id}", tags=["Content administration"])
    def one(id: uuid.UUID, u: dict = need("content.edit")):
        with core.db() as c:
            return full(c, id)

    def keep(c, id, b: Text, u: dict) -> None:
        c.execute("insert into content_revisions (content_id, n, title, body, data, by_user) select %s, coalesce(max(n), 0) + 1, %s, %s, %s, %s from content_revisions where content_id = %s", (id, b.title, b.body, Jsonb(b.data), u["id"], id))

    @r.post("/admin/texts", status_code=201, tags=["Content administration"])
    def create(b: Text, req: Request, u: dict = need("content.edit")):
        try:
            with core.db() as c:
                id = c.execute("insert into content (kind, slug, title, body, data, sort, starts, ends, updated_by) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning id", (b.kind, b.slug, b.title, b.body, Jsonb(b.data), b.sort, b.starts, b.ends, u["id"])).fetchone()["id"]
                keep(c, id, b, u)
                core.audit(u, "text created", f"text:{b.kind}/{b.slug}", after={"title": b.title}, req=req, c=c)
                return full(c, id)
        except errors.UniqueViolation:
            raise HTTPException(409, "There is a text with this address already.")

    @r.put("/admin/texts/{id}", tags=["Content administration"])
    def save(id: uuid.UUID, b: Text, req: Request, u: dict = need("content.edit")):
        """Saves a draft. What visitors see changes only when the text is published."""
        with core.db() as c:
            t = c.execute("select * from content where id = %s for update", (id,)).fetchone()
            if not t:
                raise HTTPException(404, "This text was not found.")
            c.execute("update content set title = %s, body = %s, data = %s, sort = %s, starts = %s, ends = %s, status = 'draft', science_by = null, updated_by = %s, updated = now() where id = %s", (b.title, b.body, Jsonb(b.data), b.sort, b.starts, b.ends, u["id"], id))
            if (t["title"], t["body"], t["data"]) != (b.title, b.body, b.data):
                keep(c, id, b, u)
            core.audit(u, "text changed", f"text:{t['kind']}/{t['slug']}", before={"title": t["title"], "length": len(t["body"])}, after={"title": b.title, "length": len(b.body)}, req=req, c=c)
            return full(c, id)

    @r.post("/admin/texts/{id}/submit", tags=["Content administration"])
    def submit(id: uuid.UUID, req: Request, u: dict = need("content.edit")):
        with core.db() as c:
            t = c.execute("select * from content where id = %s for update", (id,)).fetchone()
            if not t or t["status"] != "draft":
                raise HTTPException(409, "Only a draft can be sent for review.")
            if not t["body"].strip() and t["kind"] not in ("homepage", "featured"):
                raise HTTPException(422, "This text is empty.")
            if t["kind"] in SCIENCE and not re.search(r"https?://|doi", t["body"], re.I):
                raise HTTPException(422, "A scientific text needs at least one source with a link or DOI.")
            to = "science_review" if t["kind"] in SCIENCE else "editorial_review"
            c.execute("update content set status = %s where id = %s", (to, id))
            c.execute("insert into editorial_reviews (target, stage, decision, by_user) values (%s, 'submitted', 'sent', %s)", (f"text:{id}", u["id"]))
            core.audit(u, "text sent for review", f"text:{t['kind']}/{t['slug']}", req=req, c=c)
            return full(c, id)

    @r.post("/admin/texts/{id}/review/{stage}", tags=["Content administration"])
    def review(id: uuid.UUID, stage: Literal["scientific", "editorial"], b: Decision, req: Request, u: dict = need("admin.enter")):
        if ("content.science" if stage == "scientific" else "content.publish") not in u["may"]:
            raise HTTPException(403, "Your account does not have permission for this review.")
        with core.db() as c:
            t = c.execute("select * from content where id = %s for update", (id,)).fetchone()
            if not t or t["status"] != ("science_review" if stage == "scientific" else "editorial_review"):
                raise HTTPException(409, "This text is not at this step.")
            if stage == "scientific" and t["updated_by"] == u["id"]:
                raise HTTPException(403, "Someone other than the author has to give the scientific review.")
            if not b.approve and not b.note.strip():
                raise HTTPException(422, "Say what has to change.")
            c.execute("insert into editorial_reviews (target, stage, decision, note, by_user) values (%s, %s, %s, %s, %s)", (f"text:{id}", stage, "approved" if b.approve else "returned", b.note, u["id"]))
            if not b.approve: c.execute("update content set status = 'draft' where id = %s", (id,))
            elif stage == "scientific": c.execute("update content set status = 'editorial_review', science_by = %s where id = %s", (u["id"], id))
            else: c.execute("update content set status = 'published', live = %s, published = now() where id = %s", (Jsonb({"title": t["title"], "body": t["body"], "data": t["data"]}), id))
            if t["updated_by"] and t["updated_by"] != u["id"]:
                core.notify(c, t["updated_by"], "course", f"“{t['title']}”: {stage} review {'passed' if b.approve else 'asks for changes'}", b.note, "")
            core.audit(u, f"{stage} review: {'approved' if b.approve else 'returned'}", f"text:{t['kind']}/{t['slug']}", after={"note": b.note}, req=req, c=c)
            return full(c, id)

    @r.post("/admin/texts/{id}/restore/{n}", tags=["Content administration"])
    def restore(id: uuid.UUID, n: int, req: Request, u: dict = need("content.edit")):
        """Puts an earlier revision into the draft. It goes through review like any other change."""
        with core.db() as c:
            q = c.execute("select * from content_revisions where content_id = %s and n = %s", (id, n)).fetchone()
            t = c.execute("select * from content where id = %s", (id,)).fetchone()
        if not q or not t:
            raise HTTPException(404, "This revision was not found.")
        return save(id, Text(kind=t["kind"], slug=t["slug"], title=q["title"], body=q["body"], data=q["data"], sort=t["sort"], starts=t["starts"].isoformat() if t["starts"] else None, ends=t["ends"].isoformat() if t["ends"] else None), req, u)

    @r.post("/admin/texts/{id}/archive", status_code=204, tags=["Content administration"])
    def archive(id: uuid.UUID, req: Request, u: dict = need("content.publish")):
        with core.db() as c:
            t = c.execute("update content set status = case when status = 'archived' then 'draft' else 'archived' end where id = %s returning kind, slug, status", (id,)).fetchone()
            if not t:
                raise HTTPException(404, "This text was not found.")
            core.audit(u, "text " + ("archived" if t["status"] == "archived" else "taken out of the archive"), f"text:{t['kind']}/{t['slug']}", req=req, c=c)

    @r.delete("/admin/texts/{id}", status_code=204, tags=["Content administration"])
    def delete(id: uuid.UUID, req: Request, u: dict = need("content.edit")):
        with core.db() as c:
            t = c.execute("delete from content where id = %s and live is null returning kind, slug", (id,)).fetchone()
            if not t:
                raise HTTPException(409, "A text that was published can be archived, not deleted.")
            core.audit(u, "text deleted", f"text:{t['kind']}/{t['slug']}", req=req, c=c)
    return r


__all__ = ["routes", "json", "KINDS"]
