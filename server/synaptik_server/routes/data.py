"""Scientific datasets: records, versions, the two-person check, publishing, and the evidence that NeuroMap shows."""
import csv, io, json, re, uuid
from typing import Any, Literal
from fastapi import APIRouter, HTTPException, Request
from psycopg import errors
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from ..core import Core
from . import files

CLASSES = ("measured_local", "registered", "regional_modeled", "national_modeled", "insufficient")
VERIFY = ("not verified", "source opened", "source and value checked")
RULES = {"national_stays_national": "A national estimate cannot be attached to a region.", "regional_stays_regional": "A regional estimate needs a region.", "a_gap_has_no_number": "A gap carries no number, and every other class needs one."}
COLUMNS = ["condition", "measure", "unit", "value", "low", "high", "interval_note", "place", "period_start", "period_end", "population", "case_definition", "method", "evidence_class", "verification"]


class Record(BaseModel):
    condition_code: str = Field(min_length=2, max_length=80); measure: str = Field(min_length=2, max_length=120); unit: str = Field(min_length=1, max_length=80); value: float | None = None; low: float | None = None; high: float | None = None; interval_note: str | None = Field(default=None, max_length=500)
    geography_id: str = Field(min_length=2, max_length=10); period_start: int = Field(ge=1900, le=2100); period_end: int = Field(ge=1900, le=2100); population: str | None = Field(default=None, max_length=500); case_definition: str | None = Field(default=None, max_length=500); method: str | None = Field(default=None, max_length=1000)
    evidence_class: Literal["measured_local", "national_modeled", "regional_modeled", "registered", "insufficient"]; verification: Literal["not verified", "source opened", "source and value checked"] = "not verified"


class Obs(Record):
    geography_level: Literal["country", "region", "district"] | None = None; source_title: str = Field(max_length=500); source_url: str = Field(max_length=1000, pattern=r"^https://"); source_doi: str | None = None; source_licence: str = Field(max_length=200)


class Dataset(BaseModel):
    title: str = Field(min_length=3, max_length=300); about: str = Field(default="", max_length=6000); topic: Literal["neuromap", "recordings", "imaging", "molecular", "behaviour", "other"] = "neuromap"; licence: str = Field(default="", max_length=300); source_title: str = Field(default="", max_length=1000)
    source_url: str = Field(default="", max_length=1000, pattern=r"^(https://\S+)?$"); source_doi: str | None = Field(default=None, max_length=300, pattern=r"^10\.\d{4,9}/\S+$"); released: str | None = Field(default=None, pattern=r"^\d{4}-\d\d-\d\d$")


class Note(BaseModel): note: str = Field(default="", max_length=2000)


def routes(core: Core) -> APIRouter:
    r, User, Maybe, need = APIRouter(prefix="/api"), core.User, core.Maybe, core.need
    PUBLIC = "select o.id, condition_code, measure, unit, value::float, low::float, high::float, interval_note, geography_id, geography_level, period_start, period_end, population, case_definition, method, evidence_class, verification, coalesce(d.source_title, s.title) as source, coalesce(nullif(d.source_url, ''), s.url) as url, coalesce(d.source_doi, s.doi) as doi, coalesce(nullif(d.licence, ''), s.licence) as licence, d.title as dataset, d.released, o.dataset_id, o.dataset_version from observation o join source s on s.id = o.source_id left join datasets d on d.id = o.dataset_id"

    # ---------- what everyone can read ----------
    @r.get("/evidence", tags=["NeuroMap"])
    def evidence(u: Maybe):
        """Published records only. Each one names its class, source, years, method and uncertainty."""
        core.lab_open("neuromap", u)
        with core.db() as c:
            return c.execute(PUBLIC + " where o.status = 'published' order by o.created desc limit 3000").fetchall()

    def card(d: dict) -> dict:
        return {k: (str(v) if isinstance(v, uuid.UUID) else v.isoformat() if hasattr(v, "isoformat") else v) for k, v in d.items() if k != "created_by"}

    def version_list(c, id, all_: bool) -> list[dict]:
        return [card(v) for v in c.execute("select v.n, v.note, v.file_id, v.columns, v.rows, v.quality, v.status, v.created, v.published, f.name as file, f.size, f.sha256, u.name as by from dataset_versions v left join files f on f.id = v.file_id left join users u on u.id = v.created_by where dataset_id = %s and (%s or v.status <> 'draft') order by n desc", (id, all_))]

    @r.get("/datasets", tags=["Datasets"])
    def datasets(u: Maybe):
        with core.db() as c:
            return [card(d) for d in c.execute("select d.*, (select max(n) from dataset_versions v where v.dataset_id = d.id and v.status = 'published') as version from datasets d where status = 'published' order by updated desc limit 500")]

    @r.get("/datasets/{id}", tags=["Datasets"])
    def dataset(id: uuid.UUID, u: Maybe):
        staff = bool(u and "data.edit" in u["may"])
        with core.db() as c:
            d = c.execute("select * from datasets where id = %s", (id,)).fetchone()
            if not d or not (staff or d["status"] in ("published", "archived")):
                raise HTTPException(404, "This dataset was not found.")
            return card(d) | {"versions": version_list(c, id, staff)}

    @r.get("/datasets/{id}/versions/{n}", tags=["Datasets"])
    def records(id: uuid.UUID, n: int, u: Maybe):
        staff = bool(u and "data.edit" in u["may"])
        with core.db() as c:
            v = c.execute("select v.status, d.status as d from dataset_versions v join datasets d on d.id = v.dataset_id where dataset_id = %s and n = %s", (id, n)).fetchone()
            if not v or not (staff or (v["status"] != "draft" and v["d"] in ("published", "archived"))):
                raise HTTPException(404, "This version was not found.")
            return [card(x) for x in c.execute(PUBLIC.replace("select o.id,", "select o.id, o.status, o.rejected_note, e.name as extracted_by, k.name as checked_by, o.extracted_by = %s as mine,").replace(" where", " where") + " left join users e on e.id = o.extracted_by left join users k on k.id = o.checked_by where o.dataset_id = %s and o.dataset_version = %s order by condition_code, geography_id, period_start", (u["id"] if u else None, id, n))]

    @r.get("/datasets/{id}/compare", tags=["Datasets"])
    def compare(id: uuid.UUID, a: int, b: int, u: Maybe):
        x, y = records(id, a, u), records(id, b, u)
        key = lambda q: "|".join(str(q[k]) for k in ("condition_code", "measure", "geography_id", "period_start", "period_end", "population"))
        A, B = {key(q): q for q in x}, {key(q): q for q in y}
        watch = ("value", "low", "high", "unit", "evidence_class", "method", "case_definition", "interval_note")
        return {"added": [B[k] for k in B if k not in A], "removed": [A[k] for k in A if k not in B], "changed": [{"record": B[k], "was": {w: A[k][w] for w in watch if A[k][w] != B[k][w]}} for k in B if k in A and any(A[k][w] != B[k][w] for w in watch)], "same": sum(1 for k in B if k in A and all(A[k][w] == B[k][w] for w in watch))}

    @r.get("/datasets-template", tags=["Datasets"])
    def template():
        """The columns that a NeuroMap file needs. The example row is invented and has to be replaced."""
        return {"columns": COLUMNS, "classes": CLASSES, "verification": VERIFY, "csv": ",".join(COLUMNS) + "\nexample-condition,incidence,per 100 000 people per year,1,0.5,1.5,,UZ-XO,2020,2020,EXAMPLE ROW: replace it,which definition,which method,measured_local,not verified\n"}

    # ---------- editing ----------
    def draft(c, id: uuid.UUID, lock: bool = True) -> dict:
        d = c.execute("select * from datasets where id = %s" + (" for update" if lock else ""), (id,)).fetchone()
        if not d:
            raise HTTPException(404, "This dataset was not found.")
        return d

    @r.get("/data/list", tags=["Dataset administration"])
    def all_datasets(u: dict = need("data.edit")):
        with core.db() as c:
            return [card(d) for d in c.execute("select d.*, u.name as by, (select max(n) from dataset_versions v where v.dataset_id = d.id) as latest, (select max(n) from dataset_versions v where v.dataset_id = d.id and v.status = 'published') as version, (select count(*) from observation o where o.dataset_id = d.id and o.status = 'draft' and o.checked_by is null) as unchecked from datasets d left join users u on u.id = d.created_by order by d.updated desc limit 1000")]

    @r.post("/data", status_code=201, tags=["Dataset administration"])
    def create(b: Dataset, req: Request, u: dict = need("data.edit")):
        slug = (re.sub(r"[^a-z0-9]+", "-", b.title.lower()).strip("-")[:60] or "dataset") + "-" + uuid.uuid4().hex[:6]
        with core.db() as c:
            id = c.execute("insert into datasets (slug, title, about, topic, licence, source_title, source_url, source_doi, released, created_by) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id", (slug, b.title.strip(), b.about, b.topic, b.licence, b.source_title, b.source_url, b.source_doi, b.released, u["id"])).fetchone()["id"]
            core.audit(u, "dataset created", f"dataset:{id}", after=b.model_dump(), req=req, c=c)
        return {"id": str(id)}

    @r.put("/data/{id}", tags=["Dataset administration"])
    def change(id: uuid.UUID, b: Dataset, req: Request, u: dict = need("data.edit")):
        with core.db() as c:
            old = draft(c, id)
            c.execute("update datasets set title = %s, about = %s, topic = %s, licence = %s, source_title = %s, source_url = %s, source_doi = %s, released = %s, updated = now() where id = %s", (b.title.strip(), b.about, b.topic, b.licence, b.source_title, b.source_url, b.source_doi, b.released, id))
            core.audit(u, "dataset details changed", f"dataset:{id}", before={k: old[k] for k in b.model_dump()}, after=b.model_dump(), req=req, c=c)
        return dataset(id, u)

    def places(c) -> dict[str, str]:
        return {g["id"]: g["level"] for g in c.execute("select id, level from geography")}

    def insert(c, u: dict, d: dict, n: int, x: Record, levels: dict[str, str]) -> uuid.UUID:
        if x.geography_id not in levels:
            raise ValueError(f"The place {x.geography_id} is not in the registry.")
        if x.period_end < x.period_start:
            raise ValueError("The last year is before the first year.")
        if x.low is not None and x.high is not None and (x.low > x.high or (x.value is not None and not x.low <= x.value <= x.high)):
            raise ValueError("The value has to lie between low and high.")
        level = levels[x.geography_id]
        if x.evidence_class == "national_modeled" and level != "country": raise ValueError(RULES["national_stays_national"])
        if x.evidence_class == "regional_modeled" and level == "country": raise ValueError(RULES["regional_stays_regional"])
        if (x.evidence_class == "insufficient") != (x.value is None): raise ValueError(RULES["a_gap_has_no_number"])
        src = c.execute("select id from source where url = %s and title = %s limit 1", (d["source_url"] or "https://", d["source_title"] or d["title"])).fetchone() or c.execute("insert into source (title, url, doi, licence, retrieved_on, released) values (%s, %s, %s, %s, current_date, %s) returning id", (d["source_title"] or d["title"], d["source_url"] or "https://", d["source_doi"], d["licence"] or "not stated", d["released"])).fetchone()
        v = x.model_dump() | {"geography_level": level, "source_id": src["id"], "extracted_by": u["id"], "dataset_id": d["id"], "dataset_version": n}
        return c.execute(f"insert into observation ({', '.join(v)}) values ({', '.join(['%s'] * len(v))}) returning id", list(v.values())).fetchone()["id"]

    def quality(c, id: uuid.UUID, n: int) -> dict:
        d = draft(c, id, False)
        o = c.execute("select * from observation where dataset_id = %s and dataset_version = %s", (id, n)).fetchall()
        bad: list[dict] = []
        add = lambda level, text, k=None: bad.append({"level": level, "text": text, "count": k})
        for k, t in (("licence", "The licence is missing."), ("source_title", "The source is missing."), ("source_url", "The address of the source is missing."), ("released", "The release date of the source is missing.")):
            if not d[k]: add("stop" if k != "released" else "look", t)
        if d["topic"] == "neuromap":
            if not o: add("stop", "This version has no records.")
            real = [x for x in o if x["evidence_class"] != "insufficient"]
            for t, l in (("Records without a population", [x for x in o if not x["population"]]), ("Records without a method", [x for x in o if not x["method"]]), ("Records without a case definition", [x for x in real if not x["case_definition"]]), ("Records with no range and no note about uncertainty", [x for x in real if (x["low"] is None or x["high"] is None) and not x["interval_note"]]), ("Records that nobody else has checked", [x for x in o if not x["checked_by"]]), ("Records sent back", [x for x in o if x["rejected_note"]])):
                if l: add("stop", t, len(l))
            seen: dict = {}
            for x in o: seen.setdefault((x["condition_code"], x["measure"], x["geography_id"], x["period_start"], x["period_end"], x["population"]), []).append(x)
            if (k := sum(len(v) for v in seen.values() if len(v) > 1)): add("look", "Records that describe the same thing twice", k)
            if (k := sum(1 for x in o if x["verification"] == "not verified")): add("look", "Records whose source nobody has opened yet", k)
            if (k := sum(1 for x in real if x["value"] == 0)): add("look", "Values of exactly zero. A missing value must be written as a gap, not as zero.", k)
            units: dict = {}
            for x in real: units.setdefault((x["condition_code"], x["measure"]), set()).add(x["unit"])
            if (k := sum(1 for v in units.values() if len(v) > 1)): add("look", "Measures that use different units, so they must not be compared", k)
        return {"problems": bad, "ready": not any(x["level"] == "stop" for x in bad), "records": len(o), "checked": sum(1 for x in o if x["checked_by"]), "classes": {k: sum(1 for x in o if x["evidence_class"] == k) for k in CLASSES}}

    @r.post("/data/{id}/versions", status_code=201, tags=["Dataset administration"])
    async def new_version(id: uuid.UUID, req: Request, name: str = "", note: str = "", copy_from: int | None = None, u: dict = need("data.edit")):
        """Send a CSV file (or another supported file) as the body, or give copy_from to start from an earlier version."""
        b = b"" if copy_from else await files.body(core, req)
        return await run_in_threadpool(make_version, id, req, name, note[:1000], copy_from, b, u)

    def make_version(id, req, name, note, copy_from, b, u):
        with core.db() as c:
            d = draft(c, id)
            n = c.execute("select coalesce(max(n), 0) + 1 as n from dataset_versions where dataset_id = %s", (id,)).fetchone()["n"]
            if c.execute("select 1 from dataset_versions where dataset_id = %s and status = 'draft'", (id,)).fetchone():
                raise HTTPException(409, "There is an unpublished version already. Publish or delete it first.")
            problems: list[dict] = []
            if copy_from:
                c.execute("insert into dataset_versions (dataset_id, n, note, columns, rows, created_by) select dataset_id, %s, %s, columns, rows, %s from dataset_versions where dataset_id = %s and n = %s", (n, note or f"Started from version {copy_from}", u["id"], id, copy_from))
                c.execute("insert into observation (condition_code, measure, unit, value, low, high, interval_note, geography_id, geography_level, period_start, period_end, population, case_definition, method, evidence_class, source_id, extracted_by, dataset_id, dataset_version, verification) select condition_code, measure, unit, value, low, high, interval_note, geography_id, geography_level, period_start, period_end, population, case_definition, method, evidence_class, source_id, %s, dataset_id, %s, verification from observation where dataset_id = %s and dataset_version = %s", (u["id"], n, id, copy_from))
            elif not b and d["topic"] == "neuromap":
                c.execute("insert into dataset_versions (dataset_id, n, note, created_by) values (%s, %s, %s, %s)", (id, n, note, u["id"]))
            else:
                f = files.store(core, c, u["id"], name or "data.csv", b)
                rows, columns = [], []
                if f["kind"] == "csv":
                    t = b.decode("utf-8-sig"); first = t.split("\n", 1)[0]
                    rd = csv.DictReader(io.StringIO(t), delimiter=max(",;\t", key=first.count)); rows = list(rd); columns = [str(x).strip() for x in rd.fieldnames or []]
                if d["topic"] == "neuromap":
                    if f["kind"] != "csv": raise HTTPException(415, "NeuroMap records come as a CSV file. Download the template first.")
                    if miss := [k for k in COLUMNS if k not in columns and k not in ("interval_note", "low", "high", "verification")]: raise HTTPException(422, "These columns are missing: " + ", ".join(miss) + ".")
                    if len(rows) > 5000: raise HTTPException(413, "A file can have up to 5,000 records.")
                c.execute("insert into dataset_versions (dataset_id, n, note, file_id, columns, rows, created_by) values (%s, %s, %s, %s, %s, %s, %s)", (id, n, note, f["id"], Jsonb(columns), len(rows), u["id"]))
                if d["topic"] == "neuromap":
                    levels, good = places(c), 0
                    for i, q in enumerate(rows, 2):
                        q = {str(k).strip(): (v.strip() if isinstance(v, str) else v) for k, v in q.items()}
                        try:
                            num = lambda k: None if q.get(k) in (None, "") else float(str(q[k]).replace(",", "."))
                            x = Record(condition_code=q["condition"], measure=q["measure"], unit=q["unit"], value=num("value"), low=num("low"), high=num("high"), interval_note=q.get("interval_note") or None, geography_id=q["place"], period_start=q["period_start"], period_end=q["period_end"], population=q["population"] or None, case_definition=q["case_definition"] or None, method=q["method"] or None, evidence_class=q["evidence_class"], verification=q.get("verification") or "not verified")
                            insert(c, u, d, n, x, levels); good += 1
                        except ValidationError as e: problems.append({"row": i, "text": f"{e.errors()[0]['loc'][0]}: {e.errors()[0]['msg']}"})
                        except ValueError as e: problems.append({"row": i, "text": str(e)[:200]})
                    if not good: raise HTTPException(422, "No row could be read. First problem, row " + f"{problems[0]['row']}: {problems[0]['text']}" if problems else "The file has no rows.")
            q = quality(c, id, n) if d["topic"] == "neuromap" else {}
            c.execute("update dataset_versions set quality = %s where dataset_id = %s and n = %s", (Jsonb(q), id, n))
            c.execute("update datasets set updated = now() where id = %s", (id,))
            core.audit(u, "dataset version added", f"dataset:{id}", after={"version": n, "rows": q.get("records"), "rows left out": len(problems)}, req=req, c=c)
            return {"version": n, "quality": q, "left_out": problems[:200]}

    @r.get("/data/{id}/versions/{n}/quality", tags=["Dataset administration"])
    def quality_now(id: uuid.UUID, n: int, u: dict = need("data.edit")):
        with core.db() as c:
            return quality(c, id, n)

    def open_version(c, id, n) -> dict:
        v = c.execute("select * from dataset_versions where dataset_id = %s and n = %s for update", (id, n)).fetchone()
        if not v:
            raise HTTPException(404, "This version was not found.")
        if v["status"] != "draft":
            raise HTTPException(409, "A published version cannot be changed. Start a new version from it.")
        return v

    @r.post("/data/{id}/versions/{n}/records", status_code=201, tags=["Dataset administration"])
    def add_record(id: uuid.UUID, n: int, b: Record, req: Request, u: dict = need("data.edit")):
        with core.db() as c:
            d = draft(c, id); open_version(c, id, n)
            try:
                x = insert(c, u, d, n, b, places(c))
            except ValueError as e:
                raise HTTPException(422, str(e))
            core.audit(u, "record added", f"record:{x}", after=b.model_dump(), req=req, c=c)
            return {"id": str(x)}

    def one(c, id: uuid.UUID) -> dict:
        o = c.execute("select * from observation where id = %s for update", (id,)).fetchone()
        if not o:
            raise HTTPException(404, "This record was not found.")
        return o

    @r.put("/data/records/{id}", tags=["Dataset administration"])
    def change_record(id: uuid.UUID, b: Record, req: Request, u: dict = need("data.edit")):
        """A changed record has to be checked again, and the person who changed it counts as its author."""
        with core.db() as c:
            o = one(c, id); open_version(c, o["dataset_id"], o["dataset_version"])
            level = places(c).get(b.geography_id)
            if not level:
                raise HTTPException(422, f"The place {b.geography_id} is not in the registry.")
            v = b.model_dump() | {"geography_level": level, "extracted_by": u["id"], "checked_by": None, "rejected_note": None}
            try:
                with c.transaction():
                    c.execute(f"update observation set {', '.join(k + ' = %s' for k in v)} where id = %s", [*v.values(), id])
            except errors.CheckViolation as e:
                raise HTTPException(422, RULES.get(e.diag.constraint_name or "", "This record breaks an evidence rule."))
            core.audit(u, "record changed", f"record:{id}", before={k: o[k] for k in b.model_dump()}, after=b.model_dump(), req=req, c=c)
        return {"saved": True}

    @r.delete("/data/records/{id}", status_code=204, tags=["Dataset administration"])
    def drop_record(id: uuid.UUID, req: Request, u: dict = need("data.edit")):
        with core.db() as c:
            o = one(c, id); open_version(c, o["dataset_id"], o["dataset_version"])
            c.execute("delete from observation where id = %s", (id,))
            core.audit(u, "record deleted", f"record:{id}", before={k: o[k] for k in Record.model_fields}, req=req, c=c)

    @r.post("/data/records/{id}/check", status_code=204, tags=["Dataset administration"])
    def check_record(id: uuid.UUID, req: Request, u: dict = need("data.review")):
        with core.db() as c:
            o = one(c, id)
            if o["extracted_by"] == u["id"]:
                raise HTTPException(403, "A second person has to check this record.")
            c.execute("update observation set checked_by = %s, rejected_note = null where id = %s", (u["id"], id))
            core.audit(u, "record checked", f"record:{id}", req=req, c=c)

    @r.post("/data/records/{id}/return", status_code=204, tags=["Dataset administration"])
    def return_record(id: uuid.UUID, b: Note, req: Request, u: dict = need("data.review")):
        with core.db() as c:
            o = one(c, id)
            c.execute("update observation set checked_by = null, rejected_note = %s where id = %s and status = 'draft'", (b.note or "Please look at this again.", id))
            if o["extracted_by"] and o["extracted_by"] != u["id"]:
                core.notify(c, o["extracted_by"], "research", "A record was sent back to you", b.note, "")
            core.audit(u, "record sent back", f"record:{id}", after={"note": b.note}, req=req, c=c)

    @r.post("/data/{id}/submit", status_code=204, tags=["Dataset administration"])
    def submit(id: uuid.UUID, req: Request, u: dict = need("data.edit")):
        with core.db() as c:
            d = draft(c, id)
            if d["status"] in ("draft", "rejected"):
                c.execute("update datasets set status = 'submitted', status_note = null, updated = now() where id = %s", (id,))
            for m in c.execute("select u.id from users u join role_permissions p on p.role = u.role and p.permission = 'data.review' where u.id <> %s and u.status = 'active' limit 50", (u["id"],)).fetchall():
                core.notify(c, m["id"], "research", "A dataset is waiting for a check", d["title"], "")
            core.audit(u, "dataset sent for review", f"dataset:{id}", req=req, c=c)

    @r.post("/data/{id}/reject", status_code=204, tags=["Dataset administration"])
    def reject(id: uuid.UUID, b: Note, req: Request, u: dict = need("data.review")):
        with core.db() as c:
            d = draft(c, id)
            c.execute("update datasets set status = case when status = 'submitted' then 'rejected' else status end, status_note = %s, updated = now() where id = %s", (b.note, id))
            if d["created_by"]:
                core.notify(c, d["created_by"], "research", f"“{d['title']}” was sent back", b.note, "")
            core.audit(u, "dataset rejected", f"dataset:{id}", after={"note": b.note}, req=req, c=c)

    @r.post("/data/{id}/versions/{n}/publish", tags=["Dataset administration"])
    def publish(id: uuid.UUID, n: int, req: Request, u: dict = need("data.publish")):
        with core.db() as c:
            d = draft(c, id); open_version(c, id, n)
            q = quality(c, id, n)
            if not q["ready"]:
                raise HTTPException(422, "This version is not ready. " + " ".join(f"{x['text']}{f' ({x['count']})' if x['count'] else ''}" + ("" if x["text"].endswith(".") else ".") for x in q["problems"] if x["level"] == "stop"))
            c.execute("update observation set status = 'withdrawn' where dataset_id = %s and status = 'published'", (id,))
            c.execute("update dataset_versions set status = 'archived' where dataset_id = %s and status = 'published'", (id,))
            try:
                c.execute("update observation set status = 'published', signed_off_by = %s where dataset_id = %s and dataset_version = %s", (u["id"], id, n))
            except errors.CheckViolation:
                raise HTTPException(422, "A record is not complete. Open the quality report.")
            c.execute("update dataset_versions set status = 'published', published = now(), quality = %s where dataset_id = %s and n = %s", (Jsonb(q), id, n))
            c.execute("update datasets set status = 'published', status_note = null, updated = now() where id = %s", (id,))
            core.audit(u, "dataset published", f"dataset:{id}", before={"status": d["status"]}, after={"version": n, "records": q["records"]}, req=req, c=c)
        return {"published": n}

    @r.delete("/data/{id}/versions/{n}", status_code=204, tags=["Dataset administration"])
    def drop_version(id: uuid.UUID, n: int, req: Request, u: dict = need("data.edit")):
        with core.db() as c:
            draft(c, id); open_version(c, id, n)
            c.execute("delete from observation where dataset_id = %s and dataset_version = %s", (id, n))
            c.execute("delete from dataset_versions where dataset_id = %s and n = %s", (id, n))
            core.audit(u, "draft version deleted", f"dataset:{id}", before={"version": n}, req=req, c=c)

    @r.post("/data/{id}/archive", status_code=204, tags=["Dataset administration"])
    def archive(id: uuid.UUID, b: Note, req: Request, u: dict = need("data.publish")):
        """Takes the records off the map. The dataset stays readable, with the reason."""
        with core.db() as c:
            d = draft(c, id)
            c.execute("update observation set status = 'withdrawn' where dataset_id = %s and status = 'published'", (id,))
            c.execute("update datasets set status = 'archived', status_note = %s, updated = now() where id = %s", (b.note, id))
            core.audit(u, "dataset archived", f"dataset:{id}", before={"status": d["status"]}, after={"note": b.note}, req=req, c=c)

    # ---------- single records without a dataset (kept for programs that use the first version of this API) ----------
    @r.post("/evidence", status_code=201, tags=["NeuroMap"])
    def add_evidence(b: Obs, u: dict = need("data.edit")):
        with core.db() as c:
            level = places(c).get(b.geography_id)
            if not level:
                raise HTTPException(422, "This place is not in the registry.")
            src = c.execute("insert into source (title, url, doi, licence, retrieved_on) values (%s, %s, %s, %s, current_date) returning id", (b.source_title, b.source_url, b.source_doi, b.source_licence)).fetchone()["id"]
            v = b.model_dump(exclude={"source_title", "source_url", "source_doi", "source_licence"}) | {"source_id": src, "extracted_by": u["id"], "geography_level": level}
            try:
                return {"id": str(c.execute(f"insert into observation ({', '.join(v)}) values ({', '.join(['%s'] * len(v))}) returning id", list(v.values())).fetchone()["id"])}
            except errors.CheckViolation as e:
                raise HTTPException(422, RULES.get(e.diag.constraint_name or "", "This record breaks an evidence rule."))

    @r.post("/evidence/{id}/{step}", status_code=204, tags=["NeuroMap"])
    def advance(id: uuid.UUID, step: Literal["check", "publish", "withdraw"], req: Request, u: dict = need("data.review")):
        if step == "check":
            return check_record(id, req, u)
        if "data.publish" not in u["may"]:
            raise HTTPException(403, "Your account does not have permission for this.")
        with core.db() as c:
            one(c, id)
            try:
                c.execute("update observation set status = %s, signed_off_by = %s where id = %s", ("published" if step == "publish" else "withdrawn", u["id"], id))
            except errors.CheckViolation:
                raise HTTPException(422, "This record is not complete. It needs a population, a method, a case definition, an uncertainty note and a check by a second person.")
            core.audit(u, f"record {step}ed" if step == "publish" else "record withdrawn", f"record:{id}", req=req, c=c)
    return r


__all__ = ["routes", "Any", "json"]
