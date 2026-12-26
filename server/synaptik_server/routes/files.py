"""Files. The type is read from the content, never from the name or from what the browser says."""
import csv, hashlib, io, json, re, socket, struct, uuid
from fastapi import APIRouter, HTTPException, Request, Response
from ..core import Core

MIME = {"csv": "text/csv; charset=utf-8", "json": "application/json", "text": "text/plain; charset=utf-8", "pdf": "application/pdf", "png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp", "hdf5": "application/x-hdf5"}
PICTURES = ("png", "jpeg", "webp")


def sniff(b: bytes) -> str | None:
    if b.startswith(b"%PDF-"): return "pdf"
    if b.startswith(b"\x89PNG\r\n\x1a\n"): return "png"
    if b.startswith(b"\xff\xd8\xff"): return "jpeg"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP": return "webp"
    if b.startswith(b"\x89HDF\r\n\x1a\n"): return "hdf5"  # also NWB, the standard file for recordings of neurons
    if b"\0" in b: return None
    try:
        t = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    if re.match(r"\s*<(!doctype|html|script|svg|\?xml)", t, re.I): return None
    if t.lstrip()[:1] in "{[":
        try:
            json.loads(t)
            return "json"
        except ValueError:
            pass
    first = t.split("\n", 1)[0]
    if any(first.count(x) for x in ",;\t") and "\n" in t.strip():
        try:
            rows = [len(x) for _, x in zip(range(50), csv.reader(io.StringIO(t), delimiter=max(",;\t", key=first.count)))]
            if len(set(n for n in rows if n)) <= 2: return "csv"
        except csv.Error:
            pass
    return "text"


def clean_name(n: str, kind: str) -> str:
    n = re.sub(r"[\x00-\x1f\\/:*?\"<>|\u202a-\u202e\u2066-\u2069]", "", n).strip(" .")[:150] or "file"
    ends = {"csv": (".csv", ".tsv"), "json": (".json",), "text": (".txt", ".md", ".swc"), "pdf": (".pdf",), "png": (".png",), "jpeg": (".jpg", ".jpeg"), "webp": (".webp",), "hdf5": (".h5", ".hdf5", ".nwb")}[kind]
    return n if n.lower().endswith(ends) else n + ends[0]


def scan(host: str, b: bytes) -> str:
    """Asks a ClamAV daemon, when one is set up."""
    if not host:
        return "not scanned"
    h, _, p = host.partition(":")
    with socket.create_connection((h, int(p or 3310)), timeout=20) as s:
        s.sendall(b"zINSTREAM\0")
        for i in range(0, len(b), 65536):
            s.sendall(struct.pack(">I", len(b[i:i + 65536])) + b[i:i + 65536])
        s.sendall(struct.pack(">I", 0))
        r = s.recv(1024).decode(errors="replace")
    return "clean" if "OK" in r else "infected" if "FOUND" in r else "not scanned"


def store(core: Core, c, uid, name: str, b: bytes, previous: uuid.UUID | None = None) -> dict:
    kind = sniff(b)
    if not b or not kind:
        raise HTTPException(415, "Synaptik keeps CSV, JSON, text, PDF, PNG, JPEG, WebP and HDF5 files. This file is something else.")
    if len(b) > core.s.file_max_mb * 1_000_000:
        raise HTTPException(413, f"A file can have up to {core.s.file_max_mb} MB.")
    used = c.execute("select coalesce(sum(size), 0) as n from files where owner = %s", (uid,)).fetchone()["n"]
    quota = core.settings()["limits"]["file_quota_mb"]
    if used + len(b) > quota * 1_000_000:
        raise HTTPException(413, f"Your files would take more than {quota} MB. Delete some first.")
    try:
        safe = scan(core.s.clamd_host, b)
    except OSError:
        raise HTTPException(503, "The virus scanner did not answer, so the file was not saved. Try again later.")
    if safe == "infected":
        raise HTTPException(422, "The virus scanner found a problem in this file. It was not saved.")
    v = 1
    if previous:
        p = c.execute("select version from files where id = %s and owner = %s", (previous, uid)).fetchone()
        if not p:
            raise HTTPException(404, "The earlier version was not found.")
        v = p["version"] + 1
    f = c.execute("insert into files (owner, name, kind, mime, size, sha256, version, previous, scan) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning *", (uid, clean_name(name, kind), "picture" if kind in PICTURES else kind, MIME[kind], len(b), hashlib.sha256(b).hexdigest(), v, previous, safe)).fetchone()
    c.execute("insert into file_data values (%s, %s)", (f["id"], b))
    return f


def show(f: dict) -> dict:
    return {"id": str(f["id"]), "name": f["name"], "kind": f["kind"], "mime": f["mime"], "size": f["size"], "sha256": f["sha256"], "version": f["version"], "previous": str(f["previous"]) if f["previous"] else None, "scan": f["scan"], "created": f["created"].isoformat()}


async def body(core: Core, req: Request) -> bytes:
    out, most = bytearray(), core.s.file_max_mb * 1_000_000
    async for part in req.stream():
        out += part
        if len(out) > most:
            raise HTTPException(413, f"A file can have up to {core.s.file_max_mb} MB.")
    return bytes(out)


def routes(core: Core) -> APIRouter:
    from starlette.concurrency import run_in_threadpool
    r, User, Maybe = APIRouter(prefix="/api/files", tags=["Files"]), core.User, core.Maybe

    @r.get("")
    def mine(u: User):
        with core.db() as c:
            l = [show(f) | {"projects": f["projects"]} for f in c.execute("select f.*, array(select p.title from project_files q join projects p on p.id = q.project_id where q.file_id = f.id) as projects from files f where owner = %s order by created desc limit 500", (u["id"],))]
        return {"files": l, "used": sum(f["size"] for f in l), "quota": core.settings()["limits"]["file_quota_mb"] * 1_000_000, "largest": core.s.file_max_mb * 1_000_000}

    @r.post("", status_code=201)
    async def upload(name: str, req: Request, u: User, previous: uuid.UUID | None = None, project: uuid.UUID | None = None):
        """Send the file itself as the body of the request."""
        await run_in_threadpool(core.limit, "file:" + str(u["id"]), 60, 10)
        b = await body(core, req)

        def save():
            with core.db() as c:
                f = store(core, c, u["id"], name, b, previous)
                if project:
                    if not c.execute("select 1 from project_members where project_id = %s and user_id = %s and role <> 'reader'", (project, u["id"])).fetchone():
                        raise HTTPException(403, "You cannot add files to this project.")
                    c.execute("insert into project_files values (%s, %s)", (project, f["id"]))
                    c.execute("insert into project_log (project_id, user_id, did) values (%s, %s, %s)", (project, u["id"], f"added the file {f['name']}"))
                return show(f)
        return await run_in_threadpool(save)

    def allowed(c, f: dict, u: dict | None) -> bool:
        if u and f["owner"] == u["id"]:
            return True
        if c.execute("select 1 from profiles where avatar = %s", (f["id"],)).fetchone() or core.settings()["site"].get("logo") == str(f["id"]):
            return True
        if u and c.execute("select 1 from project_files q join project_members m on m.project_id = q.project_id where q.file_id = %s and m.user_id = %s", (f["id"], u["id"])).fetchone():
            return True
        if c.execute("select 1 from dataset_versions v join datasets d on d.id = v.dataset_id where v.file_id = %s and v.status = 'published' and d.status in ('published','archived')", (f["id"],)).fetchone():
            return True
        return bool(u and "data.edit" in u["may"] and c.execute("select 1 from dataset_versions where file_id = %s", (f["id"],)).fetchone())

    @r.get("/{id}")
    def download(id: uuid.UUID, u: Maybe, res: Response):
        with core.db() as c:
            f = c.execute("select * from files where id = %s", (id,)).fetchone()
            if not f or not allowed(c, f, u):
                raise HTTPException(404, "This file was not found.")
            b = c.execute("select data from file_data where id = %s", (id,)).fetchone()["data"]
        from urllib.parse import quote
        way = "inline" if f["kind"] == "picture" else "attachment"
        return Response(bytes(b), media_type=f["mime"], headers={"Content-Disposition": f"{way}; filename*=UTF-8''{quote(f['name'])}", "Content-Security-Policy": "sandbox; default-src 'none'", "Cache-Control": "private, max-age=300"})

    @r.delete("/{id}", status_code=204)
    def delete(id: uuid.UUID, u: User):
        with core.db() as c:
            if c.execute("select 1 from dataset_versions v join datasets d on d.id = v.dataset_id where v.file_id = %s and v.status <> 'draft'", (id,)).fetchone():
                raise HTTPException(409, "This file belongs to a published dataset.")
            if not c.execute("delete from files where id = %s and owner = %s", (id, u["id"])).rowcount:
                raise HTTPException(404, "This file was not found.")
    return r
