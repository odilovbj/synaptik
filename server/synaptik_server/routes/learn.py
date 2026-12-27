"""Academy: courses that people of this server write and review, enrolment, finished lessons, certificates."""
import json, pathlib, secrets as rnd
from typing import Any, Literal
from fastapi import APIRouter, HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from ..core import Core

SLUG = r"^[a-z0-9][a-z0-9-]{1,59}$"
BUILT_IN = pathlib.Path(__file__).resolve().parent.parent / "courses.json"


class Option(BaseModel): t: str = Field(min_length=1, max_length=400); why: str = Field(default="", max_length=1000)
class Exercise(BaseModel):
    k: Literal["choice", "order", "short", "match", "label", "number"]; q: str = Field(min_length=3, max_length=1000); story: str | None = Field(default=None, max_length=4000)
    o: list[Option] | None = Field(default=None, max_length=8); a: int | None = None; items: list[str] | None = Field(default=None, max_length=10); pairs: list[list[str]] | None = Field(default=None, max_length=8); must: list[list[str]] | None = Field(default=None, max_length=8); model: str | None = Field(default=None, max_length=2000); why: str = Field(default="", max_length=2000)
    predict: bool | None = None; fig: Literal["neuron", "synapse", "spike", "membrane", "loops", "ltp", "tube"] | None = None; lo: float | None = None; hi: float | None = None; unit: str | None = Field(default=None, max_length=40); miss: str | None = Field(default=None, max_length=1000)


class Embed(BaseModel):
    """Something to do inside a section: a model, a drawing, structures of the brain, or a link."""
    t: Literal["hh", "synapse", "stdp", "memory", "map", "samples", "nernst", "lif", "sum", "dose", "drift", "ci", "fig", "brain", "link"]; id: Literal["neuron", "synapse", "spike", "membrane", "loops", "ltp", "tube"] | None = None; parts: list[str] | None = Field(default=None, max_length=12); say: str | None = Field(default=None, max_length=600); to: str | None = Field(default=None, max_length=150, pattern=r"^[a-z][A-Za-z0-9-]*$"); name: str | None = Field(default=None, max_length=160)


class Part(BaseModel): h: str = Field(min_length=1, max_length=200); p: list[str] = Field(max_length=30); everyday: str | None = Field(default=None, max_length=3000); deeper: list[str] | None = Field(default=None, max_length=12); expert: list[str] | None = Field(default=None, max_length=12); e: Embed | None = None
class Ref(BaseModel): c: str = Field(min_length=5, max_length=600); doi: str | None = Field(default=None, pattern=r"^10\.\d{4,9}/\S+$"); url: str | None = Field(default=None, pattern=r"^https://\S+$", max_length=600); say: str = Field(default="", max_length=500)
class Go(BaseModel): to: str = Field(max_length=150, pattern=r"^[a-z][A-Za-z0-9-]*$"); name: str = Field(min_length=1, max_length=160)
class Doc(BaseModel):
    why: str = Field(default="", max_length=2000); objectives: list[str] = Field(default=[], max_length=10); needs: list[str] = Field(default=[], max_length=10); parts: list[Part] = Field(default=[], max_length=20); steps: dict[str, Any] | None = None; terms: list[list[str]] = Field(default=[], max_length=40); use: list[str] = Field(default=[], max_length=10)
    myths: list[list[str]] = Field(default=[], max_length=12); checks: list[Exercise] = Field(default=[], max_length=30); summary: list[str] = Field(default=[], max_length=12); read: list[Ref] = Field(default=[], max_length=30); links: list[Go] = Field(default=[], max_length=12)


class Lesson(BaseModel): id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,79}$"); title: str = Field(min_length=2, max_length=200); intro: str = Field(default="", max_length=2000); minutes: int = Field(default=10, ge=1, le=240); doc: Doc = Doc()
class Module(BaseModel): title: str = Field(min_length=2, max_length=200); lessons: list[Lesson] = Field(max_length=40)
class Course(BaseModel):
    id: str = Field(pattern=SLUG); title: str = Field(min_length=3, max_length=200); about: str = Field(default="", max_length=3000); path: str = Field(default="", max_length=80); level: Literal["Beginner", "Intermediate", "Advanced"] = "Beginner"; objectives: list[str] = Field(default=[], max_length=10); needs: list[str] = Field(default=[], max_length=10); byline: str = Field(default="", max_length=200); modules: list[Module] = Field(max_length=30)


class Decision(BaseModel): approve: bool; note: str = Field(default="", max_length=3000)


def write_course(c, b: Course, author, source: str, status: str) -> None:
    c.execute("insert into courses (id, title, about, path, level, objectives, needs, byline, source, status, author) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) on conflict (id) do update set title = excluded.title, about = excluded.about, path = excluded.path, level = excluded.level, objectives = excluded.objectives, needs = excluded.needs, byline = excluded.byline, updated = now()", (b.id, b.title, b.about, b.path, b.level, Jsonb(b.objectives), Jsonb(b.needs), b.byline, source, status, author))
    c.execute("delete from course_modules where course_id = %s", (b.id,))
    for i, m in enumerate(b.modules, 1):
        mid = c.execute("insert into course_modules (course_id, n, title) values (%s, %s, %s) returning id", (b.id, i, m.title)).fetchone()["id"]
        for k, l in enumerate(m.lessons, 1):
            # A lesson that Synaptik brings itself can be part of several courses, so it gets an identifier of its own here.
            lid = f"{b.id}--{l.id}" if source == "built-in" else l.id
            c.execute("insert into lessons (id, module_id, n, title, intro, minutes, doc, built_in) values (%s, %s, %s, %s, %s, %s, %s, %s)", (lid, mid, k, l.title, l.intro, l.minutes, Jsonb(l.doc.model_dump(exclude_none=True)), source == "built-in"))


def sync_built_in(core: Core) -> None:
    """The courses that come with Synaptik are written into the database at start, so enrolment and certificates know them."""
    if not BUILT_IN.is_file():
        return
    want = [Course(**x) for x in json.loads(BUILT_IN.read_text("utf-8"))]
    with core.db() as c:
        c.execute("select pg_advisory_xact_lock(74212)")
        for x in want:
            write_course(c, x, None, "built-in", "published")
        c.execute("update courses set status = 'archived' where source = 'built-in' and not id = any(%s)", ([x.id for x in want],))


def draft_of(c, x: dict) -> dict:
    mods: dict[Any, dict] = {}
    for l in c.execute("select m.n as mn, m.title as mt, l.* from course_modules m left join lessons l on l.module_id = m.id where m.course_id = %s order by m.n, l.n", (x["id"],)):
        m = mods.setdefault(l["mn"], {"title": l["mt"], "lessons": []})
        if l["id"]:
            m["lessons"].append({"id": bare(x, l["id"]), "title": l["title"], "intro": l["intro"], "minutes": l["minutes"], "doc": l["doc"]})
    return {k: x[k] for k in ("id", "title", "about", "path", "level", "objectives", "needs", "byline")} | {"modules": list(mods.values())}


def bare(course: dict, lesson: str) -> str:
    return lesson[len(course["id"]) + 2:] if course["source"] == "built-in" else lesson


def routes(core: Core) -> APIRouter:
    r, User, Maybe, need = APIRouter(prefix="/api"), core.User, core.Maybe, core.need

    @r.get("/courses", tags=["Academy"])
    def courses(u: Maybe):
        """Published courses that people of this server wrote, with who wrote and reviewed them."""
        core.lab_open("academy", u)
        with core.db() as c:
            return [x["live"] | {"author": x["byline"] or x["an"], "reviewed_by": x["sn"], "reviewed_at": x["science_at"].isoformat() if x["science_at"] else None, "published": x["published"].isoformat()} for x in c.execute("select x.live, x.byline, x.science_at, x.published, a.name as an, s.name as sn from courses x left join users a on a.id = x.author left join users s on s.id = x.science_by where x.live is not null and x.source = 'editor' and x.status <> 'archived' order by x.title")]

    @r.get("/learning", tags=["Academy"])
    def learning(u: User):
        with core.db() as c:
            return {"done": {x["lesson_id"]: x["finished"].isoformat() for x in c.execute("select lesson_id, finished from lesson_progress where user_id = %s", (u["id"],))}, "enrolled": {x["course_id"]: {"started": x["started"].isoformat(), "finished": x["finished"].isoformat() if x["finished"] else None} for x in c.execute("select * from enrollments where user_id = %s", (u["id"],))},
                    "certificates": [{"code": x["code"], "course": x["course_id"], "title": x["course_title"], "person": x["person"], "issued": x["issued"].isoformat()} for x in c.execute("select * from certificates where user_id = %s order by issued desc", (u["id"],))]}

    def course(c, id: str) -> dict:
        x = c.execute("select * from courses where id = %s and ((source = 'built-in' and status = 'published') or (live is not null and status <> 'archived'))", (id,)).fetchone()
        if not x:
            raise HTTPException(404, "This course was not found.")
        return x

    def lesson_ids(c, x: dict) -> list[str]:
        if x["source"] == "editor":
            return [l["id"] for m in x["live"]["modules"] for l in m["lessons"]]
        return [bare(x, l["id"]) for l in c.execute("select l.id from lessons l join course_modules m on m.id = l.module_id where m.course_id = %s", (x["id"],))]

    @r.post("/courses/{id}/enroll", status_code=204, tags=["Academy"])
    def enroll(id: str, u: User):
        with core.db() as c:
            course(c, id)
            c.execute("insert into enrollments (course_id, user_id) values (%s, %s) on conflict do nothing", (id, u["id"]))
        core.count("academy", "enrolled")

    @r.delete("/courses/{id}/enroll", status_code=204, tags=["Academy"])
    def leave(id: str, u: User):
        with core.db() as c:
            c.execute("delete from enrollments where course_id = %s and user_id = %s", (id, u["id"]))

    @r.post("/courses/{id}/certificate", tags=["Academy"])
    def certificate(id: str, u: User):
        """Only for a person who finished every lesson of the course."""
        core.feature("certificates")
        with core.db() as c:
            x = course(c, id)
            want = lesson_ids(c, x)
            have = {l["lesson_id"] for l in c.execute("select lesson_id from lesson_progress where user_id = %s", (u["id"],))}
            left = [l for l in want if l not in have]
            if not want or left:
                raise HTTPException(409, f"Finish all lessons of this course first. {len(left)} left.")
            c.execute("insert into enrollments (course_id, user_id, finished) values (%s, %s, now()) on conflict (course_id, user_id) do update set finished = coalesce(enrollments.finished, now())", (id, u["id"]))
            y = c.execute("select * from certificates where user_id = %s and course_id = %s", (u["id"], id)).fetchone()
            if not y:
                y = c.execute("insert into certificates (code, user_id, course_id, course_title, person) values (%s, %s, %s, %s, %s) returning *", ("SYN-" + "-".join(rnd.token_hex(2).upper() for _ in range(3)), u["id"], id, x["title"], u["name"])).fetchone()
                core.notify(c, u["id"], "course", f"You finished “{x['title']}”", "Your certificate of completion is ready.", "academy-certificates")
        return {"code": y["code"], "title": y["course_title"], "person": y["person"], "issued": y["issued"].isoformat()}

    @r.get("/certificates/{code}", tags=["Academy"])
    def verify(code: str, req: Request):
        """Anyone who holds the code can check a certificate."""
        core.limit("cert:" + core.ip(req), 60, 10)
        with core.db() as c:
            y = c.execute("select person, course_title, issued from certificates where code = %s", (code.strip().upper()[:40],)).fetchone()
        return {"valid": True, "person": y["person"], "title": y["course_title"], "issued": y["issued"].isoformat(), "means": "This person answered the questions in every lesson of this course. It is not a degree or a professional qualification."} if y else {"valid": False}

    # ---------- writing and reviewing courses ----------
    def problems(d: dict) -> list[str]:
        """What a scientific course needs before anybody reviews it."""
        out = []
        ls = [l for m in d["modules"] for l in m["lessons"]]
        if not ls: out.append("The course has no lessons.")
        if not d["objectives"]: out.append("The course has no learning objectives.")
        for l in ls:
            x = l["doc"]
            miss = [n for k, n in (("objectives", "learning objectives"), ("parts", "an explanation"), ("checks", "questions"), ("summary", "a summary"), ("read", "sources")) if not x.get(k)]
            if miss: out.append(f"“{l['title']}” has no {', no '.join(miss)}.")
            for q in x.get("checks", []):
                if q["k"] == "choice" and (not q.get("o") or q.get("a") is None or not 0 <= q["a"] < len(q["o"])): out.append(f"A question in “{l['title']}” has no right answer.")
                elif q["k"] == "choice" and any(not o.get("why") for i, o in enumerate(q["o"]) if i != q["a"]): out.append(f"A wrong answer in “{l['title']}” has no explanation: {q['q'][:60]}")
                elif q["k"] == "order" and len(q.get("items") or []) < 3: out.append(f"A sequence in “{l['title']}” needs at least three steps.")
                elif q["k"] == "match" and len(q.get("pairs") or []) < 2: out.append(f"A matching question in “{l['title']}” needs at least two pairs.")
                elif q["k"] == "label" and not q.get("fig"): out.append(f"A labelling question in “{l['title']}” has no drawing.")
                elif q["k"] == "number" and (q.get("lo") is None or q.get("hi") is None or q["lo"] > q["hi"] or not q.get("miss")): out.append(f"A number question in “{l['title']}” needs a range and a hint for wrong answers.")
                elif q["k"] == "short" and not (q.get("must") and q.get("model")): out.append(f"A short answer in “{l['title']}” needs key words and a model answer.")
        return out

    @r.get("/admin/courses", tags=["Course administration"])
    def all_courses(u: dict = need("courses.manage")):
        with core.db() as c:
            return [{"id": x["id"], "title": x["title"], "path": x["path"], "level": x["level"], "source": x["source"], "status": x["status"], "live": x["live"] is not None or x["source"] == "built-in", "updated": x["updated"].isoformat(), "author": x["byline"] or x["an"], "enrolled": x["enrolled"], "finished": x["finished"], "lessons": x["lessons"]} for x in c.execute("select x.*, a.name as an, (select count(*) from enrollments e where e.course_id = x.id) as enrolled, (select count(*) from certificates e where e.course_id = x.id) as finished, (select count(*) from lessons l join course_modules m on m.id = l.module_id where m.course_id = x.id) as lessons from courses x left join users a on a.id = x.author order by x.source desc, x.title").fetchall()]

    def get(c, id: str, lock: bool = False) -> dict:
        x = c.execute("select * from courses where id = %s" + (" for update" if lock else ""), (id,)).fetchone()
        if not x:
            raise HTTPException(404, "This course was not found.")
        return x

    @r.get("/admin/courses/{id}", tags=["Course administration"])
    def one(id: str, u: dict = need("courses.manage")):
        with core.db() as c:
            x = get(c, id); d = draft_of(c, x)
            return {"course": d, "status": x["status"], "source": x["source"], "live": x["live"] is not None, "mine": x["author"] == u["id"], "problems": problems(d) if x["source"] == "editor" else [], "reviews": [{**q, "at": q["at"].isoformat()} for q in c.execute("select e.stage, e.decision, e.note, e.at, u.name as by from editorial_reviews e left join users u on u.id = e.by_user where target = %s order by e.at desc", ("course:" + id,))],
                    "revisions": [{"n": q["n"], "at": q["at"].isoformat(), "by": q["name"]} for q in c.execute("select r.n, r.at, u.name from course_revisions r left join users u on u.id = r.by_user where course_id = %s order by n desc", (id,))]}

    @r.put("/admin/courses/{id}", tags=["Course administration"])
    def save(id: str, b: Course, req: Request, u: dict = need("courses.manage")):
        """Saves a draft. A published course stays as it is until the new draft has passed both reviews."""
        if b.id != id:
            raise HTTPException(422, "The identifiers do not match.")
        ids = [l.id for m in b.modules for l in m.lessons]
        if len(set(ids)) != len(ids):
            raise HTTPException(422, "Two lessons have the same identifier.")
        with core.db() as c:
            old = c.execute("select * from courses where id = %s for update", (id,)).fetchone()
            if old and old["source"] == "built-in":
                raise HTTPException(409, "This course comes with Synaptik. Copy it to a new course to change it.")
            clash = c.execute("select l.id from lessons l join course_modules m on m.id = l.module_id where l.id = any(%s) and m.course_id <> %s", (ids, id)).fetchone()
            if clash:
                raise HTTPException(409, f"Another course has a lesson called {clash['id']}. Choose another identifier.")
            write_course(c, b, u["id"], "editor", "draft")
            c.execute("update courses set status = 'draft', author = coalesce(author, %s), science_by = null where id = %s", (u["id"], id))
            c.execute("insert into course_revisions (course_id, n, doc, by_user) select %s, coalesce(max(n), 0) + 1, %s, %s from course_revisions where course_id = %s", (id, Jsonb(b.model_dump(exclude_none=True)), u["id"], id))
            c.execute("delete from course_revisions where course_id = %s and n <= (select max(n) - 60 from course_revisions where course_id = %s)", (id, id))
            core.audit(u, "course saved", f"course:{id}", after={"title": b.title, "lessons": len(ids)}, req=req, c=c)
        return one(id, u)

    @r.get("/admin/courses/{id}/revisions/{n}", tags=["Course administration"])
    def revision(id: str, n: int, u: dict = need("courses.manage")):
        with core.db() as c:
            x = c.execute("select doc from course_revisions where course_id = %s and n = %s", (id, n)).fetchone()
        if not x:
            raise HTTPException(404, "This revision was not found.")
        return x["doc"]

    @r.post("/admin/courses/{id}/submit", tags=["Course administration"])
    def submit(id: str, req: Request, u: dict = need("courses.manage")):
        with core.db() as c:
            x = get(c, id, True); d = draft_of(c, x)
            if x["source"] != "editor" or x["status"] != "draft":
                raise HTTPException(409, "Only a draft can be sent for review.")
            if bad := problems(d):
                raise HTTPException(422, "The course is not ready. " + " ".join(bad[:6]))
            c.execute("update courses set status = 'science_review' where id = %s", (id,))
            c.execute("insert into editorial_reviews (target, stage, decision, by_user) values (%s, 'submitted', 'sent', %s)", ("course:" + id, u["id"]))
            for m in c.execute("select u.id from users u join role_permissions p on p.role = u.role and p.permission = 'content.science' where u.status = 'active' and u.id <> %s limit 50", (u["id"],)).fetchall():
                core.notify(c, m["id"], "course", f"“{x['title']}” is waiting for scientific review", "", "")
            core.audit(u, "course sent for scientific review", f"course:{id}", req=req, c=c)
        return one(id, u)

    @r.post("/admin/courses/{id}/review/{stage}", tags=["Course administration"])
    def review(id: str, stage: Literal["scientific", "editorial"], b: Decision, req: Request, u: dict = need("admin.enter")):
        if ("content.science" if stage == "scientific" else "content.publish") not in u["may"]:
            raise HTTPException(403, "Your account does not have permission for this review.")
        with core.db() as c:
            x = get(c, id, True)
            if x["status"] != ("science_review" if stage == "scientific" else "editorial_review"):
                raise HTTPException(409, "This course is not at this step.")
            if stage == "scientific" and x["author"] == u["id"]:
                raise HTTPException(403, "Someone other than the author has to give the scientific review.")
            if not b.approve and not b.note.strip():
                raise HTTPException(422, "Say what has to change.")
            c.execute("insert into editorial_reviews (target, stage, decision, note, by_user) values (%s, %s, %s, %s, %s)", ("course:" + id, stage, "approved" if b.approve else "returned", b.note, u["id"]))
            if not b.approve:
                c.execute("update courses set status = 'draft' where id = %s", (id,))
            elif stage == "scientific":
                c.execute("update courses set status = 'editorial_review', science_by = %s, science_at = now() where id = %s", (u["id"], id))
            else:
                first = x["live"] is None
                c.execute("update courses set status = 'published', live = %s, editor_by = %s, published = now() where id = %s", (Jsonb(draft_of(c, x)), u["id"], id))
                if first:
                    for q in c.execute("select id from users where status = 'active' and prefs->'notify'->'course'->>'app' = 'true' limit 5000").fetchall():
                        core.notify(c, q["id"], "course", f"New course: {x['title']}", "", f"academy-course-{id}")
            if x["author"] and x["author"] != u["id"]:
                core.notify(c, x["author"], "course", f"“{x['title']}”: {stage} review {'passed' if b.approve else 'asks for changes'}", b.note, "")
            core.audit(u, f"{stage} review: {'approved' if b.approve else 'returned'}", f"course:{id}", before={"status": x["status"]}, after={"note": b.note}, req=req, c=c)
        return one(id, u)

    @r.post("/admin/courses/{id}/archive", status_code=204, tags=["Course administration"])
    def archive(id: str, req: Request, u: dict = need("content.publish")):
        with core.db() as c:
            x = get(c, id, True)
            if x["source"] == "built-in":
                raise HTTPException(409, "This course comes with Synaptik.")
            c.execute("update courses set status = case when status = 'archived' then 'draft' else 'archived' end where id = %s", (id,))
            core.audit(u, "course archived" if x["status"] != "archived" else "course taken out of the archive", f"course:{id}", req=req, c=c)

    @r.delete("/admin/courses/{id}", status_code=204, tags=["Course administration"])
    def delete(id: str, req: Request, u: dict = need("courses.manage")):
        with core.db() as c:
            if not c.execute("delete from courses where id = %s and source = 'editor' and live is null", (id,)).rowcount:
                raise HTTPException(409, "A course that was published can be archived, not deleted.")
            core.audit(u, "course deleted", f"course:{id}", req=req, c=c)
    return r


__all__ = ["routes", "sync_built_in"]
