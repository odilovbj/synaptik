import glob, os, pathlib, shutil, socket, subprocess, sys, tempfile
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

@pytest.fixture(scope="session")
def pg():
    """A real PostgreSQL server for the tests. Uses TEST_DATABASE_URL when set (as in CI), otherwise starts one."""
    if os.environ.get("TEST_DATABASE_URL"): yield os.environ["TEST_DATABASE_URL"]; return
    b = sorted(glob.glob("/usr/lib/postgresql/*/bin"))
    if not b: pytest.skip("PostgreSQL is not installed")
    d = tempfile.mkdtemp(prefix="synaptik-pg-"); as_pg = ["runuser", "-u", "postgres", "--"] if os.geteuid() == 0 else []
    if as_pg: shutil.chown(d, "postgres")
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    subprocess.run([*as_pg, f"{b[-1]}/initdb", "-D", f"{d}/data", "-U", "synaptik", "-A", "trust", "-E", "UTF8"], check=True, capture_output=True, cwd="/")
    subprocess.run([*as_pg, f"{b[-1]}/pg_ctl", "-D", f"{d}/data", "-o", f"-p {port} -k {d} -c listen_addresses=127.0.0.1 -c fsync=off", "-l", f"{d}/log", "-w", "start"], check=True, capture_output=True, cwd="/")
    subprocess.run([f"{b[-1]}/createdb", "-h", "127.0.0.1", "-p", str(port), "-U", "synaptik", "synaptik"], check=True)
    yield f"postgresql://synaptik@127.0.0.1:{port}/synaptik"
    subprocess.run([*as_pg, f"{b[-1]}/pg_ctl", "-D", f"{d}/data", "-m", "immediate", "stop"], capture_output=True, cwd="/"); shutil.rmtree(d, ignore_errors=True)
