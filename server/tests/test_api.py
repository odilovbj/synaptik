import datetime as dt, json, uuid
import httpx, pytest
from fastapi.testclient import TestClient
from synaptik_server.app import create_app
from synaptik_server.config import Settings
H = {"X-Synaptik": "1"}; seen = []
def upstream(req: httpx.Request) -> httpx.Response:
    """Stands in for outside services, so the tests need no network and no key."""
    seen.append(req)
    if "europepmc" in req.url.host + req.url.path: return httpx.Response(200, json={"hitCount": 1, "resultList": {"result": [{"id": "1", "source": "MED", "pmid": "1", "doi": "10.1/x", "title": "A <i>test</i> title.", "authorString": "One A, Two B.", "pubYear": "2020", "abstractText": "<h4>Results</h4>We found it.", "pubTypeList": {"pubType": ["journal article", "retracted publication"]}}]}})
    if "crossref" in req.url.host: return httpx.Response(404) if "missing" in str(req.url) else httpx.Response(200, json={"message": {"title": ["A title"], "updated-by": [{"type": "retraction"}]}})
    if "anthropic" in req.url.host: return httpx.Response(200, json={"content": [{"type": "text", "text": "An answer"}], "usage": {"input_tokens": 30, "output_tokens": 20}, "model": "m"})
    return httpx.Response(500)
@pytest.fixture(scope="module")
def app(pg): return create_app(Settings(database_url=pg, secure_cookies=False, admin_email="boss@example.org", ai_key="test-key", ai_model="m", ai_daily_per_user=2, ai_monthly_tokens=1000, secret_key="test-secret", worker="off"), httpx.Client(transport=httpx.MockTransport(upstream)))
@pytest.fixture
def new(app):
    def f(email=None, name="Person"):
        c = TestClient(app, headers=H); e = email or f"{uuid.uuid4().hex[:10]}@example.org"; r = c.post("/api/auth/register", json={"email": e, "name": name, "password": "correct horse battery"}); assert r.status_code == 201, r.text; c.email = e; c.uid = r.json()["user"]["id"]; return c
    return f
@pytest.fixture(autouse=True)
def no_limits(app, pg):
    import psycopg
    with psycopg.connect(pg) as c: c.execute("delete from attempts")
def staff(app, new, role):
    c = new()
    with app.state.core.db() as d: d.execute("update users set role = %s, verified = now() where id = %s", (role, c.uid))
    return c
trail = lambda id="t1", title="T": {"format": "synaptik-trail", "version": 1, "id": id, "title": title, "steps": [], "links": [], "runs": [], "sources": []}
item = lambda id="i1", **k: {"id": id, "kind": "trail", "title": "T", "updated": dt.datetime.now(dt.timezone.utc).isoformat(), "data": {"a": 1}} | k

def test_health_and_headers(app):
    r = TestClient(app).get("/api/health"); assert r.json()["service"] == "synaptik" and "default-src 'self'" in r.headers["content-security-policy"]
def test_account_life(new, app):
    c = new(); assert c.get("/api/auth/me").json()["user"]["email"] == c.email; assert "password" not in c.get("/api/auth/me").text
    assert c.post("/api/auth/password", json={"current": "wrong", "password": "another long one"}).status_code == 403; assert c.post("/api/auth/password", json={"current": "correct horse battery", "password": "another long one"}).status_code == 204
    d = TestClient(app, headers=H); assert d.post("/api/auth/login", json={"email": c.email, "password": "correct horse battery"}).status_code == 401; assert d.post("/api/auth/login", json={"email": c.email.upper(), "password": "another long one"}).status_code == 200
    assert c.post("/api/auth/logout").status_code == 204; assert c.get("/api/items").status_code == 401; assert d.request("DELETE", "/api/auth/account", json={"password": "another long one"}).status_code == 204; assert d.get("/api/auth/me").json()["user"] is None
def test_registration_rules(new, app):
    c = new(); t = TestClient(app, headers=H); assert t.post("/api/auth/register", json={"email": c.email, "name": "x", "password": "correct horse battery"}).status_code == 409; assert t.post("/api/auth/register", json={"email": "bad", "name": "x", "password": "correct horse battery"}).status_code == 422; assert t.post("/api/auth/register", json={"email": "a@b.uz", "name": "x", "password": "short"}).status_code == 422; assert t.post("/api/auth/register", json={"email": "a@b.uz", "name": "x", "password": "aaaaaaaaaaaa"}).status_code == 422
def test_login_is_rate_limited(new, app):
    c = new(); t = TestClient(app, headers=H); codes = [t.post("/api/auth/login", json={"email": c.email, "password": "nope"}).status_code for _ in range(9)]; assert codes[:8] == [401] * 8 and codes[8] == 429
def test_other_sites_cannot_write(new):
    c = new(); del c.headers["X-Synaptik"]; assert c.post("/api/groups", json={"name": "g"}).status_code == 403
def test_work_is_private_and_keeps_the_newest(new):
    a, b = new(), new(); assert a.put("/api/items/i1", json=item()).status_code == 204; assert a.get("/api/items").json()[0]["data"] == {"a": 1}; assert b.get("/api/items").json() == []
    assert b.delete("/api/items/i1").status_code == 204; assert len(a.get("/api/items").json()) == 1; a.put("/api/items/i1", json=item(updated="2001-01-01T00:00:00Z", data={"old": 1})); assert a.get("/api/items").json()[0]["data"] == {"a": 1}
    assert a.put("/api/items/other", json=item()).status_code == 422; assert a.put("/api/items/i1", json=item(kind="evil")).status_code == 422; assert a.put("/api/items/big", json=item("big", data="x" * 3_100_000)).status_code == 413
def test_sharing(new, app):
    a, b = new(name="Aziza"), new(); boss = staff(app, new, "superadmin"); assert a.put("/api/shared/t1", json={"title": "T", "json": json.dumps(trail())}).json()["status"] == "pending"; assert not [x for x in b.get("/api/shared").json() if x["ownerId"] == a.uid]; assert boss.post(f"/api/admin/moderation/trail/{a.uid}/t1", json={"decision": "approved"}).status_code == 204; assert a.put("/api/shared/t1", json={"title": "T", "json": "{}"}).status_code == 422
    s = [x for x in b.get("/api/shared").json() if x["ownerId"] == a.uid]; assert s[0]["owner"] == "Aziza" and not s[0]["mine"] and a.email not in json.dumps(s); b.delete("/api/shared/t1"); assert any(x["ownerId"] == a.uid for x in b.get("/api/shared").json()); a.delete("/api/shared/t1"); assert not any(x["ownerId"] == a.uid for x in b.get("/api/shared").json())
def test_groups_never_overwrite_silently(new):
    a, b, c = new(), new(), new(); g = a.post("/api/groups", json={"name": "Lab"}).json()["id"]; assert b.get(f"/api/groups/{g}/trails/t1").status_code == 404; assert b.post(f"/api/groups/{g}/members", json={"email": b.email}).status_code == 404
    assert a.post(f"/api/groups/{g}/members", json={"email": b.email}).status_code == 204; assert a.post(f"/api/groups/{g}/members", json={"email": c.email, "role": "reader"}).status_code == 204; u = f"/api/groups/{g}/trails/t1"
    assert a.put(u, json={"data": trail(), "rev": 0}).json()["rev"] == 1; assert b.put(u, json={"data": trail(title="B"), "rev": 1}).json()["rev"] == 2; assert a.put(u, json={"data": trail(title="A"), "rev": 1}).status_code == 409; assert a.get(u).json()["data"]["title"] == "B"; assert c.put(u, json={"data": trail(), "rev": 2}).status_code == 403; assert c.get(u).status_code == 200; assert b.post(f"/api/groups/{g}/members", json={"email": c.email}).status_code == 403
def test_literature_and_doi(app):
    c = TestClient(app, headers=H); p = c.get("/api/literature", params={"q": "kcnq2"}).json()["papers"][0]; assert p["title"] == "A test title" and p["type"] == "retracted publication" and p["abstract"] == "Results We found it."; n = len(seen); c.get("/api/literature", params={"q": "KCNQ2"}); assert len(seen) == n  # second answer comes from the cache
    assert c.get("/api/verify", params={"doi": "10.1234/ok"}).json() == {"found": True, "title": "A title", "retracted": True}; assert c.get("/api/verify", params={"doi": "10.1234/missing"}).json() == {"found": False}; assert c.get("/api/verify", params={"doi": "http://evil"}).status_code == 422
def test_ai_is_counted_and_key_stays_secret(new, app):
    assert TestClient(app, headers=H).post("/api/ai", json={"prompt": "x"}).status_code == 401; c = new(); r = c.post("/api/ai", json={"prompt": "x"}); assert r.json()["text"] == "An answer" and "test-key" not in r.text; assert seen[-1].headers["x-api-key"] == "test-key"; assert c.post("/api/ai", json={"prompt": "x"}).status_code == 200; assert c.post("/api/ai", json={"prompt": "x"}).status_code == 429; assert "test-key" not in repr(Settings(database_url="x", ai_key="test-key"))
def test_evidence_rules(new, pg):
    import psycopg
    boss, x, y = new("boss@example.org"), new(), new(); o = {"condition_code": "stroke", "measure": "incidence", "unit": "per 100,000", "value": 194, "geography_id": "UZ-XO", "geography_level": "region", "period_start": 2019, "period_end": 2019, "evidence_class": "measured_local", "source_title": "S", "source_url": "https://example.org", "source_licence": "CC BY 4.0"}
    assert x.post("/api/evidence", json=o).status_code == 403
    with psycopg.connect(pg) as c: c.execute("update users set role = 'editor' where id in (%s, %s)", (x.uid, y.uid))
    r = x.post("/api/evidence", json=o | {"evidence_class": "national_modeled"}); assert r.status_code == 422 and "region" in r.json()["detail"]; assert x.post("/api/evidence", json=o | {"evidence_class": "insufficient"}).status_code == 422
    i = x.post("/api/evidence", json=o | {"population": "all ages", "method": "register", "case_definition": "WHO", "interval_note": "none reported"}).json()["id"]; assert x.post(f"/api/evidence/{i}/check").status_code == 403; assert boss.post(f"/api/evidence/{i}/publish").status_code == 422; assert y.post(f"/api/evidence/{i}/check").status_code == 204; assert new().post(f"/api/evidence/{i}/publish").status_code == 403; assert boss.post(f"/api/evidence/{i}/publish").status_code == 204; assert boss.get("/api/evidence").json()[0]["value"] == 194
def test_migrations_run_once(pg, app):
    from synaptik_server.db import make_pool, migrate
    p = make_pool(pg); assert migrate(p) == []; p.close()
def test_brian2_agrees_with_the_browser(new):
    pytest.importorskip("brian2"); c = new(); r = c.post("/api/simulate/brian2", json={"gNa": 120, "gK": 36, "gL": .3, "I": 10, "ENa": 50, "EK": -77, "EL": -54.387, "C": 1}); assert r.status_code == 200, r.text; assert len(r.json()["spikes"]) == 11 and abs(r.json()["spikes"][1] - 36.8227) < .05; assert c.post("/api/simulate/brian2", json={"gK": 1e9}).status_code == 422
