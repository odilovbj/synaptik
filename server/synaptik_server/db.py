"""Connection pool and migrations. Each file in migrations/ runs once, in order, inside one transaction."""
import hashlib, pathlib
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

MIGRATIONS = pathlib.Path(__file__).resolve().parent.parent / "migrations"

def make_pool(url: str) -> ConnectionPool:
    return ConnectionPool(url, min_size=1, max_size=10, kwargs={"row_factory": dict_row, "autocommit": False}, open=True, timeout=15)

def migrate(pool: ConnectionPool) -> list[str]:
    done = []
    with pool.connection() as c:
        c.execute("select pg_advisory_xact_lock(74210)")
        c.execute("create table if not exists schema_migrations (name text primary key, sha256 text not null, at timestamptz not null default now())")
        have = {r["name"]: r["sha256"] for r in c.execute("select name, sha256 from schema_migrations")}
        for f in sorted(MIGRATIONS.glob("*.sql")):
            sql = f.read_text("utf-8"); h = hashlib.sha256(sql.encode()).hexdigest()
            if f.name in have:
                if have[f.name] != h:
                    raise RuntimeError(f"{f.name} was changed after it ran. Add a new migration instead.")
                continue
            c.execute(sql); c.execute("insert into schema_migrations (name, sha256) values (%s, %s)", (f.name, h)); done.append(f.name)
    return done
