#!/usr/bin/env python3
"""Exercise large and deep linked Pulls with real Git and recoverable APFS slots."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import linked_pull_apply as writer
import linked_pull_recovery as recovery
from parity.linked_pull_extended import contents, fixture
from parity.linked_pull_history_gc import prune
from parity.linked_pull_multi import LATE, USER
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks

PUBLISHED = ("minimum", "maximum", "resume", "finalize")
REFUSED = ("below", "above", "old-option", "nested", "byte-budget")
DEEP_REFUSED = ("above", "overdepth", "byte-budget", "addition", "deletion", "untracked-parent", "legacy-option")
DEEP_CASES = ("single", "minimum", "maximum", "resume", "finalize", "rollback", *DEEP_REFUSED)
EXPANDED_REFUSED = ("above", "overdepth", "byte-budget", "legacy-option", "over-manifest")
LARGER_CASES = ("maximum", "wider-bytes", "resume", "rollback", "finalize",
                "above", "overdepth", "over-file", "byte-budget", "legacy-option", "late-edit")
EXPANDED_CASES = ("maximum", "wider-bytes", "wide-manifest", "resume", "finalize", "rollback", "late-edit", *EXPANDED_REFUSED)


def worker(linked, old, new, interrupt, mode):
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == interrupt:
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, large=mode == "large", deep=mode == "deep",
                 expanded=mode == "expanded", larger=mode == "larger", checkpoint=checkpoint)
    raise AssertionError("did not reach the interruption checkpoint")


def check(case, *, kind="large"):
    expanded = kind == "expanded"
    larger = kind == "larger"
    maximum = {"large": 64, "deep": 64, "expanded": recovery.EXPANDED_FILE_LIMIT,
               "larger": recovery.LARGER_FILE_LIMIT}[kind]
    count = {"single": 1, "maximum": maximum, "wide-manifest": maximum, "below": 32, "above": maximum + 1,
             "legacy-option": 32, "over-manifest": 45}.get(case, 33)
    schema = {"large": recovery.LARGE_SCHEMA, "deep": recovery.DEEP_SCHEMA,
              "expanded": recovery.EXPANDED_SCHEMA, "larger": recovery.LARGER_SCHEMA}[kind]
    mode = f"--{kind}-file-set"
    marker = f"LINKED_PULL_{kind.upper()}"
    refused = {"large": REFUSED, "deep": DEEP_REFUSED, "expanded": EXPANDED_REFUSED, "larger": (*EXPANDED_REFUSED, "over-file")}[kind]
    with tempfile.TemporaryDirectory(prefix="godot-linked-large-pull-") as work:
        root = Path(work).resolve()
        depth = {"large": 0, "deep": 8, "expanded": 16, "larger": 16}[kind]
        if larger and case in ("maximum", "overdepth"):
            depth = recovery.LARGER_PARENT_LIMIT
        if case == "overdepth":
            depth = recovery.pull_parent_limit(schema) + 1
        wide_manifest = case == "wide-manifest"
        primary, linked, admin, old, new, names = fixture(
            root, count, long=wide_manifest or (case == "maximum" and not expanded),
            nested=case == "nested", depth=depth, wide_parents=wide_manifest, separate_parents=case == "over-manifest")
        names = tuple(sorted(names))
        wider_payloads = set(names[:7 if larger else 17]) if case == "wider-bytes" else set()
        payload_size = recovery.pull_file_limit(schema) if larger else recovery.MAX_PAYLOAD
        if case in ("byte-budget", "wider-bytes", "over-file", "addition", "deletion"):
            source = root / "source"
            if case == "addition":
                (source / names[0]).with_name("added.bin").write_bytes(b"new")
            elif case == "deletion":
                (source / names[0]).unlink()
            elif case == "over-file":
                (source / names[0]).write_bytes(b"n" * (payload_size + 1))
            else:
                if larger:
                    large_count = len(wider_payloads) if case == "wider-bytes" else 9
                else:
                    large_count = 33 if expanded and case == "byte-budget" else 17
                for name in names[:large_count]:
                    (source / name).write_bytes(b"n" * payload_size)
            run_git(source, "add", ".")
            run_git(source, *USER, "commit", "--amend", "--no-edit", "-q")
            new = run_git(source, "rev-parse", "HEAD")
            run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
            run_git(linked, "update-ref", TRACKER, new)
        live = [linked / name for name in names]
        if case == "untracked-parent":
            # A nested repository marker invalidates directory ownership even while the outer index is clean.
            (live[0].parent / ".git").write_text("gitdir: nested-repository")
        protected = snapshot([primary / ".git/index", linked / "unrelated.txt", *(primary / name for name in names)])
        before = snapshot([admin / "index", admin / "HEAD", *live])
        refs = run_git(primary, "show-ref")
        options = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        commits = ("--expect-old", old, "--expect-incoming", new)
        pending, done = (admin / recovery.SLOTS[key] for key in ("pending", "completed"))
        if case in refused:
            refused_options = ("--extended-file-set",) if case == "old-option" else (mode,)
            if case == "legacy-option":
                refused_options = ("--deep-file-set",) if expanded or larger else ("--extended-file-set", "--allow-nested-paths")
            if case == "over-manifest":
                preview, detail = invoke("linked_pull_apply.py", linked, *options, mode, "--preview", timeout=90)
                assert preview == 1 and "transaction manifest exceeds" in detail["reason"], detail
            status, detail = invoke("linked_pull_apply.py", linked, *options, *refused_options, timeout=90)
            assert status == 1 and detail["state"] == "refused", detail
            if case == "over-manifest":
                assert "transaction manifest exceeds" in detail["reason"], detail
                assert not list(admin.glob("kotlin-pull-*"))
            if case == "over-file":
                assert "incoming blob exceeds the size limit" in detail["reason"], detail
            if case == "byte-budget":
                assert "large Pull exceeds its file byte budget" in detail["reason"], detail
            assert snapshot(before) == before and snapshot(protected) == protected and run_git(primary, "show-ref") == refs
            assert not pending.exists() and not done.exists() and not (admin / "index.lock").exists()
            if case in ("overdepth", "legacy-option"):
                assert "supported ordinary path" in detail["reason"], detail
            if case == "untracked-parent":
                assert (live[0].parent / ".git").read_text() == "gitdir: nested-repository"
            print(f"{marker} case={case} files={count} exit={status} preserved=true")
            return

        if case == "late-edit":
            original_grants = {name: os.environ.get(name) for name in grants(linked)}
            os.environ.update(grants(linked))

            def change_active(phase):
                if phase == "file-1":
                    live[0].write_bytes(LATE)

            try:
                writer.apply(linked, TRACKER, old, new, expanded=expanded, larger=larger, checkpoint=change_active)
            except recovery.Refused as error:
                assert "file or index changed during Pull" in str(error), error
            else:
                raise AssertionError("a late active edit allowed commit publication")
            finally:
                for name, value in original_grants.items():
                    if value is None:
                        os.environ.pop(name, None)
                    else:
                        os.environ[name] = value
            assert live[0].read_bytes() == LATE and (pending / "swap-file-0").read_bytes() == contents(names[0], False)
            assert snapshot([admin / "index", admin / "HEAD"]) == {path: before[path] for path in (admin / "index", admin / "HEAD")}
            assert snapshot(protected) == protected and run_git(primary, "show-ref") == refs and not done.exists()
            print(f"{marker} case={case} files={count} exit=1 preserved=true")
            return

        # The maximum profile verifies the pair of trees, archive objects and
        # worktree snapshots independently in preview, apply and inspection.
        limit = 240 if larger and case == "maximum" else 150
        slot = "rolled-back" if case == "rollback" else "completed"
        selected = "--sealed-slot", slot
        with live[0].open("ab") as editor:
            if case in ("resume", "rollback", "finalize"):
                phase = "ref" if case == "finalize" else "file-12"
                stop = subprocess.run([sys.executable, __file__, "--worker", str(linked), old, new, phase,
                                       kind],
                                      capture_output=True, timeout=160)
                assert stop.returncode == -signal.SIGKILL and not stop.stderr, stop.stderr
                wait_ref_locks(primary, admin)
                status, checked = invoke("linked_pull_recovery.py", linked, "--slot", "pending", timeout=100)
                assert status == 0 and checked["schema"] == schema, checked
                assert checked["state"] == ("published" if case == "finalize" else "pending"), checked
                if case == "resume":
                    status, detail = invoke("linked_pull_apply.py", linked, *options, "--resume", timeout=150)
                elif case == "rollback":
                    status, detail = invoke("linked_pull_rollback.py", linked, *commits, timeout=150)
                else:
                    status, detail = invoke("linked_pull_finalize.py", linked, *commits, timeout=150)
                assert status == 0, detail
            else:
                status, preview = invoke("linked_pull_apply.py", linked, *options, mode, "--preview", timeout=80)
                assert status == 0 and preview["schema"] == schema, preview
                assert [row["path"] for row in preview["changes"]] == list(names), preview
                assert snapshot(before) == before and not pending.exists()
                status, detail = invoke("linked_pull_apply.py", linked, *options, mode,
                                        "--expect-plan", preview["plan_sha256"], timeout=limit)
                assert status == 0 and detail["files"] == list(names), detail
            if case == "finalize":
                editor.write(LATE)
                editor.flush()
                os.fsync(editor.fileno())
        terminal = admin / recovery.SLOTS[slot]
        if case == "maximum":
            assert (terminal / "manifest.json").stat().st_size > recovery.MAX_LEGACY_MANIFEST
        if wide_manifest:
            size = (terminal / "manifest.json").stat().st_size
            assert recovery.MAX_LARGE_MANIFEST < size <= recovery.manifest_size_limit(schema), size
        commit = old if case == "rollback" else new
        assert run_git(linked, "rev-parse", BRANCH) == commit
        run_git(linked, "diff-index", "--cached", "--quiet", commit, "--")
        for path, name in zip(live, names, strict=True):
            wanted = b"n" * payload_size if name in wider_payloads else contents(name, slot == "completed")
            assert path.read_bytes() == wanted, name
        assert snapshot(protected) == protected and not pending.exists() and not (admin / "index.lock").exists()
        if case == "rollback":
            assert snapshot(before) == before
        if case == "minimum":
            status, preview = invoke("linked_pull_retire.py", linked, "--slot", slot, *commits, "--preview", timeout=150)
            assert status == 0, preview
            status, detail = invoke("linked_pull_retire.py", linked, "--slot", slot, *commits,
                                    "--archive-id", preview["archive_id"], timeout=150)
            assert status == 0 and detail["state"] == "retired", detail
            prune(primary, linked, admin, old, new, both=True)
            selected = "--archive", preview["archive_id"]
        output = root / "copy"
        output.mkdir(mode=0o700)
        status, detail = invoke("linked_pull_recovery.py", linked, *selected, "--bundle",
                                "--copy-directory", str(output), timeout=limit if larger else 130)
        assert status == 0 and detail["schema"] == schema, detail
        if case == "minimum":
            assert detail["object_proof"] == "archived", detail
        with ZipFile(detail["bundle"]) as archive:
            assert archive.namelist() == list(names) and archive.testzip() is None
            for name in names:
                late = LATE if case == "finalize" and name == names[0] else b""
                assert archive.read(name) == contents(name, slot == "rolled-back") + late
        if wide_manifest:
            print(f"LINKED_PULL_EXPANDED_MANIFEST bytes={size} recovered=true")
        print(f"{marker} case={case} files={count} exit=0 slot={slot} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        kind = sys.argv[1][2:] if sys.argv[1:2] in (["--deep"], ["--expanded"], ["--larger"]) else "large"
        cases = sys.argv[(1 if kind == "large" else 2):] or {
            "large": (*PUBLISHED, "rollback", *REFUSED), "deep": DEEP_CASES,
            "expanded": EXPANDED_CASES, "larger": LARGER_CASES,
        }[kind]
        for scenario in cases:
            check(scenario, kind=kind)
        marker = f"LINKED_PULL_{kind.upper()}"
        print(f"{marker}_RESULT cases={len(cases)} failures=0")
