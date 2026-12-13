#!/usr/bin/env python3
"""Audit the combined interaction profile against paired windows and exported app logs."""
import argparse
import hashlib
import json
from pathlib import Path
import re

CASES = ("scene-tree-tooltip", "item-list-tooltip", "tree-tooltip", "tab-menu-tooltip",
         "rich-image-tooltip", "rich-link-hover", "graph-connection-hover", "graph-wire-lifecycle",
         "graph-drag-targets")
OBSERVED = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def verify(directory):
    def report(group):
        obj = json.loads((directory / group / "result.json").read_text())
        require(obj["passed"], group)
        return obj

    graph = report("graph-drag-targets")
    root = Path(__file__).resolve().parents[1]
    require(graph["engine_commit"] == json.loads((root / "tools.lock.json").read_text())["engine_commit"], "engine")
    builds = graph["binaries"]
    counts = {}
    for case in CASES:
        result = report(case)
        scene = case == "scene-tree-tooltip"
        threads = ("-safe", "-separate") if case == "graph-wire-lifecycle" else ("",)
        names = {"before", "after"} if scene else {
            f"{build}-{language}-{backend}{thread}" for build in ("before", "after")
            for language in ("kotlin", "csharp") for backend in ("mobile", "forward_plus") for thread in threads}
        require(set(result["runs"]) == names and result["engine_commit"] == graph["engine_commit"], case)
        if not scene:
            expected = builds.copy()
            # These two regressions isolate behavior after a prerequisite fix.
            if case in ("rich-link-hover", "graph-wire-lifecycle"):
                prior = root / "logs/development" / f"stable-4.8-{case}" / "result.json"
                baseline = json.loads(prior.read_text())["binaries"]
                for language in ("kotlin", "csharp"):
                    expected["before-" + language] = baseline["before-" + language]
            require(result["binaries"] == expected and result["kotlin_dylib_sha256"] == graph["kotlin_dylib_sha256"], case)
        for name, row in result["runs"].items():
            path = directory / case / name
            log = (path / ("editor.log" if scene else "engine.log")).read_text()
            require(row["passed"] and row["exit"] == 0 and OBSERVED in log and "[exit 0]" in log, path)
            require(row["trace"] and all(line in log.splitlines() for line in row["trace"]), path)
            if scene:
                require(row["binary_sha256"] == builds[name + "-kotlin"], path)
            if name.startswith("after"):
                require(not re.search("ERROR:|leaked at exit|Leaked instance", log, re.I), path)
            key = "frames" if threads[0] else "screenshots"
            frames = row[key]
            require(frames and all(digest(path / file) == sha for file, sha in frames.items()), path)
            if "-kotlin-" in name:
                other = result["runs"][name.replace("-kotlin-", "-csharp-")]
                require(frames == other[key] and row["trace"] == other["trace"], path)
        counts[case] = len(names)

    apps = report("apps")
    require(apps["pck_matches"] and apps["distinct_uuids"] and apps["same_graph_frames"]
            and apps["same_menu_frames"] and apps["same_input_frames"] and apps["same_texture_frames"], "package parity")
    debug, release = (apps["products"][v] for v in ("debug", "release"))
    require(debug["pck_sha256"] == release["pck_sha256"] and debug["pck_bytes"] == release["pck_bytes"] > 0
            and debug["engine_uuid"] != release["engine_uuid"] and debug["library_uuid"] != release["library_uuid"], "artifacts")
    ledgers = {}
    for variant in ("debug", "release"):
        product = apps["products"][variant]
        require(product["passed"] and product["metadata"]["passed"] and product["artifact_matches"] and product["export_exit"] == product["signature_exit"] == 0, variant)
        for backend, slot, suffix in (("mobile", "launch", ""), ("forward_plus", "forward_plus", "-forward-plus")):
            name = variant + suffix
            launch = product[slot]
            path = directory / "apps"
            launcher = (path / f"{name}-launcher.log").read_text()
            require(launch["passed"] and launch["launcher_exit"] == 0 and OBSERVED in launcher and "PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher, name)
            require(launch["clicked"] and launch["dragged"] and launch["metal"], name)
            textures = launch["texture_frames"]
            require(textures["partial"] == textures["complete"], name)
            for label, sha in (("frame", launch["frame_png_sha256"]), ("input", launch["input_frame_sha256"]),
                               ("menu", launch["menu_frame_sha256"]), ("partial", textures["partial"]),
                               ("complete", textures["complete"])):
                require(digest(path / f"{name}-{label}.png") == sha, (name, label))
            output = (path / f"{name}-app.log").read_text()
            events = [line for line in output.splitlines() if line.startswith("GRAPH_DRAG_TARGET")]
            for language in ("kotlin", "csharp"):
                ref = graph["runs"][f"after-{language}-{backend}"]
                require(events == ref["trace"] and launch["graph_frames"] == ref["screenshots"], name)
            require(set(launch["graph_frames"]) == {"snapped.png", "departed.png"}, name)
            for file, sha in launch["graph_frames"].items():
                require(digest(path / f"{name}-{file}") == sha, (name, file))
            counters, = [line for line in output.splitlines() if "script counters:" in line]
            ledger = {k: int(n) for k, n in re.findall(
                r"\b(instance_create|instance_free|instances_alive|owned_live|pending_release|script_refs_held)=(\d+)", counters)}
            require(ledger["instance_create"] == ledger["instance_free"] == 9 and
                    ledger["instances_alive"] == ledger["owned_live"] == ledger["pending_release"] == ledger["script_refs_held"] == 0, name)
            ledgers[name] = ledger
    return dict(passed=True, windows=counts, application_instances=ledgers, binaries=builds,
                templates=apps["engine_sha256"], engine_commit=graph["engine_commit"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(verify(parser.parse_args().directory), indent=2))
