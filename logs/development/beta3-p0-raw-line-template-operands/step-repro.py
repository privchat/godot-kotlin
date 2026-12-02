"""Step into the first raw interpolation's local helper."""
import sys
from pathlib import Path

repo = Path.cwd().resolve()
sys.path.insert(0, str(repo))
from parity import debugger_authored_conditions as driver

def stepping_fixture(source):
    fixture, expected = driver.raw_line_template_operands(source)
    body = driver.method_lines(source, "kotlin_raw_line_template_operands")
    helper = next(i for i, line in body if line.strip() == "continuationTrace += mark")
    first, values = expected[0]
    fixture["step_after"] = [first[1]]
    expected.insert(1, ([first[0], helper, first[2]], dict(values)))
    return fixture, expected

driver.CASES["raw-line-template-step"] = stepping_fixture
driver.verify(repo, (repo / "tools/Godot.app/Contents/MacOS/Godot").resolve(strict=True),
              Path(sys.argv[1]).resolve(), "raw-line-template-step")
