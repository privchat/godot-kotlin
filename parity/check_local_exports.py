"""Apply the Actions product checks to local ditto archives, without claiming a remote run."""
import argparse
import hashlib
import json
from pathlib import Path

from verify_ci_artifact import ROOT, verify_exports


class Products:
    def __init__(self, logs, debug, release):
        self.logs = logs
        self.packages = {"debug.zip": debug, "release.zip": release}

    def read(self, member):
        return (self.logs / Path(member).name).read_bytes()

    def open(self, member):
        return self.packages[member].open("rb")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, default=ROOT / "logs/development")
    parser.add_argument("--debug", required=True, type=Path)
    parser.add_argument("--release", required=True, type=Path)
    args = parser.parse_args()
    lock = json.loads((ROOT / "tools.lock.json").read_text())
    pair = Products(args.logs, args.debug, args.release)
    verify_exports(pair, lock)
    for variant, tag in (("debug", "macos"), ("release", "macos-release")):
        report = json.loads(pair.read(f"logs/{tag}-export.json"))
        with pair.open(variant + ".zip") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        print(variant, "zip_sha256", digest, "uuid", report["product_dylib_uuid"],
              "library", report["product_dylib_sha256"], "pck", report["pck_sha256"],
              "scenes", len(report["scenes"]))
    print("real pair passed")
    try:
        verify_exports(Products(args.logs, args.release, args.debug), lock)
    except ValueError as error:
        if not str(error).startswith(("invalid debug executable", "debug export mismatch:")):
            raise
        print("swapped pair rejected", error)
    else:
        raise SystemExit("Swapped applications incorrectly accepted")


if __name__ == "__main__":
    main()
