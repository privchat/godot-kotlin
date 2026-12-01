from pathlib import Path
import runpy

run = Path(__file__).resolve().parent
root = run / "repo"
probe = runpy.run_path(str(root / "parity/debugger_authored_conditions.py"))
case = "property-top-level-extension-accessors"
original = probe["CASES"][case]


def expect_final_line(source):
    fixture, expected = original(source)
    caller = fixture["expected_full_stacks"][-1]
    first_line = caller[2]
    final_line = first_line + 1
    assert source[final_line - 1].endswith("// top-level extension caller")
    caller[2] = final_line
    fixture["anchors"] = sorted(final_line if line == first_line else line for line in fixture["anchors"])
    for key in ("present_locals", "absent_locals"):
        fixture[key][final_line] = fixture[key].pop(first_line)
    expected[-1][0][1] = final_line
    return fixture, expected


probe["CASES"][case] = expect_final_line
probe["verify"](root, root / "tools/Godot.app/Contents/MacOS/Godot",
                run / "after-multiline-final-line-engine.log", case)
