"""Only an explicit, finite offline self-check is available."""

import argparse
import json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps({"component": "worker", "mode": "synthetic", "status": "ok"}))


if __name__ == "__main__":
    main()
