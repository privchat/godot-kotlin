"""Replay both single-hook failures, all four hook shapes and packaged products."""
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from verify_products import verify_products


root = Path(sys.argv[1])
with ZipFile(root / "builds.zip") as builds:
    assert builds.testzip() is None
    for mode, wrong in (("getter", {"lives": 17, "stance": 1}), ("predicate", {"lives": 3})):
        with ZipFile(root / f"before-{mode}.zip") as before, ZipFile(root / f"after-{mode}.zip") as after:
            for src in ("export_scalar_store.kt", "ExportScalarStore.cs"):
                assert before.read(src) == after.read(src)
            data = json.loads(before.read("result.json"))
            assert "TOOL_BUILD " + data["binding"] in builds.read(f"before-{mode}.log").decode()
            assert data["binding"] != json.loads(after.read("result.json"))["binding"]
            for name in ("csharp", "csharp-window", "kotlin"):
                assert data[name]["passed"] and data[name]["exit"] == 0
            assert not data["kotlin-window"]["passed"] and data["kotlin-window"]["exit"] == 1
            log = before.read("kotlin-window.log").decode()
            assert "activated=false front_unchanged=true pointer_unchanged=true" in log
            assert f"SCALAR_RESULT failures={4 * len(wrong)}" in log
            for node in ("Derived", "Unit"):
                for key, value in wrong.items():
                    for step in ("base", "restore_redo"):
                        assert f"SCALAR key={key} step={node}_{step} value={value} warning=false ok=false" in log
    ordinary = json.loads(builds.read("roundordinary/result.json"))
    binding = ordinary["binding"]
    first = json.loads(builds.read("first/csharp-reference.json"))["kotlin_runtime"]
    assert not first["deployed_matches_build"] and first["unchanged"]
    assert first["begin"]["built_library_sha256"] == binding
    for case in ("roundinherit", "roundordinary"):
        assert json.loads(builds.read(f"first/{case}/result.json"))["binding"] == first["begin"]["deployed_library_sha256"]
    for lang in ("kotlin", "csharp"):
        for suffix, count in (("", 20), ("-window", 36), ("-reload", 8)):
            row = ordinary[lang + suffix]
            assert row["passed"] and row["exit"] == 0 and len(row["trace"]) == count
    for mode in ("after-getter", "after-predicate", "plain", "both", "roundinherit"):
        path = root / (mode + ".zip")
        subprocess.run([sys.executable, "-B", Path(__file__).with_name("verify_inheritance.py"), path], check=True)
        with ZipFile(path) as z:
            sha = json.loads(z.read("result.json"))["binding"]
            if mode == "roundinherit":
                assert sha == binding
            else:
                assert "TOOL_BUILD " + sha in builds.read(mode + ".log").decode()
with ZipFile(root / "headless.zip") as z:
    for variant, suffix in (("debug", ""), ("release", "-release")):
        deploy = json.loads(z.read(f"deployment{suffix}.json"))
        export = json.loads(z.read(f"macos{suffix}-export.json"))
        assert deploy["dylib_sha256"] == export["deployed_dylib_sha256"]
        assert deploy[f"{variant}_uuid"] == export["product_dylib_uuid"]
        if variant == "debug":
            assert deploy["dylib_sha256"] == binding
verify_products(root, binding)
print("Verified both original failures, all tool combinations, placeholders and ordinary Inspector.")
