"""Step from one short interpolation to the next without arming the second line."""
import sys
from pathlib import Path

repo = Path.cwd().resolve()
sys.path.insert(0, str(repo))
from parity import debugger_authored_conditions as driver


def stepping_fixture(source):
    fixture, expected = driver.raw_short_template_operands(source)
    first, second, compact = fixture["anchors"]
    fixture["anchors"] = [first, compact]
    fixture["step_after"] = [first]
    assert second == expected[1][0][1]
    return fixture, expected


driver.CASES["raw-short-template-step"] = stepping_fixture
driver.verify(repo, (repo / "tools/Godot.app/Contents/MacOS/Godot").resolve(strict=True),
              Path(sys.argv[1]).resolve(), "raw-short-template-step")
