#!/usr/bin/env python3
"""Check the compiler host's aggregate attachment budgets with small on-disk fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import tempfile

HOST = Path(__file__).resolve().parents[1] / "binding/compiler-tools/editor-completion/host.py"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def explicit_entry(root, identifier, binary, archive, *, bad_archive=False, bad_binary=False):
    library = root / f"{identifier}.klib"
    sources = root / f"{identifier}.zip"
    library.write_bytes(binary)
    sources.write_bytes(archive)
    return {"id": identifier, "klib": str(library), "sources": str(sources),
            "klib_sha256": digest(binary + b"!") if bad_binary else digest(binary),
            "sources_sha256": digest(archive + b"!") if bad_archive else digest(archive)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, default=HOST)
    host = runpy.run_path(str(parser.parse_args().host))
    load = host["load_attachments"]
    load.__globals__.update(ATTACHMENT_BINARY_BYTES=12, ATTACHMENT_ARCHIVE_BYTES=12,
                            ATTACHMENT_ARCHIVE_FILE_BYTES=8)
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-attachment-budget-") as directory:
        root = Path(directory).resolve()
        manifest = root / "explicit.json"
        entries = [
            explicit_entry(root, "bad-archive", b"a", b"11111", bad_archive=True),
            explicit_entry(root, "bad-binary", b"22222222", b"222222", bad_binary=True),
            explicit_entry(root, "over-budget", b"3333", b"33"),
            explicit_entry(root, "fits", b"4444", b"4"),
        ]
        manifest.write_text(json.dumps({"version": 1, "libraries": entries}), encoding="utf-8")
        coverage = []
        selected, seal = load(str(manifest), None, root, {}, coverage)
        assert list(selected) == ["fits"] and coverage == [False], (list(selected), coverage)
        assert seal == load(str(manifest), None, root, {}, [])[1]
        rejected_binary = root / "bad-binary.klib"
        rejected_binary.write_bytes(b"222222222")
        changed_coverage = []
        selected, changed_seal = load(str(manifest), None, root, {}, changed_coverage)
        assert not selected and changed_coverage == [False] and seal != changed_seal
        rejected_binary.write_bytes(b"22222222")

        discovered_root = root / "compiler-tools/gradle-dependencies"
        discovered_root.mkdir(parents=True)
        entries = []
        for identifier, binary in (("bad", b"11111111"), ("large", b"22222"), ("small", b"3333")):
            expected = digest(binary + b"!") if identifier == "bad" else digest(binary)
            filename = f"dep-{expected}.klib"
            (discovered_root / filename).write_bytes(binary)
            entries.append({"id": identifier, "klib": filename, "klib_sha256": expected})
        coverage = []
        selected, _ = load(None, None, root, {"libraries": entries}, coverage)
        assert list(selected) == ["small"] and coverage == [False], (list(selected), coverage)

        pinned = host["pinned_file"]
        budget = host["AttachmentReadBudget"](9)
        assert pinned(str(rejected_binary), 12, "0" * 64, budget=budget) is None
        assert budget.remaining == 1
        assert pinned(str(rejected_binary), 12, budget=budget) is None and budget.remaining == 1 and budget.limited
        budget = host["AttachmentReadBudget"](9)
        assert pinned(str(rejected_binary), 7, budget=budget) is None and budget.remaining == 9 and not budget.limited
        assert pinned(str(root / "fits.zip"), 12, budget=budget) == b"4" and budget.remaining == 8

    print("EDITOR_ATTACHMENT_BUDGET explicit=true discovered=true rejected_bytes_charged=true "
          "oversize_uncharged=true smaller_preserved=true changed_seal=true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
