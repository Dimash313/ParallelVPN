"""Run the free MIT-licensed Gitleaks CLI against all fetched Git history.

Pin both the release and the Linux x64 archive SHA-256. Verify before execution.
The archive digest was checked against the upstream GitHub release asset metadata
and checksums file on 2026-12-01. Never print findings without redaction.
"""

import hashlib
import io
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path

VERSION = "8.30.1"
SHA256 = "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
URL = (
    f"https://github.com/gitleaks/gitleaks/releases/download/v{VERSION}/"
    f"gitleaks_{VERSION}_linux_x64.tar.gz"
)


def main() -> None:
    with urllib.request.urlopen(URL, timeout=60) as response:
        archive = response.read()
    if hashlib.sha256(archive).hexdigest() != SHA256:
        raise SystemExit("Gitleaks archive integrity check failed")
    with tempfile.TemporaryDirectory(prefix="parallel-gitleaks-") as directory:
        binary = Path(directory) / "gitleaks"
        with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
            member = bundle.getmember("gitleaks")
            if not member.isfile():
                raise SystemExit("Gitleaks archive does not contain the expected executable")
            extracted = bundle.extractfile(member)
            assert extracted is not None
            binary.write_bytes(extracted.read())
        binary.chmod(0o700)
        subprocess.run(
            [str(binary), "git", "--redact", "--no-banner", "--log-opts=--all", "."],
            check=True,
            cwd=Path(__file__).resolve().parents[1],
        )


if __name__ == "__main__":
    main()
