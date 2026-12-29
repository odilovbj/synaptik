"""The way a free hosted server starts: empty database, closed registration, and the layout of the Docker image."""
import os, pathlib, shutil, socket, subprocess, sys, time
import httpx, psycopg, pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from synaptik_server.app import create_app
from synaptik_server.config import Settings

H, PW, BOSS = {"X-Synaptik": "1"}, "correct horse battery", "founder@example.org"

@pytest.fixture
def empty(pg):
    """A new database whose owner is not a superuser, as at Supabase."""
    with psycopg.connect(pg, autocommit=True) as c:
        c.execute("drop database if exists firststart"); c.execute("drop role if exists plain"); c.execute("create role plain login password 'plain'"); c.execute("create database firststart owner plain")
    yield make_conninfo(**(conninfo_to_dict(pg) | {"dbname": "firststart", "user": "plain", "password": "plain"}))
    with psycopg.connect(pg, autocommit=True) as c:
        c.execute("drop database if exists firststart with (force)"); c.execute("drop role plain")

def settings(url, **k): return Settings(database_url=url, secure_cookies=False, open_registration=False, admin_email=BOSS, environment="test", secret_key="only-for-these-tests-0123456789abcdef", **k)
def join(c, email): return c.post("/api/auth/register", json={"email": email, "name": "Someone", "password": PW})

def test_a_closed_server_lets_only_the_first_administrator_in(empty):
    with TestClient(create_app(settings(empty)), headers=H) as c:
        assert c.get("/api/site").json()["registration"] is False
        assert join(c, "stranger@example.org").status_code == 403
        r = join(c, BOSS.upper()); assert r.status_code == 201, r.text; assert r.json()["user"]["role"] == "superadmin"
        assert c.get("/api/admin/overview").status_code == 200
        assert join(c, BOSS).status_code == 403 and join(c, "stranger@example.org").status_code == 403
        assert c.put("/api/admin/settings/registration", json={"value": {"open": True}}).status_code == 200 and join(c, "stranger@example.org").status_code == 201

def test_without_admin_email_a_closed_server_stays_closed(empty):
    s = Settings(database_url=empty, secure_cookies=False, open_registration=False, admin_email="", environment="test")
    with TestClient(create_app(s), headers=H) as c: assert join(c, BOSS).status_code == 403 and join(c, "").status_code in (403, 422)

def test_the_layout_of_the_image_starts_and_keeps_work_after_a_restart(empty, tmp_path):
    """Same folders, command and settings as Dockerfile and render.yaml. Started, used, stopped and started again."""
    here = pathlib.Path(__file__).resolve().parent.parent; shutil.copytree(here / "synaptik_server", tmp_path / "synaptik_server", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree(here / "migrations", tmp_path / "migrations")
    (tmp_path / "static").mkdir(); (tmp_path / "static" / "index.html").write_text("<!doctype html><title>Synaptik</title>")
    with socket.socket() as q: q.bind(("127.0.0.1", 0)); port = q.getsockname()[1]
    env = {"PATH": os.environ["PATH"], "STATIC_DIR": str(tmp_path / "static"), "HOST": "127.0.0.1", "PORT": str(port), "ENVIRONMENT": "production", "BEHIND_PROXY": "1", "SECRET_KEY": "x" * 44, "OPEN_REGISTRATION": "0", "ADMIN_EMAIL": BOSS, "DATABASE_URL": empty, "RENDER_EXTERNAL_URL": "https://synaptik-test.onrender.com"}
    url, cookies = f"http://127.0.0.1:{port}", {}
    def start():
        p = subprocess.Popen([sys.executable, "-m", "synaptik_server"], cwd=tmp_path, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for _ in range(100):
            try:
                if httpx.get(url + "/api/health").status_code == 200: return p
            except httpx.HTTPError: pass
            if p.poll() is not None: break
            time.sleep(0.2)
        p.kill(); pytest.fail("The server did not start: " + (p.stdout.read() or "")[-1500:])
    h = H | {"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.9"}
    p = start()
    try:
        assert "Synaptik" in httpx.get(url, headers=h).text
        r = httpx.post(url + "/api/auth/register", headers=h, json={"email": BOSS, "name": "Founder", "password": PW}); assert r.status_code == 201, r.text
        cookie = r.headers["set-cookie"]; assert "Secure" in cookie and "HttpOnly" in cookie; ck = {"Cookie": cookie.split(";")[0]}
        body = {"id": "keep1", "kind": "trail", "title": "Kept", "data": {"a": 1}, "updated": "2026-12-29T12:00:00Z"}
        w = httpx.put(url + "/api/items/keep1", headers=h | ck, json=body)
        assert w.status_code == 204, w.text
    finally: p.terminate(); p.wait(20)
    p = start()
    try:
        me = httpx.get(url + "/api/auth/me", headers=h | ck).json()["user"]; assert me and me["role"] == "superadmin"
        assert httpx.post(url + "/api/auth/login", headers=h, json={"email": BOSS, "password": PW}).status_code == 200
        assert [x["title"] for x in httpx.get(url + "/api/items", headers=h | ck).json()] == ["Kept"]
    finally: p.terminate(); p.wait(20)
