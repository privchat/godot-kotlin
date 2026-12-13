"""Compare the failing native button workflow with the fixed tool and custom-hook variants."""
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from verify_products import verify_products

root = Path(sys.argv[1])
with ZipFile(root / "before.zip") as z:
    before = json.loads(z.read("result.json"))
    assert not before["kotlin-window"]["passed"] and before["csharp-window"]["passed"]
    text = z.read("kotlin-window.log").decode()
    assert "SCALAR_RESULT failures=8" in text and "activated=false front_unchanged=true pointer_unchanged=true" in text
    for node in ("Derived", "Unit"):
        for key, value in (("lives", 3), ("stance", 1)):
            for step in ("base", "restore_redo"):
                assert f"SCALAR key={key} step={node}_{step} value={value} warning=false ok=false" in text
    before_source = z.read("export_scalar_store.kt")

with ZipFile(root / "builds.zip") as builds:
    assert builds.testzip() is None
    first = json.loads(builds.read("first/csharp-reference.json"))
    assert not first["passed"] and not first["kotlin_runtime"]["unchanged"]
    race = json.loads(builds.read("scan/csharp-reference.json"))
    assert not race["passed"] and race["kotlin_runtime"]["unchanged"]
    assert race["ogg_packet_pages"]["inspector"]["csharp"]["diagnostics"] == ["WARNING: Scan thread aborted..."]
    for i in range(3):
        log = builds.read(f"scan/check{i}.log")
        assert b"INSPECTOR_SCAN_IDLE frames=120" in log and b"WARNING:" not in log and b"ERROR:" not in log
        assert b"CSHARP_OGG_PACKET_PAGES_INSPECTOR_RESULT failures=0" in log and log.rstrip().endswith(b"[exit 0]")
    assert "TOOL_BUILD " + before["binding"] in builds.read("build.log").decode()
    for case, log in (("tool", "fixed.log"), ("custom", "custom-build.log"), ("placeholder", None)):
        path = root / (case + ".zip")
        subprocess.run([sys.executable, "-B", Path(__file__).with_name("verify_inheritance.py"), path], check=True)
        with ZipFile(path) as z:
            binding = json.loads(z.read("result.json"))["binding"]
            if log:
                assert "TOOL_BUILD " + binding in builds.read(log).decode()
                source = z.read("export_scalar_store.kt")
                assert (source == before_source) == (case == "tool")
                assert binding != before["binding"]
            else:
                assert "export_scalar_store.kt" not in z.namelist()
                main_binding = binding
    assert race["kotlin_runtime"]["begin"]["deployed_library_sha256"] == main_binding
    ordinary = json.loads(builds.read("round7/result.json"))
    assert ordinary["binding"] == main_binding
    for lang in ("kotlin", "csharp"):
        for suffix, count in (("", 20), ("-window", 36), ("-reload", 8)):
            row = ordinary[lang + suffix]
            assert row["passed"] and row["exit"] == 0 and len(row["trace"]) == count
print("Pre-fix failure, tool, custom hooks, placeholders and ordinary scene verified.")
verify_products(root, main_binding)

with ZipFile(root / "headless.zip") as z:
    for language in ("csharp", "kotlin"):
        log = z.read(f"scan/csharp-reference-ogg-packet-pages-inspector-{language}.log")
        assert b"INSPECTOR_SCAN_IDLE frames=120" in log and b"WARNING:" not in log and b"ERROR:" not in log
        assert b"CSHARP_OGG_PACKET_PAGES_INSPECTOR_RESULT failures=0" in log and log.rstrip().endswith(b"[exit 0]")
