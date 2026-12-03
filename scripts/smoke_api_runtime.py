"""Check the built API wheel with only its locked runtime dependencies."""

import hashlib
import http.client
import importlib.util
import json
import os
import signal
import socket
import subprocess
import sys
import sysconfig
import tempfile
import time
import tomllib
from pathlib import Path
from types import FrameType

ROOT = Path(__file__).resolve().parents[1]
API_PACKAGE = "parallelvpn-api"
FORBIDDEN_MODULES = (
    "alembic",
    "asyncpg",
    "hatchling",
    "httpx2",
    "mypy",
    "psycopg",
    "psycopg2",
    "pytest",
    "ruff",
    "sqlalchemy",
)


def installed(python: Path) -> dict[str, str]:
    result = subprocess.check_output(
        ["uv", "pip", "list", "--python", str(python), "--format", "json"], text=True, cwd=ROOT
    )
    return {package["name"]: package["version"] for package in json.loads(result)}


def reject_app_io(event: str, args: tuple[object, ...]) -> None:
    # An optional-import or I/O exception handler in the app must not hide a violation.
    if event == "import" and str(args[0]).split(".")[0] in FORBIDDEN_MODULES:
        print(f"Forbidden dev/DB import in API smoke: {args[0]}", file=sys.stderr, flush=True)
        os._exit(1)
    if event in {
        "os.exec",
        "os.posix_spawn",
        "os.system",
        "socket.connect",
        "socket.getaddrinfo",
        "socket.sendto",
        "sqlite3.connect",
        "subprocess.Popen",
    }:
        print(f"Forbidden application I/O in API smoke: {event}", file=sys.stderr, flush=True)
        os._exit(1)


def serve(fd: int) -> None:
    prefix = Path(sys.prefix).resolve()
    site_packages = Path(sysconfig.get_path("purelib")).resolve()
    if not sys.flags.isolated or prefix == Path(sys.base_prefix).resolve():
        raise RuntimeError("API smoke must run with an isolated virtual environment")
    if not site_packages.is_relative_to(prefix) or prefix.is_relative_to(ROOT):
        raise RuntimeError("API smoke environment must be outside the repository")
    config = (prefix / "pyvenv.cfg").read_text()
    if "include-system-site-packages = false" not in config.splitlines():
        raise RuntimeError("API smoke environment exposes system site-packages")

    available = [name for name in FORBIDDEN_MODULES if importlib.util.find_spec(name) is not None]
    if available:
        raise RuntimeError(f"Unexpected dev/DB modules in API smoke: {', '.join(available)}")
    sys.addaudithook(reject_app_io)

    import uvicorn
    from parallel_api import app as api

    origin = Path(str(api.__file__)).resolve(strict=True)
    if not origin.is_relative_to(site_packages) or origin.is_relative_to(ROOT):
        raise RuntimeError(f"API loaded from outside the isolated wheel installation: {origin}")
    print(f"API module installed at {origin}", flush=True)
    app = api.create_app()
    with socket.socket(fileno=fd) as listener:
        config_uvicorn = uvicorn.Config(app, log_level="warning", access_log=False)
        uvicorn.Server(config_uvicorn).run(sockets=[listener])


def startup_timeout(_signal: int, _frame: FrameType | None) -> None:
    raise RuntimeError("Installed API did not complete startup and loopback health within 10s")


def check_health(port: int, process: subprocess.Popen[bytes]) -> None:
    previous_handler = signal.signal(signal.SIGALRM, startup_timeout)
    signal.alarm(10)
    try:
        while process.poll() is None:
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.25)
            try:
                connection.request("GET", "/healthz")
                with connection.getresponse() as response:
                    if response.status != 200:
                        raise RuntimeError(f"Expected health HTTP 200, received {response.status}")
                    body = response.read(1025)
                    if len(body) > 1024:
                        raise RuntimeError("Synthetic health response exceeds 1024 bytes")
                    payload = json.loads(body)
                    if payload != {"status": "ok", "mode": "synthetic"}:
                        raise RuntimeError(f"Unexpected synthetic health response: {payload!r}")
                    return
            except (ConnectionRefusedError, TimeoutError):
                time.sleep(0.05)
            finally:
                connection.close()
        raise RuntimeError(f"Installed API exited before health check ({process.returncode})")
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous_handler)


def loopback_smoke(python: Path, directory: Path) -> None:
    # Keep the loopback port reserved through child startup.
    with socket.socket() as listener, tempfile.TemporaryFile() as log:
        listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        port = listener.getsockname()[1]
        process = subprocess.Popen(
            [str(python), "-I", str(Path(__file__).resolve()), "--serve", str(listener.fileno())],
            cwd=directory,
            pass_fds=(listener.fileno(),),
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            try:
                check_health(port, process)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
                    print("Installed API did not stop within 5s; killed it", file=sys.stderr)
            if process.returncode not in {0, -signal.SIGTERM}:
                raise RuntimeError(f"Installed API exited with status {process.returncode}")
        finally:
            log.seek(0)
            print(log.read().decode(errors="replace"), end="", flush=True)


def main() -> None:
    project = tomllib.loads((ROOT / "services/api/pyproject.toml").read_text())["project"]
    api_version = project["version"]
    wheels = sorted((ROOT / "dist").glob("parallelvpn_api-*.whl"))
    if len(wheels) != 1 or not wheels[0].name.startswith(f"parallelvpn_api-{api_version}-"):
        raise RuntimeError(f"Expected one built API wheel for {api_version}; found {wheels}")
    wheel = wheels[0]
    with wheel.open("rb") as artifact:
        digest = hashlib.file_digest(artifact, "sha256").hexdigest()
    print(f"API wheel {wheel.name} SHA256 {digest}", flush=True)

    with tempfile.TemporaryDirectory(prefix="parallel-api-runtime-", dir="/tmp") as directory:
        runtime = Path(directory) / "runtime"
        python = runtime / "bin/python"
        requirements = runtime.parent / "runtime.txt"
        subprocess.run(
            [
                "uv",
                "export",
                "--locked",
                "--offline",
                "--package",
                API_PACKAGE,
                "--no-default-groups",
                "--no-emit-workspace",
                "--format",
                "requirements-txt",
                "--output-file",
                str(requirements),
            ],
            cwd=ROOT,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        subprocess.run(
            ["uv", "venv", "--no-python-downloads", "--python", sys.executable, str(runtime)],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [
                "uv",
                "pip",
                "sync",
                "--python",
                str(python),
                "--require-hashes",
                "--only-binary",
                ":all:",
                str(requirements),
            ],
            cwd=ROOT,
            check=True,
        )
        locked_runtime = installed(python)
        if API_PACKAGE in locked_runtime:
            raise RuntimeError("The runtime dependency export included the API workspace project")
        subprocess.run(
            ["uv", "pip", "install", "--offline", "--no-deps", "--python", str(python), str(wheel)],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(["uv", "pip", "check", "--python", str(python)], cwd=ROOT, check=True)
        actual = installed(python)
        if actual != locked_runtime | {API_PACKAGE: api_version}:
            raise RuntimeError(f"Unexpected installed API runtime packages: {actual}")
        print(f"Installed API and {len(locked_runtime)} locked runtime dependencies:")
        print(json.dumps(actual, sort_keys=True), flush=True)
        loopback_smoke(python, requirements.parent)
        print("Isolated API runtime wheel smoke passed: HTTP 200, health ok, synthetic mode")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--serve":
        serve(int(sys.argv[2]))
    elif len(sys.argv) == 1:
        main()
    else:
        raise SystemExit("Usage: python3 scripts/smoke_api_runtime.py")
