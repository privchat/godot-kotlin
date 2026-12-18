"""Run the production value types without AppKit, LaunchServices or a GUI child."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from preflight import KEY, MARKERS

CHECKS = """
let point = CGPoint(x: 20, y: 30)
let baseline = DesktopTrace(pointer: point, front: 45)!
precondition(DesktopTrace(pointer: nil, front: 45) == nil)
precondition(DesktopTrace(pointer: point, front: nil) == nil)
precondition(DesktopTrace(pointer: point, front: 0) == nil)
precondition(DesktopTrace(pointer: CGPoint(x: CGFloat.nan, y: 0), front: 45) == nil)
precondition(DesktopTrace(pointer: CGPoint(x: 0, y: CGFloat.infinity), front: 45) == nil)
var still = baseline
still.sample(pointer: point, front: 45)
precondition(!still.pointerChanged && !still.frontChanged)
var moved = baseline
moved.sample(pointer: CGPoint(x: 0, y: 0), front: 45)
moved.sample(pointer: point, front: 45)
precondition(moved.pointerChanged && !moved.frontChanged)
var switched = baseline
switched.sample(pointer: point, front: 46)
switched.sample(pointer: point, front: 45)
precondition(!switched.pointerChanged && switched.frontChanged)
var unknown = baseline
unknown.sample(pointer: nil, front: nil)
unknown.sample(pointer: point, front: 45)
precondition(unknown.pointerChanged && unknown.frontChanged)
var one = BundleTrace()
one.sample([])
one.sample([42])
one.sample([42])
one.sample([])
precondition(!one.ambiguous && one.pid == 42)
one.sample([43])
one.sample([42])
precondition(one.ambiguous && one.pid == 42)
var multiple = BundleTrace()
multiple.sample([42, 43])
multiple.sample([42])
precondition(multiple.ambiguous && multiple.pid == nil)
precondition(still.unchanged && !moved.unchanged && !switched.unchanged && !unknown.unchanged)
var delayed = BundleTrace()
delayed.sample([456])
precondition(!delayed.confirmed)
delayed.readReceipt("45\\n")
precondition(delayed.ambiguous && !delayed.confirmed)
var partial = BundleTrace()
partial.sample([45])
partial.readReceipt("45")
precondition(!partial.confirmed)
partial.readReceipt("456\\n")
precondition(partial.ambiguous && !partial.confirmed)
var firstReceipt = BundleTrace()
firstReceipt.readReceipt("456\\n")
precondition(!firstReceipt.confirmed)
firstReceipt.sample([])
firstReceipt.sample([456])
precondition(firstReceipt.confirmed)
firstReceipt.sample([456, 457])
precondition(firstReceipt.ambiguous && !firstReceipt.confirmed)
var firstRegistration = BundleTrace()
firstRegistration.sample([456])
firstRegistration.readReceipt("456\\n")
firstRegistration.readReceipt("456\\n")
precondition(firstRegistration.confirmed)
firstRegistration.readReceipt("457\\n")
precondition(!firstRegistration.confirmed && firstRegistration.ambiguous)
for invalid in ["0\\n", "-1\\n", " 1\\n", "0456\\n", "456\\n456\\n", "9999999999999999\\n"] {
    var bad = BundleTrace()
    bad.sample([456])
    bad.readReceipt(invalid)
    precondition(!bad.confirmed && bad.ambiguous)
}
print("PASS desktop=10 registration=3 ownership=10")
"""


def main(watcher):
    source = Path(__file__).with_name("watch.swift").read_text()
    types = source[source.index("struct DesktopTrace"):source.index("guard let initialTrace")]
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        cases = root / "cases.swift"
        cases.write_text("import Foundation\nimport CoreGraphics\n" + types + CHECKS)
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", root / "cache", cases, "-o", root / "cases"],
                       check=True, timeout=120)
        subprocess.run([root / "cases"], check=True, timeout=10)
        # Non-executable fixture, never pass an actual application to this branch.
        fixture = root / "markers"
        fixture.write_text("\n".join(MARKERS))
        env = dict(os.environ, **{KEY: "1"})
        env.pop("GODOT_KOTLIN_PREFLIGHT_ONLY", None)
        env.pop("GODOT_KOTLIN_DEDICATED_DESKTOP", None)
        for value in (None, "0", "true"):
            if value is not None:
                env["GODOT_KOTLIN_DEDICATED_DESKTOP"] = value
            p = subprocess.run([watcher, "1", fixture, "--headless"], env=env, capture_output=True, text=True, timeout=10)
            if p.returncode != 78 or p.stdout.strip() != "PASSIVE_REFUSED dedicated_desktop_required child_started=false":
                raise ValueError((value, p.returncode, p.stdout))
            print(value, p.returncode, p.stdout.strip())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
