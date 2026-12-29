"""Puts the server together: safety checks on every request, all routes, the worker, and the web app itself."""
import contextlib, os, pathlib, re, time
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from . import jobs
from .config import Settings
from .core import Core
from .db import make_pool, migrate
from .routes import admin, ai, auth, community, content, data, discover, files, learn, projects, work

VERSION, MAX_BODY = "2.0.0", 3_000_000
# Open scientific services that the web app asks directly. Everything else is blocked by the browser.
SCIENCE = "https://eutils.ncbi.nlm.nih.gov https://api.crossref.org https://www.ebi.ac.uk https://api.openalex.org https://api.semanticscholar.org https://search.rcsb.org https://data.rcsb.org https://files.rcsb.org https://rest.uniprot.org https://pubchem.ncbi.nlm.nih.gov https://api.platform.opentargets.org https://clinicaltrials.gov https://reactome.org"
CSP = f"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self' {SCIENCE}; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
MAINTENANCE_OPEN = re.compile(r"^/api/(health|site|auth/|admin/)")


def create_app(s: Settings | None = None, http: httpx.Client | None = None) -> FastAPI:
    s = s or Settings()
    if not s.database_url:
        raise RuntimeError("Set DATABASE_URL. See .env.example.")
    pool = make_pool(s.database_url)
    migrate(pool)
    core = Core(s, pool, http or httpx.Client(timeout=30, headers={"User-Agent": f"Synaptik/{VERSION} ({s.contact_email or 'no contact set'})"}))
    core.version = VERSION
    learn.sync_built_in(core)

    @contextlib.asynccontextmanager
    async def life(_: FastAPI):
        worker = jobs.Worker(core) if s.worker == "inline" else None
        if worker:
            worker.start()
        yield
        if worker:
            worker.stop()
        with contextlib.suppress(Exception):
            core.flush()
        pool.close()
        core.web.close()

    app = FastAPI(title="Synaptik", version=VERSION, lifespan=life, docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json", description="Requests that change something need the header `X-Synaptik: 1`. Send `Idempotency-Key` with a request that creates something, and repeating it has no second effect.")
    app.state.core = core
    seen: dict[str, int] = {}
    minute = [0]

    def too_many(who: str) -> bool:
        """Counts requests of one address in the current minute, in memory only."""
        now = int(time.monotonic() // 60)
        if minute[0] != now:
            minute[0] = now
            seen.clear()
        seen[who] = seen.get(who, 0) + 1
        return 0 < s.requests_per_minute < seen[who]

    @app.middleware("http")
    async def guard(req: Request, call):
        path, t = req.url.path, time.monotonic()
        api = path.startswith("/api/")

        def refuse(code: int, text: str) -> JSONResponse:
            return JSONResponse({"detail": text}, code)
        r: Response | None = None
        if api and path != "/api/health" and too_many(core.ip(req)):
            r = refuse(429, "Too many requests from your network. Wait a minute and try again.")
            r.headers["Retry-After"] = "60"
        if api and r is None:
            # A custom header cannot be sent by another site without permission, which stops cross-site request forgery.
            if req.method not in ("GET", "HEAD", "OPTIONS") and req.headers.get("x-synaptik") != "1":
                r = refuse(403, "Missing request header.")
            size = req.headers.get("content-length")
            upload = req.method == "POST" and (path == "/api/files" or re.match(r"^/api/data/[^/]+/versions$", path))
            most = s.file_max_mb * 1_000_000 if upload else MAX_BODY
            if r is None and req.method in ("POST", "PUT", "PATCH") and size is None and req.headers.get("transfer-encoding"):
                r = refuse(411, "Length required.")
            if r is None and size and (not size.isdigit() or int(size) > most):
                r = refuse(413, f"This is larger than {most // 1_000_000} MB. Export it to a file instead.")
            if r is None and not MAINTENANCE_OPEN.match(path):
                from starlette.concurrency import run_in_threadpool
                m = (await run_in_threadpool(core.settings))["maintenance"]
                if m["on"]:
                    u = await run_in_threadpool(core.user_or_none, req)
                    if not u or "admin.enter" not in u["may"]:
                        r = refuse(503, m["message"])
        if r is None:
            r = await call(req)
        h = r.headers
        h["X-Content-Type-Options"], h["Referrer-Policy"], h["X-Frame-Options"], h["Permissions-Policy"], h["Cross-Origin-Opener-Policy"] = "nosniff", "same-origin", "DENY", "camera=(), microphone=(), geolocation=()", "same-origin"
        if s.secure_cookies:
            h["Strict-Transport-Security"] = "max-age=31536000"
        if api and "cache-control" not in h:
            h["Cache-Control"] = "no-store"
        if not path.startswith("/api/docs") and "content-security-policy" not in h:
            h["Content-Security-Policy"] = CSP
        if api:
            route = req.scope.get("route")
            core.time_request(f"{req.method} {getattr(route, 'path', 'other')}", r.status_code, (time.monotonic() - t) * 1000)
        return r

    @app.exception_handler(RequestValidationError)
    async def unreadable(_: Request, e: RequestValidationError):
        """One plain sentence instead of a list for programmers. The value itself is not repeated."""
        x = e.errors()[0]
        where = " ".join(str(p) for p in x["loc"] if p not in ("body", "query", "path"))
        return JSONResponse({"detail": f"{where.replace('_', ' ').strip().capitalize() or 'The request'}: {x['msg'].replace('String should', 'it should').replace('Input should', 'it should')}."}, 422)

    @app.exception_handler(Exception)
    async def broken(req: Request, e: Exception):
        from starlette.concurrency import run_in_threadpool
        key = await run_in_threadpool(core.error, f"{req.method} {getattr(req.scope.get('route'), 'path', 'other')}", e)
        return JSONResponse({"detail": f"Something went wrong on the server. It was noted under the number {key}."}, 500)

    @app.get("/api/health", tags=["Platform"])
    def health():
        """For monitoring. Gives an error when the database does not answer."""
        with core.db() as c:
            c.execute("select 1")
        v = core.settings()
        return {"service": "synaptik", "version": VERSION, "release": s.release, "ai": ai.ready(core), "literature": True, "registration": v["registration"]["open"], "brian2": discover.brian_ready(), "mail": s.mail_on}

    for m in (auth, work, files, projects, community, discover, ai, learn, data, content, admin):
        app.include_router(m.routes(core))

    web = pathlib.Path(s.static_dir) if s.static_dir else None
    if web and (web / "index.html").is_file():
        for d in ("assets", "data", "icons"):
            if (web / d).is_dir():
                app.mount(f"/{d}", StaticFiles(directory=web / d), name=d)

        def shell(name: str) -> FileResponse:
            return FileResponse(web / name, headers={"Cache-Control": "no-cache"})

        @app.get("/", include_in_schema=False)
        def index():
            return shell("index.html")

        @app.get("/admin", include_in_schema=False)
        def control(req: Request):
            """The page is given only to people who may enter. The interface behind it checks again."""
            u = core.user_or_none(req)
            if not u:
                return RedirectResponse("/#account-enter--admin", 303)
            if "admin.enter" not in u["may"]:
                core.audit(u, "refused", "/admin", result="refused", req=req)
                return HTMLResponse('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>No access | Synaptik</title><body style="background:#070b14;color:#e8eef8;font:18px/1.5 system-ui;padding:12vh 8vw"><h1>This part is for administrators</h1><p>Your account does not have permission to open the control center.</p><p><a style="color:#6fd6ff" href="/">Back to Synaptik</a></p></body></html>', 403)
            return shell("admin.html")

        @app.get("/{name}", include_in_schema=False)
        def rootfile(name: str):
            if name in ("manifest.json", "thumb.jpg") and (web / name).is_file():
                return FileResponse(web / name)
            return HTMLResponse('<!doctype html><meta charset="utf-8"><title>Not found | Synaptik</title><body style="background:#070b14;color:#e8eef8;font:18px/1.5 system-ui;padding:12vh 8vw"><h1>This page does not exist</h1><p><a style="color:#6fd6ff" href="/">Go to Synaptik</a></p>', 404)
    return app


def brian_ready() -> bool:
    return discover.brian_ready()
