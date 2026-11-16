#!/usr/bin/env python3
"""P5-342 — triage the `virtual (an override, not a call)` denominator by what the engine actually does with it.

`logs/development/api-coverage.json` skips one member per inherited virtual of every generated class with the reason
`virtual (an override, not a call)`: the wrapper has nothing to call, because the *engine* is the caller. The count
(1114 members at the dump this report was built from) has never been split, so the work list behind matrix 1.x/5.x's
"pick the ones a current platform can trigger and give a real caller" was the whole number.

The engine writes its own side of that pair down in one place: `core/object/class_db.h`'s `GDVIRTUAL_*` macros. A class
that wants a script override registers it in its `_bind_methods()` with `GDVIRTUAL_BIND(_name, "arg", …)`, and every
place that means to run one says `GDVIRTUAL_CALL(_name, …)`. Scanning the pinned engine source therefore answers, per
name, whether the engine ever asks for it — and per (class, name), whether that class's inheritance chain binds it,
which is the pair this repository skipped.

Buckets for each skipped member (chain resolved through the dump's `inherits`):
  engine-calls-it                a call site ships in every build — triggerable; the caller's file:line is the evidence
  engine-calls-it-editor-or-module-only
                                 call sites exist, but all of them sit under `editor/`, `modules/<x>/` or `platform/`
                                 or inside a preprocessor guard, so only a matching binary asks for the override
  bound-not-called               the chain binds it, no call site exists — nothing in this engine tree asks for it
  not-a-script-virtual           the dump calls it virtual yet nothing binds it — the `StyleBox._get_draw_rect` shape
  not-in-the-dump                no call site, no binder, and the dump does not mark the method virtual either — the
                                 report and the dump disagree, so the run refuses

Call sites carry their area: `editor/…` runs only in the editor binary, `modules/<x>/…` needs that module in the build,
`platform/…` is per-OS, the rest ships everywhere. That split is what turns "current platform can trigger" from a
claim into a computed statement.

Run `python3 parity/api_virtual_census.py` for the numbers, `--write` to save `logs/development/api-virtual-census.json`
(that is what `dev.py verify-virtual-census` does, and it refuses any member it cannot place).
"""

import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "logs/development/api-coverage.json"
OUT = ROOT / "logs/development/api-virtual-census.json"
LOCK = ROOT / "tools.lock.json"
AREAS = ("core", "scene", "modules", "editor", "servers", "platform", "main")
# A call site living here needs a build that contains it: the editor binary, an optional module, or one OS.
EDITOR_ONLY_AREAS = ("editor", "modules", "platform")
# Sources that carry an executed assertion for a virtual: the scene probes and the Kotlin bodies they drive.
PROBE_SOURCES = ("test-project/scene", "test-project/scripts", "binding/src/scripts/kotlin")
BIND_RE = re.compile(r"^\s*GDVIRTUAL_BIND(?:_COMPAT)?\(\s*([A-Za-z_][A-Za-z0-9_]*)")
CALL_RE = re.compile(r"\bGDVIRTUAL_CALL\(\s*([A-Za-z_][A-Za-z0-9_]*)")
OWNER_RE = re.compile(r"^\s*(?:template\s*<[^>]*>\s*)?(?:[A-Za-z_][A-Za-z0-9_]*(?:\s*\*{1,2}\s*|\s+)|const\s+)*"
                      r"([A-Za-z_][A-Za-z0-9_]*)(?:<[^>]*>)?::_bind_methods\s*\(\s*\)")
GUARD_RE = re.compile(r"^\s*#(ifdef|ifndef|if|elif|else|endif)\b(.*)")


def engine_commit(engine: Path) -> str:
    expected = json.loads(LOCK.read_text())["engine_commit"]
    got = subprocess.run(["git", "-C", str(engine), "rev-parse", "HEAD"], text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.strip()
    if got != expected:
        raise SystemExit(f"api_virtual_census: {engine} is at {got[:9] or 'unknown'}, the lock pins {expected[:9]} — "
                         "the census would describe a different engine than the products")
    return expected


def scan_engine(engine: Path):
    """`(class, name) -> bindings` plus `name -> call sites`, read off the pinned engine source.

    A virtual is bound by the class whose `_bind_methods()` body contains the `GDVIRTUAL_BIND` line: the region starts
    at the signature and ends at the brace in column 0. Attributing by "nearest enclosing `X::y(`" instead would read
    the `ClassDB::bind_method(...)` statements that fill the same body as a definition of a class named `ClassDB`,
    which then hides every real binder. Call sites need no owner at all — the file:line is the evidence.
    """
    binds, calls, stray = collections.defaultdict(list), collections.defaultdict(list), 0
    for area in AREAS:
        root = engine / area
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.cpp")):
            if "third_party" in path.parts:
                continue
            relative = str(path.relative_to(engine))
            owner, guards = None, []
            for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if match := OWNER_RE.match(line):
                    owner = match.group(1)
                elif owner and line.startswith("}"):
                    owner = None
                if guard := GUARD_RE.match(line):
                    kind, condition = guard.group(1), guard.group(2).strip()
                    if kind == "endif":
                        if guards:
                            guards.pop()
                    elif kind == "else":
                        if guards:
                            guards[-1] = f"{guards[-1]} (else)"
                    elif kind == "elif":
                        if guards:
                            guards[-1] = condition or "1"
                    else:
                        guards.append(condition or "1")
                if found := BIND_RE.match(line):
                    if owner:
                        binds[(owner, found.group(1))].append(
                            {"at": f"{relative}:{number}", "guard": " && ".join(guards)})
                    else:
                        stray += 1
                elif found := CALL_RE.search(line):
                    if not line.lstrip().startswith(("//", "*")):
                        calls[found.group(1)].append(
                            {"at": f"{relative}:{number}", "guard": " && ".join(guards)})
    return binds, calls, stray


def probe_names():
    found = set()
    for directory in PROBE_SOURCES:
        root = ROOT / directory
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.suffix in {".gd", ".kt", ".tscn"}:
                found.update(re.findall(r"\b_[a-z][a-z0-9_]*\b", path.read_text(encoding="utf-8", errors="replace")))
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", default=str(ROOT.parent / "godot"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    engine = Path(args.engine)
    if not engine.is_dir():
        raise SystemExit(f"api_virtual_census: no engine source at {engine}")
    commit = engine_commit(engine)
    report = json.loads(REPORT.read_text())
    dump = ROOT / report["dump"]
    if not dump.is_file():
        raise SystemExit(f"api_virtual_census: the report names a dump that is not on disk: {report['dump']}")
    api = json.loads(dump.read_text())
    inherits = {c["name"]: c.get("inherits") for c in api["classes"]}
    declared = {(c["name"], m["name"]) for c in api["classes"] for m in c.get("methods", []) if m.get("is_virtual")}
    binds, calls, stray = scan_engine(engine)
    chains = {}

    def chain_of(cls):
        if cls not in chains:
            seen, out, walk = set(), [], cls
            while walk and walk not in seen:
                seen.add(walk)
                out.append(walk)
                walk = inherits.get(walk)
            chains[cls] = out
        return chains[cls]

    probed = probe_names()
    members = sorted({(c["name"], m["name"]) for c in report["classes"] for m in c["members"]
                      if m["kind"] == "method" and m.get("reason") == "virtual (an override, not a call)"})
    census, rows, refused, outside = collections.Counter(), [], [], []
    for cls, name in members:
        binder = next((ancestor for ancestor in chain_of(cls) if (ancestor, name) in binds), None)
        sites = calls.get(name, [])
        if binder is None and sites:
            # The engine binds some virtuals on a native parent the dump never lists (AStar2D's `_compute_cost` is
            # bound inside `AStar::_bind_methods`, and `AStar` is not a script class), so a call site with no dump-side
            # binder is still the engine asking for the override — recorded, not refused.
            outside.append(f"{cls}.{name}")
        if sites:
            areas = sorted({"/".join(s["at"].split("/")[:2 if s["at"].startswith("modules/") else 1])
                            for s in sites})
            guards = sorted({s["guard"] for s in sites if s["guard"]})
            # A call site that is neither guarded nor inside the editor, a module or a platform directory is compiled
            # into every product, so its override is reachable from any of them. Anything else needs a matching build.
            everywhere = any(s["at"].split("/")[0] not in EDITOR_ONLY_AREAS and not s["guard"] for s in sites)
            bucket = "engine-calls-it" if everywhere else "engine-calls-it-editor-or-module-only"
            census[bucket] += 1
            rows.append({"class": cls, "method": name, "bucket": bucket, "boundBy": binder,
                         "callers": [s["at"] for s in sites[:4]], "callerAreas": areas,
                         "callerGuards": guards, "namedInAProbe": name in probed})
        elif binder:
            census["bound-not-called"] += 1
            rows.append({"class": cls, "method": name, "bucket": "bound-not-called", "boundBy": binder,
                         "namedInAProbe": name in probed})
        elif (cls, name) in declared:
            census["not-a-script-virtual"] += 1
            rows.append({"class": cls, "method": name, "bucket": "not-a-script-virtual",
                         "namedInAProbe": name in probed})
        else:
            census["not-in-the-dump"] += 1
            refused.append({"class": cls, "method": name, "why": "the dump does not mark this method virtual"})

    def names(bucket):
        return sorted({r["method"] for r in rows if r["bucket"] == bucket})

    triggerable = names("engine-calls-it") + names("engine-calls-it-editor-or-module-only")
    out = {
        "report": str(REPORT.relative_to(ROOT)), "reportApiVersion": report.get("apiVersion"),
        "dump": str(dump.relative_to(ROOT)), "dumpVersion": api["header"]["version_full_name"],
        "engineSource": str(engine), "engineCommit": commit,
        "bindPairs": len(binds), "bindsOutsideBindMethods": stray,
        "callNames": len(calls), "callSites": sum(len(v) for v in calls.values()),
        "denominator": len(members), "buckets": dict(sorted(census.items())),
        "boundOutsideDump": len(outside), "boundOutsideDumpNames": sorted(set(outside)),
        "triggerableDistinctNames": len(set(triggerable)),
        "triggerableNamedInAProbe": len({n for n in triggerable if n in probed}),
        "names": {bucket: names(bucket) for bucket in census},
        "members": rows,
    }
    if refused:
        raise SystemExit(f"api_virtual_census: {len(refused)} members could not be placed, first "
                         f"{refused[:3]} — see the bucket rules in this file's docstring")
    print(f"api_virtual_census: denominator={out['denominator']} engineBindPairs={out['bindPairs']} "
          f"callSites={out['callSites']} buckets={out['buckets']} boundOutsideDump={out['boundOutsideDump']}")
    print(f"  names a product can trigger: {len(set(triggerable))}, of which a probe already names "
          f"{out['triggerableNamedInAProbe']}")
    if args.write:
        OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
        print(f"  wrote {OUT.relative_to(ROOT)} ({len(rows)} members)")
    else:
        print("  (dry run; --write to save)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
