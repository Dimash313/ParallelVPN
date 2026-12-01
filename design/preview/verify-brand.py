"""Compare the committed logo exports with the original supplied ZIP."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile

ARCHIVE_SHA256 = "61c97e4f2f2aef2a1a2867a119ffe3b0026ae9c6909a9c28bb00ac727f3523f3"
BRANDING = Path(__file__).resolve().parents[2] / "packages" / "branding"
PREFIX = "ParallelVPN_Monochrome_Pack/"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()

    with args.archive.open("rb") as archive_bytes:
        checksum = hashlib.file_digest(archive_bytes, "sha256").hexdigest()
    if checksum != ARCHIVE_SHA256:
        raise SystemExit(f"Unexpected archive SHA-256: {checksum}")
    with ZipFile(args.archive) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise SystemExit(f"Corrupt archive member: {corrupt}")
        members = {}
        for tone in ("black", "white"):
            for shape in ("horizontal", "symbol"):
                variant = f"{shape}_{tone}_transparent.svg"
                members[f"{shape}-{tone}.svg"] = f"02_Vector_SVG/{shape}/{variant}"
            png = f"symbol_{tone}_512.png"
            members[f"symbol-{tone}-512.png"] = f"01_Logos_PNG/symbol/transparent/{png}"
        for name, member in members.items():
            source = archive.read(PREFIX + member)
            if source != (BRANDING / name).read_bytes():
                raise SystemExit(f"{name} differs from {member}")
            print(f"{hashlib.sha256(source).hexdigest()}  {name}")
    print(f"Verified original ZIP {checksum} and all {len(members)} byte-identical exports.")


if __name__ == "__main__":
    main()
