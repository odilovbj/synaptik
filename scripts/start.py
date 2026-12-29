"""Starts all of Synaptik on this computer: the web app, the server and its own small PostgreSQL.
Windows: double-click start.bat.   macOS and Linux: ./start.sh
The first start downloads what is needed and takes a few minutes. Later starts take seconds. Your data stays in your home folder, in synaptik-data."""
import hashlib, os, pathlib, shutil, subprocess, sys, threading, time, urllib.request, venv, webbrowser

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOME = pathlib.Path(os.environ.get("SYNAPTIK_HOME") or pathlib.Path.home() / "synaptik-data")
WIN = os.name == "nt"


def stop(text: str) -> None:
    print("\n" + text)
    if WIN and sys.stdin.isatty():
        input("Press Enter to close this window.")
    sys.exit(1)


def run(cmd: list, **k) -> None:
    if subprocess.run(cmd, **k).returncode:
        stop("This step did not work: " + " ".join(map(str, cmd)) + "\nThe reason is in the lines above. Check your internet connection and start again.")


def digest(files) -> str:
    h = hashlib.sha256()
    for f in files:
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()


def once(mark: pathlib.Path, value: str, todo) -> None:
    """Does something only when its inputs changed since last time."""
    if not (mark.is_file() and mark.read_text() == value):
        todo()
        mark.write_text(value)


def main() -> None:
    if sys.version_info < (3, 11):
        stop(f"Synaptik needs Python 3.11 or newer. This is Python {sys.version.split()[0]}. Get a new one at https://www.python.org/downloads/")
    HOME.mkdir(parents=True, exist_ok=True)
    env = ROOT / ".venv"
    py = env / ("Scripts/python.exe" if WIN else "bin/python")
    if not py.is_file():
        print("Preparing Python for Synaptik…")
        venv.create(env, with_pip=True)
    req = [ROOT / "server" / n for n in ("requirements.txt", "requirements-local.txt")]
    once(env / "synaptik-installed", digest(req), lambda: run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", req[1]]))

    npm = shutil.which("npm")
    dist = ROOT / "dist"
    src = [p for d in ("src", "public") for p in sorted((ROOT / d).rglob("*")) if p.is_file()] + [ROOT / n for n in ("package-lock.json", "index.html", "admin.html", "vite.config.ts")]
    if npm:
        def build() -> None:
            print("Building the web app…")
            once(ROOT / ".npm-installed", digest([ROOT / "package-lock.json"]) + str((ROOT / "node_modules").is_dir()), lambda: run([npm, "ci", "--no-audit", "--no-fund"], cwd=ROOT))
            run([npm, "run", "build"], cwd=ROOT)
        if (dist / "index.html").is_file():
            once(HOME / "built", digest(src), build)
        else:
            build()
            (HOME / "built").write_text(digest(src))
    elif not (dist / "index.html").is_file():
        stop("Synaptik needs Node.js to build its web app. Get the LTS version at https://nodejs.org, accept the defaults, then start again.")

    mail = HOME / "administrator.txt"
    e = dict(os.environ)
    if not e.get("ADMIN_EMAIL"):
        if not mail.is_file() and sys.stdin.isatty():
            print("\nWhich e-mail address will you use? The account with this address becomes the administrator.\nIt stays on this computer. Nothing is sent to it.")
            mail.write_text(input("E-mail: ").strip())
        if mail.is_file():
            e["ADMIN_EMAIL"] = mail.read_text().strip()
    port = e.setdefault("PORT", "8000")

    def show() -> None:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2)
                if e.get("SYNAPTIK_NO_BROWSER") != "1":
                    webbrowser.open(f"http://localhost:{port}/")
                print("  Ready. Close this window, or press Ctrl and C, to stop Synaptik.\n")
                return
            except OSError:
                time.sleep(1)

    threading.Thread(target=show, daemon=True).start()
    try:
        raise SystemExit(subprocess.run([str(py), "-m", "synaptik_server", "local"], cwd=ROOT / "server", env=e).returncode)
    except KeyboardInterrupt:
        print("\nSynaptik has stopped. Your data is safe in", HOME)


if __name__ == "__main__":
    main()
