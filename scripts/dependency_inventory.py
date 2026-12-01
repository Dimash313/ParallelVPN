"""Record registry license/provenance metadata; validate lock coverage offline.

--refresh uses public registry metadata. Review changes; this is not a legal opinion.
Artifact integrity is enforced by uv.lock and package-lock.json, not this inventory.
"""

import argparse
import json
import tomllib
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "DEPENDENCIES.json"

# Reviewed wheel license texts when the registry lacks an SPDX/license field.
# Package versions and wheel SHA-256s match uv.lock; do not carry these forward blindly.
REVIEWED_LICENSES = {
    ("colorama", "0.4.6"): (
        "BSD-3-Clause",
        "4f1d9991f5acc0ca119f9d443620b77f9d6b33703e51011c16baf57afb285fc6",
    ),
    ("magic-filter", "1.0.12"): (
        "MIT",
        "e5929e544f310c2b1f154318db8c5cdf544dd658efa998172acd2e4ba0f6c6a6",
    ),
    ("pathspec", "1.1.1"): (
        "MPL-2.0",
        "a00ce642f577bf7f473932318056212bc4f8bfdf53128c78bbd5af0b9b20b189",
    ),
    ("trove-classifiers", "2026.9.21.13"): (
        "Apache-2.0",
        "8b1ff4f9c191b1040b71c37f1e445ab99732911e3cd91de52838453a854d7a17",
    ),
}


def locked_packages() -> list[tuple[str, str, str]]:
    python_lock = tomllib.loads((ROOT / "uv.lock").read_text())
    npm_lock = json.loads((ROOT / "package-lock.json").read_text())
    packages = {
        ("pypi", package["name"], package["version"])
        for package in python_lock["package"]
        if "registry" in package["source"]
    }
    for path, package in npm_lock["packages"].items():
        if "node_modules/" in path and not package.get("link"):
            name = path.rsplit("node_modules/", 1)[1]
            packages.add(("npm", name, package["version"]))
    return sorted(packages)


def fetch_metadata(package: tuple[str, str, str]) -> dict[str, str]:
    ecosystem, name, version = package
    url = (
        f"https://pypi.org/pypi/{name}/{version}/json"
        if ecosystem == "pypi"
        else f"https://registry.npmjs.org/{name}/{version}"
    )
    with urllib.request.urlopen(url, timeout=30) as response:
        metadata: dict[str, Any] = json.load(response)
    if ecosystem == "pypi":
        info = metadata["info"]
        license_value = info.get("license_expression") or info.get("license")
        license_basis = "Published registry metadata"
        if not license_value and (name, version) in REVIEWED_LICENSES:
            license_value, wheel_hash = REVIEWED_LICENSES[name, version]
            license_basis = f"Reviewed wheel LICENSE text; SHA-256 {wheel_hash}"
        upstream = info.get("project_urls") or {}
        source = next(
            (upstream[key] for key in ["Source", "Repository", "Homepage"] if key in upstream),
            info.get("home_page") or url,
        )
    else:
        license_value = metadata.get("license")
        license_basis = "Published registry metadata"
        repository = metadata.get("repository") or {}
        source = repository.get("url", url) if isinstance(repository, dict) else repository
    if not isinstance(license_value, str) or not license_value.strip():
        raise ValueError(f"Manual license review required: {ecosystem}:{name}@{version}")
    # Keep the complete published metadata field, even for legacy license text.
    return {
        "ecosystem": ecosystem,
        "name": name,
        "version": version,
        "declared_license": license_value.strip(),
        "license_basis": license_basis,
        "registry_metadata": url,
        "upstream": str(source),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--refresh", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    packages = locked_packages()
    if args.refresh:
        with ThreadPoolExecutor(max_workers=6) as pool:
            records = list(pool.map(fetch_metadata, packages))
        INVENTORY.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n")
    records = json.loads(INVENTORY.read_text())
    recorded = sorted((r["ecosystem"], r["name"], r["version"]) for r in records)
    if recorded != packages or any(
        not r["declared_license"] or not r["registry_metadata"] or not r["upstream"]
        for r in records
    ):
        raise SystemExit("Dependency inventory differs from locks or has incomplete provenance")
    print(f"Dependency inventory covers {len(records)} locked third-party releases")


if __name__ == "__main__":
    main()
