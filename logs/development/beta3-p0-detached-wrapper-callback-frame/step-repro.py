"""Step into the first release statement without arming its source line."""
from pathlib import Path
import sys

repo = Path.cwd().resolve()
sys.path.insert(0, str(repo))
from parity import debugger_authored_conditions as driver


def step_into_release(source):
    fixture, expected = driver.detached_object_callback_frame(source, "wrapper")
    before = next(index for index, line in enumerate(source, 1)
                  if line.rstrip().endswith("// detached wrapper before"))
    release = before + 1
    assert source[release - 1].strip() == "node?.free()"
    assert release not in fixture["anchors"]
    fixture["step_after"] = [before]
    for key in ("expected_variants", "variant_values", "verify_borrowed_callback_objects"):
        fixture.pop(key)
    for key in ("present_locals", "absent_locals"):
        fixture[key][release] = fixture[key][before]
    stacks = []
    wanted = []
    for stack, (frame, values) in zip(fixture["expected_full_stacks"], expected, strict=True):
        stacks.append(stack)
        wanted.append((frame, values))
        if frame[1] == before:
            stepped = stack.copy()
            stepped[2] = release
            stacks.append(stepped)
            wanted.append((stepped[1:4], values))
    fixture["expected_full_stacks"] = stacks
    return fixture, wanted


driver.CASES["detached-wrapper-step"] = step_into_release
driver.verify(repo, (repo / "tools/Godot.app/Contents/MacOS/Godot").resolve(strict=True),
              Path(sys.argv[1]).resolve(), "detached-wrapper-step")
