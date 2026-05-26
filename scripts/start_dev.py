"""
One-command local dev: SQLite + local uploads (no Docker/Postgres/MinIO).

  python scripts/start_dev.py

Then open http://localhost:8080 and log in:
  admin@example.com / adminpass123
"""
from __future__ import annotations

import atexit
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AUTH_DIR = os.path.join(ROOT, "services", "auth")
SUB_DIR = os.path.join(ROOT, "services", "submissions")
CLS_DIR = os.path.join(ROOT, "services", "classifier")
UPLOADS = os.path.join(ROOT, "dev_uploads")

PROCS: list[subprocess.Popen] = []
PORTS = (8001, 8002, 8003, 8080)


def free_ports():
    """Release dev ports if a previous run left processes behind (Windows)."""
    if sys.platform != "win32":
        return
    for port in PORTS:
        try:
            out = subprocess.check_output(
                ["netstat", "-ano"],
                text=True,
                errors="ignore",
            )
            for line in out.splitlines():
                if f":{port}" in line and "LISTENING" in line:
                    parts = line.split()
                    pid = parts[-1]
                    if pid.isdigit() and int(pid) > 0:
                        subprocess.run(
                            ["taskkill", "/F", "/PID", pid],
                            capture_output=True,
                        )
        except (subprocess.CalledProcessError, OSError):
            pass
    time.sleep(1)


def _sqlite_url(path: str) -> str:
    abs_path = os.path.abspath(path).replace("\\", "/")
    return f"sqlite:///{abs_path}"


def env_auth() -> dict[str, str]:
    e = os.environ.copy()
    e["DATABASE_URL"] = _sqlite_url(os.path.join(AUTH_DIR, "dev_auth.db"))
    e["JWT_SECRET"] = "local-dev-secret"
    return e


def env_sub() -> dict[str, str]:
    e = os.environ.copy()
    e["DATABASE_URL"] = _sqlite_url(os.path.join(SUB_DIR, "dev_submissions.db"))
    e["JWT_SECRET"] = "local-dev-secret"
    e["CLASSIFIER_SERVICE_URL"] = "http://127.0.0.1:8003"
    e["USE_LOCAL_STORAGE"] = "true"
    e["LOCAL_STORAGE_DIR"] = UPLOADS
    e["S3_PUBLIC_BASE_URL"] = "http://127.0.0.1:8080/uploads"
    return e


def start(name: str, cwd: str, port: int, extra_env: dict[str, str] | None = None):
    e = os.environ.copy()
    if extra_env:
        e.update(extra_env)
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    print(f"Starting {name} on :{port}...")
    p = subprocess.Popen(cmd, cwd=cwd, env=e)
    PROCS.append(p)
    return p


def _urlopen_no_proxy(url: str, timeout: float = 2):
    """Avoid system HTTP proxy breaking localhost health checks on Windows."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return opener.open(url, timeout=timeout)


def wait_health(url: str, timeout: float = 90) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with _urlopen_no_proxy(url) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def shutdown():
    for p in PROCS:
        if p.poll() is None:
            p.terminate()
    for p in PROCS:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()


def seed_admin():
    e = env_auth()
    e["ADMIN_EMAIL"] = "admin@example.com"
    e["ADMIN_PASSWORD"] = "adminpass123"
    subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "seed_admin.py")],
        env=e,
        cwd=ROOT,
        check=False,
    )


def main():
    os.makedirs(UPLOADS, exist_ok=True)
    atexit.register(shutdown)
    free_ports()

    start("auth", AUTH_DIR, 8001, env_auth())
    start("classifier", CLS_DIR, 8003)
    start("submissions", SUB_DIR, 8002, env_sub())

    print("Waiting for APIs (up to 90s)...")
    time.sleep(4)
    for name, port in [("auth", 8001), ("classifier", 8003), ("submissions", 8002)]:
        if PROCS and any(p.poll() is not None for p in PROCS):
            print(f"ERROR: a service process exited early. Check Python errors above.")
            shutdown()
            sys.exit(1)
    if not wait_health("http://127.0.0.1:8001/health"):
        print("ERROR: auth-service did not start on :8001")
        shutdown()
        sys.exit(1)
    if not wait_health("http://127.0.0.1:8002/health"):
        print("ERROR: submission-service did not start on :8002")
        shutdown()
        sys.exit(1)
    if not wait_health("http://127.0.0.1:8003/health"):
        print("ERROR: classifier-service did not start on :8003")
        shutdown()
        sys.exit(1)

    seed_admin()
    print("\nReady!")
    print("  URL:   http://localhost:8080")
    print("  Admin: admin@example.com / adminpass123")
    print("  Press Ctrl+C to stop all services.\n")

    try:
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "serve_frontend.py")])
    except KeyboardInterrupt:
        pass
    finally:
        shutdown()


if __name__ == "__main__":
    main()
