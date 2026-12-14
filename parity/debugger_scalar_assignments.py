"""Run five in-place operators per scalar signature through the headless Godot debugger."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

import debugger_authored_conditions as debugger

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import dev

SAMPLES = {
    "Int": ("-17", -17), "Long": ("9007199254740991L", 9007199254740991),
    "Short": ("(-300).toShort()", -300), "Byte": ("(-128).toByte()", -128),
    "Float": ("1.25f", 1.25), "Double": ("-2.75", -2.75),
    "Boolean": ("false", False), "Char": ("'中'", "中"), "String": ('"文 字"', "文 字"),
}


def generate():
    lines = ["package test.project", "import godot.scripting.Export", "import godot.scripting.GodotScript",
             "class BreakStore : GodotScript() {", '    @Export var continuationTrace: String = ""']
    cells, cases = [], {}
    for scalar, (literal, value) in SAMPLES.items():
        for optional in (False, True):
            tag = ("Optional" if optional else "") + scalar
            cell = tag + "Cell"
            function = "kotlin_update_" + tag.lower()
            typename = scalar + ("?" if optional else "")
            cells.append(f"private class {cell}(var hits: Long = 0L)")
            definitions = []
            for index, (name, (token, *_)) in enumerate(debugger.MEMBER_ASSIGNMENTS.items()):
                modifier = "inline " if (index % 2 == 0) == optional else ""
                definitions.append((name, token, len(lines) + 1))
                lines.extend([f"    private {modifier}operator fun {cell}.{name}(value: {typename}) {{",
                              '        continuationTrace += if (value == null) "n" else "v"' if optional
                              else '        continuationTrace += "v"',
                              "        hits += 1L", "    }"])
            lines.extend([f"    fun {function}(): String {{", '        continuationTrace = ""',
                          f"        val cell = {cell}()"])
            stacks, stops, anchors = [], [], []
            trace = ""
            for name, token, declaration in definitions:
                anchors.append(declaration)
                for arg, expected in [(literal, value)] + ([("null", None)] if optional else []):
                    lines.extend([f"        cell {token}", f"            ({arg})"])
                    for line in (declaration, declaration + 1):
                        stacks.append([6, debugger.STORE, line, name, debugger.STORE, len(lines), function])
                        stops.append(([debugger.STORE, line, name], {"value": expected, "continuationTrace": trace}))
                    trace += "n" if expected is None else "v"
            lines.extend(['        return "${cell.hits}:$continuationTrace"', '    }'])
            fixture = {"anchors": anchors, "step_after": anchors, "calls": [[function]],
                       "results": [f"{len(trace)}:{trace}"], "unique_locals": ["value"],
                       "present_locals": {frame[1]: ["value"] for frame, _ in stops},
                       "record_full_stack": True, "expected_full_stacks": stacks}
            cases[tag] = (fixture, stops)
    return "\n".join(lines + ["}", *cells, ""]), cases


def run(generator, *, extra_sources=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--case", action="append")
    args = parser.parse_args()
    out = args.output.resolve()
    src = out / "src"
    src.mkdir(parents=True, exist_ok=True)
    project = out / "test-project"
    script, cases = generator()
    (src / "break_store.kt").write_text(script)
    for filename, content in (extra_sources or {}).items():
        (src / filename).write_text(content)
    shutil.copy2(ROOT / "binding/src/scripts/kotlin/closure_store.kt", src)
    shutil.copy2(ROOT / "tools.lock.json", out)
    subprocess.run([str(dev.BINDING / "gradlew"), "-p", str(dev.BINDING), "--console=plain", "--max-workers=2",
                    f"-Pgodot.project={project}", f"-Pgodot.scripts={src}", f"-Pgodot.buildDir={out / 'build'}",
                    "deployDebugMacos"], env=dev.java_env(), check=True, timeout=1800)
    shutil.copy2(ROOT / "test-project" / debugger.EXT, project / debugger.EXT)
    assert (project / "scripts/break_store.kt").read_text() == script
    print("LIBRARY", dev.digest(project / debugger.BINDING))
    scripts = []
    for filename, content in (extra_sources or {}).items():
        assert (project / "scripts" / filename).read_text() == content
        scripts.append("scripts/" + filename)
    for case in args.case or cases:
        debugger.CASES[case] = lambda source, result=cases[case]: result
        debugger.verify(out, ROOT / "tools/Godot.app/Contents/MacOS/Godot", out / (case + ".log"), case,
                        extra_scripts=scripts)


if __name__ == "__main__":
    run(generate)
