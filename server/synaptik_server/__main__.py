"""Commands:
  python -m synaptik_server            the web server
  python -m synaptik_server local      everything on this computer, with its own small PostgreSQL. Nothing else to install or set up.
  python -m synaptik_server worker     background work in a process of its own (set WORKER=separate for the web server)
  python -m synaptik_server migrate    brings the database up to date and stops
  python -m synaptik_server secret     prints a new SECRET_KEY
"""
import os, pathlib, secrets, signal, sys, threading


def serve() -> None:
    import uvicorn
    from .app import create_app
    uvicorn.run(create_app(), host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8000)), server_header=False)


def local() -> None:
    try:
        import pixeltable_pgserver as pgserver
    except ImportError:
        sys.exit("Install the local database first:  pip install -r server/requirements-local.txt")
    root = pathlib.Path(__file__).resolve().parent.parent.parent
    home = pathlib.Path(os.environ.get("SYNAPTIK_HOME") or pathlib.Path.home() / "synaptik-data")
    home.mkdir(parents=True, exist_ok=True)
    key = home / "secret.key"
    if not key.is_file():
        key.write_text(secrets.token_urlsafe(48))
        key.chmod(0o600)
    db = pgserver.get_server(home / "database", cleanup_mode="stop")
    port = os.environ.setdefault("PORT", "8000")
    for k, v in {"DATABASE_URL": db.get_uri(), "SECRET_KEY": key.read_text().strip(), "INSECURE_COOKIES": "1", "MAIL_DIR": str(home / "mail"), "STATIC_DIR": str(root / "dist"), "SITE_URL": f"http://localhost:{port}", "ENVIRONMENT": "local"}.items():
        os.environ.setdefault(k, v)
    if not (root / "dist" / "index.html").is_file():
        print("The web app is not built yet. Run:  npm ci && npm run build")
    print(f"\n  Synaptik runs at      http://localhost:{port}\n  Control center        http://localhost:{port}/admin\n  Messages it 'sends'   {home / 'mail'}\n  Your data             {home}\n")
    if not os.environ.get("ADMIN_EMAIL"):
        print("  To become the administrator, stop this, set ADMIN_EMAIL to your address, start again and register with it.\n")
    serve()


def worker() -> None:
    import httpx
    from . import jobs
    from .config import Settings
    from .core import Core
    from .db import make_pool, migrate
    s = Settings(); pool = make_pool(s.database_url); migrate(pool)
    core = Core(s, pool, httpx.Client(timeout=30)); core.version = ""
    w, stop = jobs.Worker(core), threading.Event()
    for x in (signal.SIGINT, signal.SIGTERM):
        signal.signal(x, lambda *_: stop.set())
    w.start()
    print("The worker is running.")
    stop.wait()
    w.stop(); pool.close()


def migrate_only() -> None:
    from .config import Settings
    from .db import make_pool, migrate
    p = make_pool(Settings().database_url)
    print("Applied: " + (", ".join(migrate(p)) or "nothing, the database is up to date"))
    p.close()


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "serve"
    run = {"serve": serve, "local": local, "worker": worker, "migrate": migrate_only, "secret": lambda: print(secrets.token_urlsafe(48))}.get(what)
    if not run:
        sys.exit(__doc__)
    run()
