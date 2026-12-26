"""Literature, checking references, platform search, and simulations that run on the server."""
import re, uuid
from typing import Any, Literal
from urllib.parse import quote
import httpx
from fastapi import APIRouter, HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel
from .. import brian_jobs, jobs
from ..core import Core, like, page

DOI = re.compile(r"^10\.\d{4,9}/\S+$")


class Cloud(BaseModel): what: Literal["sweep", "network"]; settings: dict[str, Any]
class Use(BaseModel): area: str; what: str


def tidy(v: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"</?[a-z][^>]*>", " ", v or "")).strip()


def paper(x: dict) -> dict:
    """One record of Europe PMC in the form that the laboratories use."""
    kinds = [k for k in ((x.get("pubTypeList") or {}).get("pubType") or []) if isinstance(k, str)]
    kind = next((k for k in kinds if re.search(r"retract|review|meta-analysis|randomi|preprint", k, re.I)), None)
    src = x.get("source", "")
    a = [q.strip().rstrip(".") for q in (x.get("authorString") or "").split(",") if q.strip()]
    return {"id": f"pmid:{x['pmid']}" if x.get("pmid") else f"epmc:{src}:{x.get('id')}", "pmid": x.get("pmid"), "doi": x.get("doi"), "title": tidy(x.get("title")).rstrip("."), "authors": ", ".join(a) if len(a) <= 6 else ", ".join(a[:3]) + f" and {len(a) - 3} others",
            "journal": ((x.get("journalInfo") or {}).get("journal") or {}).get("isoabbreviation") or ("Preprint" if src == "PPR" else ""), "year": int(x["pubYear"]) if str(x.get("pubYear", "")).isdigit() else None, "abstract": tidy(x.get("abstractText")), "source": "Europe PMC", "type": "Preprint" if src == "PPR" else kind, "open": x.get("isOpenAccess") == "Y"}


def brian_ready() -> bool:
    import importlib.util
    return importlib.util.find_spec("brian2") is not None


def routes(core: Core) -> APIRouter:
    r, User, Maybe, web, s = APIRouter(prefix="/api"), core.User, core.Maybe, core.web, core.s

    @r.get("/literature", tags=["Discovery"])
    def literature(q: str, req: Request, u: Maybe, n: int = 20):
        core.lab_open("discovery", u)
        q, n = q.strip()[:400], max(1, min(50, n))
        if not q:
            raise HTTPException(422, "Type some words to search for.")
        k = f"{n}:{q.lower()}"
        with core.db() as c:
            hit = c.execute("select data from literature_cache where q = %s and at > now() - interval '1 day'", (k,)).fetchone()
        if hit:
            return hit["data"]
        core.limit("lit:" + core.ip(req), 60, 10)
        query = f'DOI:"{q}"' if DOI.match(q) else q
        try:
            x = web.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params={"query": query, "format": "json", "resultType": "core", "pageSize": n})
            x.raise_for_status()
            j = x.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(502, "Europe PMC did not answer. Try again in a moment.")
        d = {"papers": [paper(p) for p in (j.get("resultList") or {}).get("result", [])], "total": j.get("hitCount", 0), "via": "Europe PMC"}
        with core.db() as c:
            c.execute("insert into literature_cache (q, data) values (%s, %s) on conflict (q) do update set data = excluded.data, at = now()", (k, Jsonb(d)))
        core.count("discovery", "search")
        return d

    @r.get("/verify", tags=["Discovery"])
    def verify(doi: str, req: Request):
        """Looks a DOI up at Crossref and says whether a retraction is listed."""
        if not DOI.match(doi) or len(doi) > 300:
            raise HTTPException(422, "This is not a complete DOI.")
        core.limit("doi:" + core.ip(req), 60, 10)
        try:
            x = web.get("https://api.crossref.org/works/" + quote(doi, safe=""), params={"mailto": s.contact_email} if s.contact_email else None)
        except httpx.HTTPError:
            raise HTTPException(502, "Crossref did not answer. Try again later.")
        if x.status_code == 404:
            return {"found": False}
        if x.status_code != 200:
            raise HTTPException(502, "Crossref did not answer. Try again later.")
        m = x.json()["message"]
        out = {"found": True, "title": (m.get("title") or [""])[0], "retracted": any(re.search("retract|withdraw", y.get("type", ""), re.I) for y in m.get("updated-by", []))}
        with core.db() as c:
            c.execute("update publications set checked = now(), retracted = %s where id = %s", (out["retracted"], "doi:" + doi.lower()))
        return out

    # ---------- one search over everything that is stored here ----------
    @r.get("/search", tags=["Search"])
    def search(u: Maybe, q: str, kind: str = "", sort: Literal["best", "new", "name"] = "best", at: int = 0):
        """Only gives what this person may read. Anatomy, models and built-in lessons are searched in the browser."""
        q = q.strip()[:100]
        if len(q) < 2:
            raise HTTPException(422, "Type at least two letters.")
        me, L, (n, off) = u["id"] if u else None, like(q), page(at, 25)
        parts = {
            "trail": "select 'trail' as kind, t.title, left(coalesce(nullif(t.summary, ''), t.data->>'question'), 240) as text, 'community-trail--' || t.user_id || '--' || t.id as go, t.at from shared_trails t where t.status = 'approved' and (t.title ilike %(l)s or t.summary ilike %(l)s or t.data->>'question' ilike %(l)s or exists (select 1 from trail_nodes x where x.user_id = t.user_id and x.trail_id = t.id and x.title ilike %(l)s))",
            "project": "select 'project', p.title, left(p.question, 240), 'research-projects-' || p.id, p.updated from projects p where ((p.visibility = 'public' and p.review = 'approved') or exists (select 1 from project_members m where m.project_id = p.id and m.user_id = %(me)s)) and (p.title ilike %(l)s or p.question ilike %(l)s or p.doc->>'about' ilike %(l)s)",
            "dataset": "select 'dataset', d.title, left(d.about, 240), 'discovery-data-' || d.id, d.updated from datasets d where d.status = 'published' and (d.title ilike %(l)s or d.about ilike %(l)s or d.source_title ilike %(l)s)",
            "course": "select 'course', x.live->>'title', left(x.live->>'about', 240), 'academy-course-' || x.id, x.updated from courses x where x.live is not null and x.status <> 'archived' and (x.live->>'title' ilike %(l)s or x.live->>'about' ilike %(l)s)",
            "lesson": "select 'lesson', l->>'title', left(l->>'intro', 240), 'academy-' || (l->>'id'), x.updated from courses x, jsonb_array_elements(x.live->'modules') m, jsonb_array_elements(m->'lessons') l where x.live is not null and x.status <> 'archived' and l::text ilike %(l)s",
            "publication": "select 'publication', p.title, 'Cited in ' || (select count(*) from citations q join shared_trails t on t.user_id = q.user_id and t.id = q.trail_id and t.status = 'approved' where q.publication_id = p.id) || ' published trails', case when p.doi is not null then 'https://doi.org/' || p.doi else 'https://pubmed.ncbi.nlm.nih.gov/' || p.pmid || '/' end, p.first_seen from publications p where p.title ilike %(l)s and exists (select 1 from citations q join shared_trails t on t.user_id = q.user_id and t.id = q.trail_id and t.status = 'approved' where q.publication_id = p.id)",
            "person": "select 'person', x.name, left(case when (p.show->>'affiliation')::boolean then p.affiliation else '' end, 240), 'community-person-' || p.username, p.updated from profiles p join users x on x.id = p.user_id where p.public and x.status = 'active' and (x.name ilike %(l)s or p.username ilike %(l)s)",
            "institution": "select 'institution', o.name, left(o.about, 240), 'community-org-' || o.id, o.created from orgs o where o.public and (o.name ilike %(l)s or o.about ilike %(l)s)",
            "text": "select 'text', c.live->>'title', left(c.live->>'body', 240), 'news-' || c.slug, c.published from content c where c.status = 'published' and c.kind in ('news','article','resource') and (c.live->>'title' ilike %(l)s or c.live->>'body' ilike %(l)s)",
            "work": "select 'work', i.title, i.kind, i.id, i.updated from items i where i.user_id = %(me)s and i.kind not in ('session','progress','settings','chat') and i.title ilike %(l)s"}
        if kind and kind not in parts:
            raise HTTPException(422, "This is not something that can be searched.")
        union = " union all ".join(f"({parts[k]})" for k in ([kind] if kind else parts))
        order = {"best": "(case when title ilike %(q)s then 0 when title ilike %(s)s then 1 when title ilike %(w)s then 2 when title ilike %(l)s then 3 else 4 end), at desc", "new": "at desc", "name": "lower(title)"}[sort]
        args = {"l": L, "q": L[1:-1], "s": L[1:], "w": "% " + L[1:], "me": me}
        with core.db() as c:
            hits = c.execute(f"with x as ({union}) select * from x order by {order} limit {n} offset {off}", args).fetchall()
            count = c.execute(f"with x as ({union}) select kind, count(*) as n from x group by kind", args).fetchall()
        core.count("search", "search")
        return {"total": sum(x["n"] for x in count), "kinds": {x["kind"]: x["n"] for x in count}, "hits": [{**x, "at": x["at"].isoformat() if x["at"] else None} for x in hits]}

    # ---------- counting visits to laboratories, without a name ----------
    @r.post("/usage", status_code=204, tags=["Platform"])
    def usage(b: Use, req: Request):
        if b.area in ("atlas", "simulator", "discovery", "research", "neuromap", "academy", "trails", "community", "home", "workspace") and re.match(r"^[a-z ]{2,30}$", b.what):
            core.count(b.area, b.what)

    # ---------- simulations on the server ----------
    @r.post("/simulate/brian2", tags=["Simulator"])
    def brian(b: dict[str, float], u: User):
        if not brian_ready():
            raise HTTPException(503, "Brian 2 is not installed on this server.")
        core.lab_open("simulator", u)
        core.limit("sim:" + str(u["id"]), 20, 10)
        if set(b) != set(brian_jobs.RANGES) or any(not (lo <= b[k] <= hi) for k, (lo, hi) in brian_jobs.RANGES.items()):
            raise HTTPException(422, "These settings are outside the range that can be checked.")
        from ..brian_hh import run
        out = run(b)
        with core.db() as c:
            c.execute("insert into simulation_runs (user_id, model, engine, params) values (%s, 'hh', 'brian2', %s)", (u["id"], Jsonb(b)))
        return out

    @r.post("/simulate/jobs", status_code=202, tags=["Simulator"])
    def start(b: Cloud, u: User):
        core.feature("cloud_simulation"); core.lab_open("simulator", u)
        if not brian_ready():
            raise HTTPException(503, "Brian 2 is not installed on this server.")
        try:
            p = brian_jobs.check(b.what, b.settings)
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(422, str(e) if type(e) is ValueError else "Some settings are missing.")
        core.limit("cloud:" + str(u["id"]), 20, 60)
        with core.db() as c:
            if c.execute("select count(*) as n from jobs where user_id = %s and status in ('waiting','running')", (u["id"],)).fetchone()["n"] >= 3:
                raise HTTPException(429, "Three of your simulations are still running. Wait for one to finish.")
            id = jobs.add(c, "brian", {"what": b.what, "settings": p}, u["id"])
            c.execute("insert into simulation_runs (user_id, model, engine, params) values (%s, %s, 'brian2', %s)", (u["id"], b.what, Jsonb(p)))
        return {"id": id}

    def job(x: dict, result: bool) -> dict:
        return {"id": str(x["id"]), "what": x["payload"].get("what"), "settings": x["payload"].get("settings"), "status": x["status"], "error": x["error"], "created": x["created"].isoformat(), "seconds": round((x["finished"] - x["started"]).total_seconds(), 1) if x["finished"] and x["started"] else None, "summary": (x["result"] or {}).get("summary"), "result": x["result"] if result else None}

    @r.get("/simulate/jobs", tags=["Simulator"])
    def my_jobs(u: User):
        with core.db() as c:
            return [job(x, False) for x in c.execute("select * from jobs where user_id = %s and kind = 'brian' order by created desc limit 30", (u["id"],))]

    @r.get("/simulate/jobs/{id}", tags=["Simulator"])
    def my_job(id: uuid.UUID, u: User):
        with core.db() as c:
            x = c.execute("select * from jobs where id = %s and user_id = %s and kind = 'brian'", (id, u["id"])).fetchone()
        if not x:
            raise HTTPException(404, "This simulation was not found. Results are kept for 14 days.")
        return job(x, True)

    @r.delete("/simulate/jobs/{id}", status_code=204, tags=["Simulator"])
    def cancel(id: uuid.UUID, u: User):
        with core.db() as c:
            c.execute("delete from jobs where id = %s and user_id = %s and status <> 'running'", (id, u["id"]))
    return r
