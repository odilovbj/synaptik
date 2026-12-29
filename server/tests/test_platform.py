"""The platform: roles, mail links, two-step sign-in, projects, community, content, courses, datasets, files, jobs, audit log."""
import base64, email, io, json, pathlib, re, struct, time, uuid, zlib
import httpx, psycopg, pytest
from fastapi.testclient import TestClient
from synaptik_server import jobs, security as sec
from synaptik_server.app import create_app
from synaptik_server.config import Settings
from test_api import H, item, trail, upstream

PW = "correct horse battery"


@pytest.fixture(scope="module")
def mails(tmp_path_factory): return tmp_path_factory.mktemp("mail")
@pytest.fixture(scope="module")
def app(pg, mails):
    a = create_app(Settings(database_url=pg, secure_cookies=False, admin_email="chief@example.org", secret_key="a secret for tests", mail_dir=str(mails), worker="off", site_url="https://synaptik.test", ai_key="env-key", ai_model="m"), httpx.Client(transport=httpx.MockTransport(upstream)))
    yield a
    a.state.core.pool.close()
@pytest.fixture(autouse=True)
def no_limits(pg):
    with psycopg.connect(pg) as c: c.execute("delete from attempts")


def person(app, role="user", name="Person", mail=None, verified=True):
    c = TestClient(app, headers=H); c.email = mail or f"{uuid.uuid4().hex[:10]}@example.org"
    r = c.post("/api/auth/register", json={"email": c.email, "name": name, "password": PW}); assert r.status_code == 201, r.text
    c.uid = r.json()["user"]["id"]
    with app.state.core.db() as d: d.execute("update users set role = %s, verified = case when %s then now() end where id = %s", (role, verified, c.uid))
    return c
def run_jobs(app):
    while jobs.work_once(app.state.core): pass
def letters(mails, to):
    out = [email.message_from_bytes(f.read_bytes()) for f in sorted(mails.glob("*.eml"))]
    return [m.get_payload(decode=True).decode() for m in out if m["To"] == to]
def png(n=1):
    raw = b"".join(b"\0" + b"\x20\x40\x60" * n for _ in range(n)); ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")


# ---------- accounts ----------
def test_confirm_address_and_reset_password(app, mails):
    c = person(app, verified=False); run_jobs(app)
    t = re.search(r"#account-confirm-([\w-]+)", letters(mails, c.email)[0]).group(1)
    assert c.get("/api/auth/me").json()["user"]["verified"] is False
    assert c.post("/api/auth/confirm", json={"token": t}).status_code == 200 and c.get("/api/auth/me").json()["user"]["verified"] is True
    assert c.post("/api/auth/confirm", json={"token": t}).status_code == 410  # works once
    d = TestClient(app, headers=H); a, b = d.post("/api/auth/forgot", json={"email": c.email}), d.post("/api/auth/forgot", json={"email": "nobody@example.org"})
    assert a.status_code == b.status_code == 202 and a.json() == b.json()  # does not say who has an account
    run_jobs(app); t = re.search(r"#account-reset-([\w-]+)", letters(mails, c.email)[-1]).group(1)
    assert d.post("/api/auth/reset", json={"token": t, "password": "aaaaaaaaaaaa"}).status_code == 422
    assert d.post("/api/auth/reset", json={"token": t, "password": "quite another phrase"}).status_code == 204
    assert c.get("/api/items").status_code == 401  # every device was signed out
    assert d.post("/api/auth/login", json={"email": c.email, "password": "quite another phrase"}).status_code == 200
    with app.state.core.db() as q: assert q.execute("select count(*) as n from jobs where kind = 'mail' and status = 'done' and payload <> '{}'").fetchone()["n"] == 0

def test_change_address(app, mails):
    c = person(app); new = f"new-{uuid.uuid4().hex[:6]}@example.org"
    assert c.post("/api/auth/email", json={"password": "wrong one here", "email": new}).status_code == 403
    assert c.post("/api/auth/email", json={"password": PW, "email": new}).status_code == 202; run_jobs(app)
    c.post("/api/auth/confirm", json={"token": re.search(r"#account-confirm-([\w-]+)", letters(mails, new)[0]).group(1)}); assert c.get("/api/auth/me").json()["user"]["email"] == new

def test_sessions_and_remembering(app):
    c = person(app); d = TestClient(app, headers=H | {"user-agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/140"}); r = d.post("/api/auth/login", json={"email": c.email, "password": PW, "remember": False}); assert "max-age" not in r.headers["set-cookie"].lower() and "httponly" in r.headers["set-cookie"].lower()
    l = c.get("/api/auth/sessions").json(); assert len(l) == 2 and any(x["device"] == "Chrome on Windows" for x in l); other = next(x for x in l if not x["this"])
    assert c.delete(f"/api/auth/sessions/{other['id']}").status_code == 204 and d.get("/api/items").status_code == 401 and c.get("/api/items").status_code == 200

def test_two_step(app):
    c = person(app); k = c.post("/api/auth/two-step/start", json={"password": PW}).json(); key = base64.b32decode(k["key"]); now = int(time.time()) // 30
    assert c.post("/api/auth/two-step/finish", json={"code": "000000" if sec.totp_code(key, now) != "000000" else "000001"}).status_code == 422
    codes = c.post("/api/auth/two-step/finish", json={"code": sec.totp_code(key, now)}).json()["recovery"]; assert len(codes) == 8
    d = TestClient(app, headers=H); L = {"email": c.email, "password": PW}; assert d.post("/api/auth/login", json=L).json() == {"need_code": True} and d.get("/api/items").status_code == 401
    assert d.post("/api/auth/login", json=L | {"code": sec.totp_code(key, now)}).status_code == 401  # the same code again
    assert d.post("/api/auth/login", json=L | {"code": sec.totp_code(key, now + 1)}).status_code == 200
    e = TestClient(app, headers=H); assert e.post("/api/auth/login", json=L | {"code": codes[0]}).status_code == 200; assert e.post("/api/auth/login", json=L | {"code": codes[0]}).status_code == 401
    assert c.request("DELETE", "/api/auth/two-step", json={"password": PW}).status_code == 204 and "user" in e.post("/api/auth/login", json=L).json()

def test_totp_matches_the_standard():
    assert sec.totp_code(b"12345678901234567890", 59 // 30) == "287082" and sec.totp_code(b"12345678901234567890", 1111111109 // 30) == "081804"  # RFC 6238, appendix B

def test_own_role_and_export(app):
    c = person(app); assert c.patch("/api/auth/me", json={"role": "admin"}).status_code == 422; assert c.patch("/api/auth/me", json={"role": "educator"}).json()["user"]["role"] == "educator"
    assert TestClient(app, headers=H).post("/api/auth/register", json={"email": "x9@example.org", "name": "x", "password": PW, "role": "superadmin"}).status_code == 422
    c.put("/api/items/i1", json=item()); e = c.get("/api/auth/export"); assert e.json()["work"][0]["id"] == "i1" and "scrypt" not in e.text and "attachment" in e.headers["content-disposition"]


# ---------- permissions ----------
def test_nobody_enters_the_control_center_without_permission(app):
    """Every route under /api/admin and every route that edits data is tried by a visitor and by each ordinary role."""
    routes = [(m.upper(), p) for p, ms in app.openapi()["paths"].items() for m in ms if p.startswith("/api/admin/") or p == "/api/data" or p.startswith("/api/data/")]
    assert len(routes) > 55
    who = {r: person(app, r) for r in ("user", "student", "educator", "researcher")}; anon = TestClient(app, headers=H)
    for m, p in routes:
        url = re.sub(r"\{(owner|id|who|n)(:path)?\}", lambda x: "1" if x.group(1) == "n" else str(uuid.uuid4()), p); url = re.sub(r"\{\w+(:path)?\}", "scientific", url)
        assert anon.request(m, url, json={}).status_code == 401, (m, p)
        for r, c in who.items(): assert c.request(m, url, json={}).status_code == 403, (r, m, p)

def test_permission_table_is_followed(app):
    ed, mo, ad = person(app, "editor"), person(app, "moderator"), person(app, "admin")
    assert ed.get("/api/admin/users").status_code == 403 and ed.get("/api/data/list").status_code == 200 and ed.get("/api/admin/audit").status_code == 403
    assert mo.get("/api/admin/moderation").status_code == 200 and mo.get("/api/data/list").status_code == 403 and mo.put("/api/admin/settings/site", json={"value": {"name": "x"}}).status_code == 403
    assert ad.get("/api/admin/audit").status_code == 200 and ad.put("/api/admin/roles/editor", json={"permissions": []}).status_code == 403

def test_roles_cannot_climb(app):
    boss, ad, u = person(app, "superadmin"), person(app, "admin"), person(app)
    assert ad.put(f"/api/admin/users/{u.uid}/role", json={"role": "admin"}).status_code == 403; assert ad.put(f"/api/admin/users/{boss.uid}/role", json={"role": "user"}).status_code == 403; assert ad.post(f"/api/admin/users/{boss.uid}/suspend", json={"note": "because"}).status_code == 403
    assert ad.put(f"/api/admin/users/{u.uid}/role", json={"role": "editor"}).status_code == 204 and u.get("/api/data/list").status_code == 200
    assert boss.put("/api/admin/roles/student", json={"permissions": ["users.manage"]}).status_code == 409
    assert boss.put(f"/api/admin/users/{u.uid}/limits", json={"restricted": ["data.edit"], "ai_daily": 0}).status_code == 204 and u.get("/api/data/list").status_code == 403

def test_suspend_reactivate_delete(app):
    ad, u = person(app, "admin"), person(app); assert ad.post(f"/api/admin/users/{u.uid}/suspend", json={"note": "Spam"}).status_code == 204; assert u.get("/api/items").status_code == 401
    r = u.post("/api/auth/login", json={"email": u.email, "password": PW}); assert r.status_code == 403 and "Spam" in r.json()["detail"]
    ad.post(f"/api/admin/users/{u.uid}/reactivate"); assert u.post("/api/auth/login", json={"email": u.email, "password": PW}).status_code == 200
    d = ad.get(f"/api/admin/users/{u.uid}").json(); assert [h["action"] for h in d["history"]] == ["reactivated", "suspended"] and "password" not in json.dumps(d)
    assert ad.request("DELETE", f"/api/admin/users/{u.uid}", json={"confirm": "no"}).status_code == 422; assert ad.request("DELETE", f"/api/admin/users/{u.uid}", json={"confirm": u.email}).status_code == 204; assert ad.get(f"/api/admin/users/{u.uid}").status_code == 404


# ---------- audit log ----------
def test_deleted_people_leave_no_name_in_the_audit_log(app, pg):
    ad = person(app, "superadmin"); c = person(app, name="Leaving Person")
    seen = lambda: [e["who_name"] for e in ad.get("/api/admin/audit", params={"q": c.uid}).json()["entries"]]
    assert c.post("/api/auth/login", json={"email": c.email, "password": PW}).status_code == 200 and "Leaving Person" in (seen() or ["Leaving Person"])
    assert c.request("DELETE", "/api/auth/account", json={"password": PW}).status_code == 204 and set(seen()) == {"a person"}
    with psycopg.connect(pg) as d: assert d.execute("select count(*) from audit_log where row_to_json(audit_log)::text like '%Leaving%'").fetchone()[0] == 0


def test_one_address_cannot_flood_the_server(pg):
    a = create_app(Settings(database_url=pg, secure_cookies=False, worker="off", requests_per_minute=5)); c = TestClient(a, headers=H)
    codes = [c.get("/api/news").status_code for _ in range(12)]
    assert 429 in codes and codes[0] != 429 and c.get("/api/health").status_code == 200
    a.state.core.pool.close()


def test_audit_log_cannot_be_changed_unseen(app, pg):
    ad = person(app, "superadmin"); assert ad.put("/api/admin/settings/site", json={"value": {"tagline": "One"}}).json()["tagline"] == "One"; e = ad.get("/api/admin/audit", params={"q": "setting:site"}).json()["entries"][0]; assert e["after"] == {"tagline": "One"} and "from" in e["request"]
    assert ad.get("/api/admin/audit/check").json()["ok"] is True
    with psycopg.connect(pg) as c:
        with pytest.raises(psycopg.errors.RaiseException): c.execute("update audit_log set action = 'nothing' where n = 1")
    with psycopg.connect(pg) as c:
        with pytest.raises(psycopg.errors.RaiseException): c.execute("delete from audit_log")
    with psycopg.connect(pg) as c:  # someone with full power over the database switches the guard off and changes a line
        n = c.execute("select max(n) from audit_log").fetchone()[0]; old = c.execute("select action from audit_log where n = %s", (n,)).fetchone()[0]
        c.execute("alter table audit_log disable trigger audit_no_change"); c.execute("update audit_log set action = 'innocent' where n = %s", (n,)); c.execute("alter table audit_log enable trigger audit_no_change")
    assert ad.get("/api/admin/audit/check").json()["broken_at"] == n
    with psycopg.connect(pg) as c: c.execute("alter table audit_log disable trigger audit_no_change"); c.execute("update audit_log set action = %s where n = %s", (old, n)); c.execute("alter table audit_log enable trigger audit_no_change")
    assert ad.get("/api/admin/audit/check").json()["ok"] is True


# ---------- settings ----------
def test_settings_change_what_happens(app):
    ad, v = person(app, "admin"), TestClient(app, headers=H); put = lambda k, x: ad.put(f"/api/admin/settings/{k}", json={"value": x})
    assert put("registration", {"open": False}).status_code == 200; assert v.post("/api/auth/register", json={"email": "late@example.org", "name": "L", "password": PW}).status_code == 403; put("registration", {"open": True})
    put("maintenance", {"on": True, "message": "Back at noon."}); r = v.get("/api/shared"); assert r.status_code == 503 and r.json()["detail"] == "Back at noon." and v.get("/api/site").json()["maintenance"]["on"] and ad.get("/api/shared").status_code == 200; put("maintenance", {"on": False})
    put("labs", {"neuromap": {"on": False}}); assert v.get("/api/evidence").status_code == 403 and v.get("/api/site").json()["labs"]["neuromap"]["on"] is False and ad.get("/api/evidence").status_code == 200; put("labs", {"neuromap": {"on": True}}); assert v.get("/api/evidence").status_code == 200
    assert put("site", {"name": ""}).status_code == 422 and put("site", {"name": 7}).status_code == 422 and put("ai", {"url": "http://169.254.169.254/"}).status_code == 422 and put("nothing", {}).status_code == 404

def test_ai_key_is_sealed(app, pg):
    ad = person(app, "admin"); assert ad.put("/api/admin/ai/key", json={"key": "sk-very-secret-1234"}).status_code == 204; s = ad.get("/api/admin/settings"); assert "ends in 1234" in s.json()["ai"]["key"] and "very-secret" not in s.text and "very-secret" not in ad.get("/api/admin/audit").text
    with psycopg.connect(pg) as c: assert b"very-secret" not in bytes(c.execute("select sealed from secrets").fetchone()[0])
    assert ad.post("/api/admin/ai/test").json()["ok"] is True
    from test_api import seen
    assert seen[-1].headers["x-api-key"] == "sk-very-secret-1234"; ad.delete("/api/admin/ai/key"); assert person(app).post("/api/ai", json={"messages": [{"role": "user", "content": "Hi"}]}).json()["left"] >= 0 and seen[-1].headers["x-api-key"] == "env-key"

def test_ai_other_provider_and_failure(app, monkeypatch):
    ad, u = person(app, "admin"), person(app); core = app.state.core; ad.put("/api/admin/settings/ai", json={"value": {"provider": "openai", "url": "https://ai.example/v1/chat/completions", "price_in": 2, "price_out": 10}}); got = []
    def fake(q): got.append(json.loads(q.content)); return httpx.Response(200, json={"choices": [{"message": {"content": "Hello"}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}) if len(got) < 2 else httpx.Response(500)
    old, core.web = core.web, httpx.Client(transport=httpx.MockTransport(fake)); r = u.post("/api/ai", json={"prompt": "x"}); assert r.json()["text"] == "Hello" and got[0]["messages"][0]["role"] == "system"
    assert u.post("/api/ai", json={"prompt": "x"}).status_code == 502 and u.get("/api/ai/use").json()["today"] == 1  # a failure does not cost a request
    assert abs(ad.get("/api/admin/ai/use").json()["month"]["cost"] - .003) < 1e-6; core.web = old; ad.put("/api/admin/settings/ai", json={"value": {"provider": "anthropic", "url": ""}})


# ---------- projects ----------
def test_project_with_two_people(app, mails):
    a, b, z = person(app, name="Aziza"), person(app, name="Bobur"), person(app); k = {"Idempotency-Key": "k1"}
    p = a.post("/api/projects", json={"title": "Sleep", "question": "Q", "doc": {"tasks": []}}, headers=k).json(); assert a.post("/api/projects", json={"title": "Sleep", "question": "Q"}, headers=k).json()["id"] == p["id"] and len(a.get("/api/projects").json()) == 1
    u = f"/api/projects/{p['id']}"; assert b.get(u).status_code == 404; assert a.post(u + "/invite", json={"email": b.email}).status_code == 201; run_jobs(app); i = b.get("/api/invitations").json()[0]; assert i["title"] == "Sleep" and i["from"] == "Aziza" and z.post(f"/api/invitations/{i['id']}", json={"accept": True}).status_code == 410
    assert b.post(f"/api/invitations/{i['id']}", json={"accept": True}).json()["accepted"] and b.get(u).json()["role"] == "editor"
    r = b.put(u, json={"title": "Sleep", "question": "Q2", "doc": {"about": "x"}, "rev": 1, "did": "changed the question"}).json(); assert r["rev"] == 2 and r["log"][0] == {"who": "Bobur", "did": "changed the question", "at": r["log"][0]["at"]}
    assert a.put(u, json={"title": "Old", "question": "Q", "doc": {}, "rev": 1}).status_code == 409 and b.post(u + "/status", json={"status": "archived"}).status_code == 403
    f = b.post("/api/files", params={"name": "data.csv", "project": p["id"]}, content=b"a,b\n1,2\n").json(); assert a.get(f"/api/files/{f['id']}").content == b"a,b\n1,2\n" and z.get(f"/api/files/{f['id']}").status_code == 404
    assert a.delete(f"{u}/members/{a.uid}").status_code == 409 and a.put(f"{u}/members/{b.uid}", json={"role": "reader"}).status_code == 200 and b.put(u, json={"title": "N", "doc": {}, "rev": 2}).status_code == 403

def test_public_project_is_reviewed(app):
    a, v, m = person(app, name="Dilnoza"), TestClient(app, headers=H), person(app, "moderator"); p = a.post("/api/projects", json={"title": "Zebrafish light", "doc": {"about": "Open work"}}).json()["id"]; assert v.get(f"/api/projects/{p}").status_code == 404
    assert a.post(f"/api/projects/{p}/public", json={"public": True}).json()["review"] == "pending" and v.get("/api/public/projects", params={"q": "zebra"}).json()["total"] == 0; assert m.post(f"/api/admin/moderation/project/{p}", json={"decision": "approved"}).status_code == 204
    d = v.get(f"/api/projects/{p}").json(); assert d["log"] == [] and d["files"] == [] and d["members"][0]["id"] is None and a.email not in json.dumps(d); assert v.get("/api/public/projects", params={"q": "zebra"}).json()["total"] == 1

def test_link_invitation_for_a_new_person(app, mails):
    a = person(app, "researcher"); o = a.post("/api/orgs", json={"name": "Brain school", "kind": "class"}).json()["id"]; mail = f"{uuid.uuid4().hex[:8]}@example.org"; assert a.post(f"/api/orgs/{o}/invite", json={"email": mail}).status_code == 201; run_jobs(app)
    t = re.search(r"#invitation-([\w-]+)", letters(mails, mail)[0]).group(1); n = person(app, mail=mail); assert n.post(f"/api/invitations/link/{t}", json={"accept": True}).json()["kind"] == "org"; d = a.get(f"/api/orgs/{o}").json(); x = next(q for q in d["members"] if q["id"] == n.uid); assert x["lessons"] is None
    n.post(f"/api/orgs/{o}/progress", json={"share": True}); assert next(q for q in a.get(f"/api/orgs/{o}").json()["members"] if q["id"] == n.uid)["lessons"] == 0; assert person(app).post("/api/orgs", json={"name": "No"}).status_code == 403


# ---------- community ----------
def test_profile_shows_only_what_the_person_allows(app):
    a, v = person(app, "researcher", "Aziza K"), TestClient(app, headers=H); n = "aziza-" + uuid.uuid4().hex[:5]; base = {"username": n, "bio": "I study sleep", "affiliation": "TMA", "research": ["sleep"], "public": False, "show": {"bio": True, "affiliation": False}}
    assert a.put("/api/profile", json=base).status_code == 200 and v.get(f"/api/people/{n}").status_code == 404; a.put("/api/profile", json=base | {"public": True}); d = v.get(f"/api/people/{n}").json(); assert d["bio"] == "I study sleep" and "affiliation" not in d and "research" not in d and a.email not in json.dumps(d)
    assert v.get("/api/people", params={"q": n}).json()["total"] == 1 and v.get("/api/people", params={"q": "TMA"}).json()["total"] == 0; assert a.put("/api/profile", json=base | {"username": "admin"}).status_code == 422 and a.put("/api/profile", json=base | {"links": ["javascript:alert(1)"]}).status_code == 422
    b = person(app, name="Bek"); assert b.post("/api/collaboration", json={"username": n, "message": "Shall we work together?"}).status_code == 201; q = a.get("/api/collaboration").json()[0]; assert q["reply_to"] is None; a.post(f"/api/collaboration/{q['id']}", json={"accept": True}); assert a.get("/api/collaboration").json()[0]["reply_to"] == b.email

def test_trail_comments_reports_and_moderation(app):
    a, b, m, v = person(app, name="Aziza"), person(app, name="Bobur"), person(app, "moderator"), TestClient(app, headers=H); t = trail("t9", "Potassium") | {"links": [{"id": "l1", "from": "a", "to": "b", "type": "evidence", "sources": []}], "sources": [{"id": "s", "doi": "10.1234/abc", "citation": "Some A. Paper about potassium. 2020."}], "steps": [{"id": "a", "kind": "structure", "title": "Hippocampus", "go": "atlas-hippocampus"}]}
    a.put("/api/shared/t9", json={"title": "Potassium", "json": json.dumps(t)}); T = f"trail:{a.uid}:t9"; assert v.get("/api/comments", params={"target": T}).status_code == 404; mod = m.get("/api/admin/moderation").json()["trails"]; assert next(x for x in mod if x["owner"] == a.uid)["unsourced"] == 1
    assert m.post(f"/api/admin/moderation/trail/{a.uid}/t9", json={"decision": "rejected"}).status_code == 422; m.post(f"/api/admin/moderation/trail/{a.uid}/t9", json={"decision": "approved"}); assert any("approved" in n["title"] for n in a.get("/api/notifications").json()["list"])
    c = b.post("/api/comments", json={"target": T, "body": "Nice <script>"}).json()["id"]; a.post("/api/comments", json={"target": T, "body": "Thanks", "parent": c}); l = v.get("/api/comments", params={"target": T}).json(); assert len(l) == 2 and l[1]["parent"] == c
    assert b.post("/api/reports", json={"target": f"comment:{c}", "reason": "I regret it"}).status_code == 201 and m.post(f"/api/admin/moderation/comment/{c}", json={"hide": True, "note": "x"}).status_code == 204 and v.get("/api/comments", params={"target": T}).json()[0]["body"] is None
    s = v.get("/api/search", params={"q": "potassium"}).json(); assert s["kinds"].get("trail") and s["kinds"].get("publication"); assert v.get("/api/search", params={"q": "hippocampus", "kind": "trail"}).json()["total"] >= 1; assert v.get("/api/search", params={"q": "100%_"}).json()["total"] == 0

def test_private_work_is_never_found(app):
    a, b = person(app), person(app); a.put("/api/items/secret", json=item("secret", title="Xylophone plan")); a.post("/api/projects", json={"title": "Xylophone project"}); assert a.get("/api/search", params={"q": "xylophone"}).json()["total"] == 2 and b.get("/api/search", params={"q": "xylophone"}).json()["total"] == 0

def test_versions_of_saved_work(app):
    a = person(app); a.put("/api/items/v", json=item("v", updated="2026-01-01T10:00:00Z", data={"n": 1})); a.put("/api/items/v", json=item("v", updated="2026-01-01T10:20:00Z", data={"n": 2})); a.put("/api/items/v", json=item("v", updated="2026-01-01T10:21:00Z", data={"n": 3})); assert [x["data"]["n"] for x in a.get("/api/items/v/versions").json()] == [2, 1] or [x["data"]["n"] for x in a.get("/api/items/v/versions").json()] == [1]


# ---------- files ----------
def test_files_are_checked_by_content(app):
    a, b = person(app), person(app); up = lambda name, data: a.post("/api/files", params={"name": name}, content=data)
    assert up("x.csv", b"<script>alert(1)</script>").status_code == 415 and up("p.png", b"MZ\x90\0\0evil").status_code == 415 and up("a.svg", b"<svg onload=alert(1)>").status_code == 415 and up("", b"").status_code in (415, 422)
    f = up("../../etc/pass:wd.exe", png()).json(); assert f["name"] == "etcpasswd.exe.png" and f["mime"] == "image/png"; r = a.get(f"/api/files/{f['id']}"); assert r.headers["x-content-type-options"] == "nosniff" and "sandbox" in r.headers["content-security-policy"] and b.get(f"/api/files/{f['id']}").status_code == 404 and b.delete(f"/api/files/{f['id']}").status_code == 404
    v = a.post("/api/files", params={"name": "d.json", "previous": up("d.json", b"[1]").json()["id"]}, content=b"[2]").json(); assert v["version"] == 2 and v["kind"] == "json"; assert up("big.csv", b"a,b\n" + b"1,2\n" * 3_000_000).status_code == 413


# ---------- texts and courses: draft, scientific review, editorial review, published ----------
def test_text_workflow_and_rollback(app):
    e, f, v = person(app, "editor", "Eva"), person(app, "editor", "Farida"), TestClient(app, headers=H); s = "sleep-" + uuid.uuid4().hex[:6]; t = {"kind": "article", "slug": s, "title": "Sleep", "body": "Text without a source"}; id = e.post("/api/admin/texts", json=t).json()["id"]; U = f"/api/admin/texts/{id}"
    assert e.post(U + "/submit").status_code == 422; e.put(U, json=t | {"body": "First. https://doi.org/10.1/x"}); assert e.post(U + "/submit").json()["status"] == "science_review" and v.get("/api/texts", params={"kind": "article"}).json() == []
    assert e.post(U + "/review/scientific", json={"approve": True}).status_code == 403 and f.post(U + "/review/editorial", json={"approve": True}).status_code == 409 and f.post(U + "/review/scientific", json={"approve": False}).status_code == 422
    assert f.post(U + "/review/scientific", json={"approve": True}).json()["status"] == "editorial_review" and e.post(U + "/review/editorial", json={"approve": True}).json()["status"] == "published"; p = v.get("/api/texts", params={"kind": "article"}).json()[0]; assert p["body"].startswith("First") and p["reviewed_by"] == "Farida"
    e.put(U, json=t | {"body": "Second. https://doi.org/10.1/x"}); assert v.get("/api/texts", params={"kind": "article"}).json()[0]["body"].startswith("First"); assert e.post(U + "/restore/2").json()["body"].startswith("First") and len(e.get(U).json()["reviews"]) == 3
    a = {"kind": "announcement", "slug": s, "title": "Hello", "body": "World"}; i = e.post("/api/admin/texts", json=a).json()["id"]; e.post(f"/api/admin/texts/{i}/submit"); e.post(f"/api/admin/texts/{i}/review/editorial", json={"approve": True}); assert any(x["title"] == "Hello" for x in v.get("/api/site").json()["announcements"])

LESSON = {"id": "", "title": "Glia", "intro": "Cells", "minutes": 5, "doc": {"objectives": ["Name glia"], "parts": [{"h": "What", "p": ["Text"]}], "summary": ["S"], "read": [{"c": "A source, 2020", "doi": "10.1234/x"}], "checks": [{"k": "choice", "q": "Which one?", "o": [{"t": "Astrocyte"}, {"t": "Neuron", "why": "A neuron is not a glial cell."}], "a": 0, "why": "Yes"}]}}
def test_course_workflow_and_certificate(app):
    e, f, u, v = person(app, "editor", "Eva"), person(app, "editor", "Farida"), person(app, name="Umid"), TestClient(app, headers=H); k = uuid.uuid4().hex[:6]; l = LESSON | {"id": "glia-" + k}; c = {"id": "glia-course-" + k, "title": "Glial cells", "path": "cells", "objectives": ["Know glia"], "modules": [{"title": "One", "lessons": [l]}]}; U = f"/api/admin/courses/{c['id']}"
    bad = json.loads(json.dumps(c)); bad["modules"][0]["lessons"][0]["doc"]["checks"][0]["o"][1]["why"] = ""; assert e.put(U, json=bad).json()["problems"] and e.post(U + "/submit").status_code == 422
    assert e.put(U, json=c).json()["problems"] == [] and e.post(U + "/submit").json()["status"] == "science_review" and not any(x["id"] == c["id"] for x in v.get("/api/courses").json()) and u.post(f"/api/courses/{c['id']}/enroll").status_code == 404
    assert e.post(U + "/review/scientific", json={"approve": True}).status_code == 403; f.post(U + "/review/scientific", json={"approve": True}); e.post(U + "/review/editorial", json={"approve": True}); x = next(x for x in v.get("/api/courses").json() if x["id"] == c["id"]); assert x["author"] == "Eva" and x["reviewed_by"] == "Farida" and x["modules"][0]["lessons"][0]["doc"]["summary"] == ["S"]
    assert u.post(f"/api/courses/{c['id']}/enroll").status_code == 204 and u.post(f"/api/courses/{c['id']}/certificate").status_code == 409; u.put("/api/items/academy-progress", json=item("academy-progress", kind="progress", data={"done": {l["id"]: "2026-01-01"}})); z = u.post(f"/api/courses/{c['id']}/certificate").json(); assert z["person"] == "Umid"
    assert v.get(f"/api/certificates/{z['code'].lower()}").json()["valid"] and v.get("/api/certificates/SYN-0000-0000-0000").json() == {"valid": False}; assert e.put(U, json=c | {"title": "Glia two"}).json()["status"] == "draft" and next(x for x in v.get("/api/courses").json() if x["id"] == c["id"])["title"] == "Glial cells"; assert [r["n"] for r in e.get(U).json()["revisions"]] == [3, 2, 1] and e.delete(U).status_code == 409


# ---------- datasets ----------
HEAD = "condition,measure,unit,value,low,high,interval_note,place,period_start,period_end,population,case_definition,method,evidence_class,verification\n"
def test_dataset_from_file_to_map(app):
    e, f, v = person(app, "editor", "Eva"), person(app, "editor", "Farida"), TestClient(app, headers=H); d = e.post("/api/data", json={"title": "Test register", "licence": "CC BY 4.0", "source_title": "A source", "source_url": "https://example.org/x", "released": "2024-01-01"}).json()["id"]; U = f"/api/data/{d}"
    csvt = HEAD + "teststroke,incidence,per 100 000,194,150,230,,UZ-XO,2019,2019,all ages,WHO,register,measured_local,source opened\nteststroke,incidence,per 100 000,50,,,,UZ-AN,2019,2019,all,WHO,model,national_modeled,\nteststroke,incidence,per 100 000,0,,,,UZ-BU,2019,2019,all,,,insufficient,\n"
    r = e.post(U + "/versions", params={"name": "a.csv"}, content=csvt.encode()).json(); assert r["quality"]["records"] == 1 and [x["row"] for x in r["left_out"]] == [3, 4] and "region" in r["left_out"][0]["text"]
    assert v.get(f"/api/datasets/{d}").status_code == 404; p = e.post(U + "/versions/1/publish"); assert p.status_code == 422 and "nobody else has checked" in p.json()["detail"]; i = e.get(f"/api/datasets/{d}/versions/1").json()[0]["id"]; assert e.post(f"/api/data/records/{i}/check").status_code == 403 and f.post(f"/api/data/records/{i}/check").status_code == 204
    assert e.post(U + "/versions/1/publish").json() == {"published": 1}; m = [x for x in v.get("/api/evidence").json() if x["dataset_id"] == d]; assert m[0]["value"] == 194 and m[0]["licence"] == "CC BY 4.0" and m[0]["released"] == "2024-01-01"; assert e.put(f"/api/data/records/{i}", json={"condition_code": "teststroke", "measure": "incidence", "unit": "x", "geography_id": "UZ-XO", "period_start": 2019, "period_end": 2019, "evidence_class": "measured_local", "value": 1}).status_code == 409
    assert e.post(U + "/versions", params={"copy_from": 1}).json()["version"] == 2; j = e.get(f"/api/datasets/{d}/versions/2").json()[0]["id"]; base = {"condition_code": "teststroke", "measure": "incidence", "unit": "per 100 000", "geography_id": "UZ-XO", "period_start": 2019, "period_end": 2019, "population": "all ages", "case_definition": "WHO", "method": "register", "evidence_class": "measured_local", "value": 190, "low": 150, "high": 230}
    assert f.put(f"/api/data/records/{j}", json=base | {"evidence_class": "national_modeled"}).status_code == 422 and f.put(f"/api/data/records/{j}", json=base).status_code == 200 and f.post(f"/api/data/records/{j}/check").status_code == 403 and e.post(f"/api/data/records/{j}/check").status_code == 204
    assert f.post(U + "/versions/2/publish").status_code == 200; m = [x for x in v.get("/api/evidence").json() if x["dataset_id"] == d]; assert [x["value"] for x in m] == [190]; q = v.get(f"/api/datasets/{d}/compare", params={"a": 1, "b": 2}).json(); assert q["changed"][0]["was"] == {"value": 194}
    e.post(U + "/archive", json={"note": "Replaced"}); assert not [x for x in v.get("/api/evidence").json() if x["dataset_id"] == d] and v.get(f"/api/datasets/{d}").json()["status_note"] == "Replaced"

def test_other_dataset_topics(app):
    e = person(app, "editor"); d = e.post("/api/data", json={"title": "Recordings", "topic": "recordings", "licence": "CC0", "source_title": "s", "source_url": "https://example.org"}).json()["id"]; assert e.post(f"/api/data/{d}/versions", params={"name": "r.csv"}, content=b"t,v\n0,1\n").status_code == 201 and e.post(f"/api/data/{d}/versions/1/publish").status_code == 200; f = TestClient(app).get(f"/api/datasets/{d}").json()["versions"][0]; assert f["columns"] == ["t", "v"] and TestClient(app).get(f"/api/files/{f['file_id']}").content == b"t,v\n0,1\n"


# ---------- background work and health ----------
def test_jobs_retry_and_worker(app, pg):
    core = app.state.core; ad = person(app, "admin"); run_jobs(app)
    with core.db() as c: j = jobs.add(c, "mail", {"to": "x"})
    jobs.work_once(core)
    with core.db() as c: x = c.execute("select status, tries from jobs where id = %s", (j,)).fetchone(); assert x == {"status": "waiting", "tries": 1}; c.execute("update jobs set tries = 2, run_after = now() where id = %s", (j,))
    jobs.work_once(core); s = ad.get("/api/admin/system").json(); assert any(q["id"] == j and q["status"] == "failed" for q in s["jobs"]) and s["errors"]; assert ad.post(f"/api/admin/system/jobs/{j}/retry").status_code == 204
    with core.db() as c: c.execute("delete from jobs where id = %s", (j,))
    w = jobs.Worker(core, .05); w.start(); t = time.time()
    while time.time() - t < 10 and jobs.state(core)["workers"] == 0: time.sleep(.05)
    assert jobs.state(core)["workers"] == 1; w.stop(); assert jobs.state(core)["workers"] == 0

def test_overview_and_analytics_count_real_rows(app, pg):
    ad = person(app, "superadmin"); o = ad.get("/api/admin/overview").json()
    with psycopg.connect(pg) as c: assert o["counts"]["users"] == c.execute("select count(*) from users").fetchone()[0] == o["growth"][-1]["total"]
    TestClient(app, headers=H).post("/api/usage", json={"area": "atlas", "what": "open"}); a = ad.get("/api/admin/analytics").json(); assert any(x["area"] == "atlas" and x["n"] >= 1 for x in a["areas"]) and len(a["registrations"]) == 30 and a["routes"]

def test_a_crash_is_noted_without_private_values(app):
    ad = person(app, "admin")
    @app.get("/api/test/crash")
    def crash(): raise RuntimeError("secret@example.org broke it")
    c = TestClient(app, headers=H, raise_server_exceptions=False); r = c.get("/api/test/crash"); assert r.status_code == 500 and "secret" not in r.text; e = [x for x in ad.get("/api/admin/system").json()["errors"] if "crash" in x["place"]]; assert e and "secret" not in e[0]["message"]

def test_injection_is_only_text(app):
    a = person(app, name="Robert'); drop table users;--"); assert a.get("/api/people", params={"q": "' or 1=1 --"}).status_code == 200 and a.get("/api/search", params={"q": "'; delete from items; --"}).json()["total"] == 0 and a.get("/api/auth/me").json()["user"]["name"].startswith("Robert'")

def test_brian_network_and_sweep(app):
    pytest.importorskip("brian2"); a = person(app); s = {"N": 400, "we": 1.62, "wi": 9, "inputs": 80, "ms": 300}; assert a.post("/api/simulate/jobs", json={"what": "network", "settings": s | {"N": 10 ** 6}}).status_code == 422; j = a.post("/api/simulate/jobs", json={"what": "network", "settings": s}).json()["id"]
    b = {"gNa": 120, "gK": 36, "gL": .3, "ENa": 50, "EK": -77, "EL": -54.387, "C": 1, "I": 0}; k = a.post("/api/simulate/jobs", json={"what": "sweep", "settings": {"base": b, "x": {"name": "I", "from": 0, "to": 12, "n": 3}, "y": {"name": "gK", "from": 30, "to": 40, "n": 3}}}).json()["id"]; run_jobs(app)
    r = a.get(f"/api/simulate/jobs/{j}").json(); assert r["status"] == "done" and r["result"]["synapses"] > 10_000, r; q = a.get(f"/api/simulate/jobs/{k}").json(); assert q["status"] == "done", q; assert all(x[0] == 0 for x in q["result"]["rate"][1:]) and q["result"]["rate"][1][2] > 60; assert person(app).get(f"/api/simulate/jobs/{j}").status_code == 404
