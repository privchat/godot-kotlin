#!/usr/bin/env python3
"""Audit the dual-language reference, native popups, application captures and headless exports."""
import argparse
import json
from pathlib import Path
import re
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify_interactions import OBSERVED, digest, require

ROOT = Path(__file__).resolve().parents[2]
FILES = {"initial.png", "updated.png", "plain.png", "key-only.png"}


def verify(folder):
    def read(name):
        return json.loads((folder / name).read_text())

    pair = read("pair/result.json")
    require(pair["passed"] and pair["same_language_frames"] and len(pair["runs"]) == 8, "pair")
    require(pair["engine_commit"] == json.loads((ROOT / "tools.lock.json").read_text())["engine_commit"], "version")
    for lang in ("kotlin", "csharp"):
        log = (folder / f"pair/official-{lang}.log").read_text()
        require(pair["official_headless"][lang]["passed"] and "[exit 0]" in log and ".official." in log and
                "KEY_TOOLTIP_API raw=true hidden=true cleared=true" in log, lang)
    names = {f"{phase}-{lang}-{method}" for phase in ("before", "after")
             for lang in ("kotlin", "csharp") for method in ("mobile", "forward_plus")}
    require(set(pair["runs"]) == names, "incomplete renderer matrix")
    for name, row in pair["runs"].items():
        path = folder / "pair" / name
        output = (path / "engine.log").read_text()
        fixed = name.startswith("after-")
        require(OBSERVED in output and "[exit 0]" in output and row["passed"] and row["exit"] == 0, name)
        require(row["trace"] == [s for s in output.splitlines() if s.startswith("KEY_TOOLTIP")], name)
        require(f"updated={str(fixed).lower()} stationary=true" in output, name)
        require(set(row["screenshots"]) == (FILES if fixed else {"initial.png"}), name)
        require(all(digest(path / f) == sha for f, sha in row["screenshots"].items()), name)
    neighbors = {}
    for case in ("tooltip", "inspector-hover", "codeedit-hover"):
        for path in sorted(folder.glob(case + "-*")):
            report = read(path / "results.json")
            row = report["cases"][case]
            if report["passed"] and row["passed"] and row["pointer_unchanged"] and row["front_unchanged"]:
                require(report["engine_sha256"] == pair["binaries"]["after-kotlin"], case)
                require(OBSERVED in (path / row["log"]).read_text(), case)
                neighbors[case] = path.name
                break
        require(case in neighbors, case)

    apps = read("apps/result.json")
    require(apps["passed"] and apps["distinct_uuids"] and apps["pck_matches"], "app export")
    native = read("headless/native-only.json")
    require("none JVM" in native["clean"] and len(native.keys() - {"clean", "linked"}) == 9, "Kotlin/Native")
    summary = {}
    for variant, tag in (("debug", "macos"), ("release", "macos-release")):
        product = apps["products"][variant]
        require(product["artifact_matches"] and product["signature_exit"] == product["export_exit"] == 0, variant)
        mouse = product["launch"]
        require(mouse["passed"] and mouse["clicked"] and mouse["dragged"] and
                OBSERVED in (folder / f"apps/{variant}-launcher.log").read_text(), variant)
        head = read(f"headless/{tag}-export.json")
        require(head["project_state"] == read("headless/macos-export.json")["project_state"], "input drift")
        require(product["pck_sha256"] == apps["products"]["debug"]["pck_sha256"], "app drift")
        for scene in head["scenes"]:
            log = (folder / f"headless/{tag}-product-{scene}.log").read_text()
            require(log.rstrip().endswith("DEVELOPMENT_EXIT_CODE=0"), scene)
        require(product["library_uuid"] == head["product_dylib_uuid"] and not head["packed_script_sources"], tag)
        with zipfile.ZipFile(ROOT / "logs/development/stable-4.8-item-list-tooltip/headless-logs.zip") as previous:
            prior = json.loads(previous.read(tag + "-export.json"))
        require(head["engine_error_lines"] == prior["engine_error_lines"] and head["scenes"] == prior["scenes"], tag)
        require(len(head["results"]) == 65 and all(not row["failures"] and row["callables_balanced"]
                and not any(row["cleanup"].values()) for row in head["results"]), tag)
        summary[variant] = dict(probes=len(head["results"]), uuid=head["product_dylib_uuid"],
                                known_error_lines=head["engine_error_lines_total"], pck=head["pck_sha256"])
        for method in ("mobile", "forward_plus"):
            name = f"{variant}-shortcut-{method}"
            prefix = folder / "apps" / name
            launch = Path(str(prefix) + "-launcher.log").read_text()
            output = Path(str(prefix) + "-app.log").read_text()
            require(OBSERVED in launch and "PASSIVE_LAUNCHSERVICES registered=true window=true" in launch, name)
            require("PROBE_REQUEST channel=argv scene=shortcut_probe" in output and
                    ("Forward Mobile" if method == "mobile" else "Forward+") + " - Using Device" in output, name)
            entry = product["shortcut"][method]
            require(entry["passed"] and entry["launcher_exit"] == 0, name)
            for language in ("kotlin", "csharp"):
                reference = pair["runs"][f"after-{language}-{method}"]
                require(entry["trace"] == reference["trace"] and entry["frames"] == reference["screenshots"], name)
            require(all(digest(Path(str(prefix) + "-" + f)) == sha for f, sha in entry["frames"].items()), name)
            require(entry["trace"] == [s for s in output.splitlines() if s.startswith("KEY_TOOLTIP")], name)
            counters, = [s for s in output.splitlines() if "script counters:" in s]
            ledger = dict(re.findall(r"\b(\w+)=(\d+)", counters))
            require(ledger["instance_create"] == ledger["instance_free"] == "1" and
                    all(ledger[k] == "0" for k in ("instances_alive", "owned_live", "pending_release", "script_refs_held")), name)
    require(summary["debug"]["pck"] == summary["release"]["pck"] and
            summary["debug"]["uuid"] != summary["release"]["uuid"], "variants")
    return dict(passed=True, neighbors=neighbors, exports=summary, packaged_shortcut_windows=4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(verify(parser.parse_args().directory.resolve()), indent=2))
