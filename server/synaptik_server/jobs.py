"""Background work. Jobs wait in PostgreSQL. Several workers can run at once, and no job is taken twice."""
import datetime as dt, json, logging, os, socket, threading, time, uuid
from psycopg.types.json import Jsonb
from . import mail
from .core import Core

log = logging.getLogger("synaptik.jobs")
TRIES = 3


def _mail(core: Core, p: dict) -> dict:
    return {"mail": mail.send(core.s, p["to"], p["subject"], p["text"])}


def _brian(core: Core, p: dict) -> dict:
    from .brian_jobs import run
    return run(p["what"], p["settings"])


def _tidy(core: Core, p: dict) -> dict:
    """Removes what is no longer needed. docs/SECURITY.md lists how long each thing is kept."""
    done = {}
    with core.db() as c:
        for name, q in {
            "attempts": "delete from attempts where at < now() - interval '1 day'", "sessions": "delete from sessions where expires < now()", "email links": "delete from email_tokens where expires < now() - interval '1 day'",
            "literature": "delete from literature_cache where at < now() - interval '7 days'", "finished jobs": "delete from jobs where status in ('done','cancelled') and finished < now() - interval '14 days'", "failed jobs": "delete from jobs where status = 'failed' and finished < now() - interval '60 days'",
            "repeat keys": "delete from idempotency where at < now() - interval '2 days'", "read notifications": "delete from notifications where read < now() - interval '90 days'", "request times": "delete from api_stats where hour < now() - interval '90 days'",
            "daily activity": "delete from active_days where day < current_date - 400", "old invitations": "delete from invitations where expires < now() - interval '30 days'"}.items():
            done[name] = c.execute(q).rowcount
        for f in c.execute("select id from files f where created < now() - interval '1 day' and kind = 'picture' and not exists (select 1 from profiles p where p.avatar = f.id) and not exists (select 1 from project_files q where q.file_id = f.id) and not exists (select 1 from settings where key = 'site' and value->>'logo' = f.id::text)").fetchall():
            c.execute("delete from files where id = %s", (f["id"],))
    return done


KINDS = {"mail": _mail, "brian": _brian, "tidy": _tidy}


def add(c, kind: str, payload: dict, user_id=None) -> str:
    return str(c.execute("insert into jobs (kind, payload, user_id) values (%s, %s, %s) returning id", (kind, Jsonb(payload), user_id)).fetchone()["id"])


def work_once(core: Core) -> bool:
    with core.db() as c:
        c.execute("update jobs set status = 'waiting' where status = 'running' and started < now() - interval '15 minutes' and tries < %s", (TRIES,))
        c.execute("update jobs set status = 'failed', error = 'The worker stopped while it ran.', finished = now() where status = 'running' and started < now() - interval '15 minutes'")
        j = c.execute("update jobs set status = 'running', started = now(), tries = tries + 1 where id = (select id from jobs where status = 'waiting' and run_after <= now() order by created for update skip locked limit 1) returning *").fetchone()
    if not j:
        return False
    try:
        r = KINDS[j["kind"]](core, j["payload"])
        with core.db() as c:
            # The text of a message is private, so it is removed as soon as the message has gone.
            c.execute("update jobs set status = 'done', result = %s, finished = now(), payload = case when kind = 'mail' then '{}'::jsonb else payload end where id = %s", (Jsonb(json.loads(json.dumps(r, default=str))), j["id"]))
            if j["user_id"] and j["kind"] == "brian":
                core.notify(c, j["user_id"], "research", "Your simulation is ready", r.get("summary", ""), f"simulator-cloud-{j['id']}")
    except Exception as e:
        log.exception("job %s failed", j["kind"])
        core.error("job: " + j["kind"], e)
        final = j["tries"] >= TRIES or j["kind"] == "brian"
        with core.db() as c:
            c.execute("update jobs set status = %s, error = %s, run_after = now() + make_interval(secs => %s), finished = case when %s then now() end where id = %s", ("failed" if final else "waiting", str(e)[:400], 30 * 4 ** j["tries"], final, j["id"]))
    return True


class Worker(threading.Thread):
    def __init__(self, core: Core, wait: float = 1.5):
        super().__init__(daemon=True, name="synaptik-worker")
        self.core, self.wait, self.stop_now = core, wait, threading.Event()
        self.id = f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:4]}"

    def run(self) -> None:
        tidy = seen = 0.0
        while not self.stop_now.is_set():
            try:
                now = time.monotonic()
                if now - seen > 15 or not seen:
                    seen = now
                    with self.core.db() as c:
                        c.execute("insert into workers (id) values (%s) on conflict (id) do update set seen = now()", (self.id,))
                        c.execute("delete from workers where seen < now() - interval '1 day'")
                    self.core.flush()
                if now - tidy > 3600 or not tidy:
                    tidy = now
                    with self.core.db() as c:
                        if not c.execute("select 1 from jobs where kind = 'tidy' and created > now() - interval '55 minutes'").fetchone():
                            add(c, "tidy", {})
                while not self.stop_now.is_set() and work_once(self.core):
                    pass
            except Exception as e:  # the database may be restarting
                log.warning("worker: %s", e)
            self.stop_now.wait(self.wait)

    def stop(self) -> None:
        self.stop_now.set()
        self.join(timeout=5)
        try:
            with self.core.db() as c:
                c.execute("delete from workers where id = %s", (self.id,))
        except Exception:
            pass


def state(core: Core) -> dict:
    with core.db() as c:
        w = c.execute("select count(*) as n, max(seen) as seen from workers where seen > now() - interval '45 seconds'").fetchone()
        q = {r["status"]: r["n"] for r in c.execute("select status, count(*) as n from jobs group by status")}
        old = c.execute("select extract(epoch from now() - min(created))::int as s from jobs where status = 'waiting' and run_after <= now()").fetchone()["s"]
    return {"workers": w["n"], "seen": w["seen"], "waiting": q.get("waiting", 0), "running": q.get("running", 0), "failed": q.get("failed", 0), "done": q.get("done", 0), "oldest_waiting_seconds": old}


__all__ = ["Worker", "add", "state", "work_once", "dt"]
