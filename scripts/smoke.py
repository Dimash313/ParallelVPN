"""Exercise installed Python packages and the TypeScript client on loopback only."""

import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    local_http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for component in ["bot", "worker"]:
        result = subprocess.run(
            [sys.executable, "-m", f"parallel_{component}", "--check"],
            check=True,
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        assert json.loads(result.stdout) == {
            "component": component,
            "mode": "synthetic",
            "status": "ok",
        }
    # Inherit an already-bound loopback socket: no port reservation race.
    with socket.socket() as listener, tempfile.TemporaryFile(mode="w+") as log:
        listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        port = listener.getsockname()[1]
        base_url = f"http://127.0.0.1:{port}"
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "parallel_api.app:create_app",
                "--factory",
                "--fd",
                str(listener.fileno()),
            ],
            pass_fds=(listener.fileno(),),
            stdout=log,
            stderr=log,
            cwd=ROOT,
        )
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("Synthetic API exited before becoming healthy")
                try:
                    with local_http.open(base_url + "/healthz", timeout=0.2) as response:
                        assert json.load(response) == {"status": "ok", "mode": "synthetic"}
                    break
                except (urllib.error.URLError, TimeoutError):
                    time.sleep(0.05)
            else:
                raise TimeoutError("Synthetic API did not become healthy within ten seconds")
            result = subprocess.run(
                ["node", "infrastructure/local/dist/src/cli.js", base_url],
                capture_output=True,
                text=True,
                check=True,
                cwd=ROOT,
                timeout=10,
            )
            assert json.loads(result.stdout) == {"status": "ok", "mode": "synthetic"}
            print("Synthetic integration passed: installed bot/worker checks and TypeScript -> API")
        except BaseException:
            log.seek(0)
            print(log.read(), file=sys.stderr)
            raise
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


if __name__ == "__main__":
    main()
