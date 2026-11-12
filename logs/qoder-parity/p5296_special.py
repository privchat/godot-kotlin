"""P5-296 lightweight special: only the Boolean row-map Inspector generator cases.

Runs the same assertions dev.py's verify-generator runs, on the same run_generator, without the other 230 cases.
Usage: python3 p5296_special.py <repo-root> [before|after]
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))
import dev  # noqa: E402

PHASE = sys.argv[2] if len(sys.argv) > 2 else "after"
NAMES = {
    "nested-string-row-map-inspector-shape",
    "nested-boolean-row-map-inspector-read-only",
    "nested-int-key-boolean-row-map-inspector-read-only",
    "nested-boolean-row-map-inspector-wrong-cell",
    "nested-boolean-row-map-inspector-wrong-key",
}
failures = []


def check(condition, detail):
    print(("P5296_OK   " if condition else "P5296_FAIL ") + detail)
    if not condition:
        failures.append(detail)


kept = dev.generator_sources_digests()
for spec in dev.CASE_REFUSALS:
    if spec[0] not in NAMES:
        continue
    case, body, phrase = spec[0], spec[1], spec[2]
    path = dev.SCRIPT_SOURCES / ("tmp_" + case.replace("-", "_") + ".kt")
    path.write_text(dev.CASE_HEADER + body)
    try:
        code, output = dev.run_generator(case + "-" + PHASE)
        reported = re.search(r"(?:" + re.escape(path.name) + r"):(\d+):[^\n]*" + re.escape(phrase), output, re.M)
        check(code != 0 and reported is not None,
              "%s refused at %s (exit %d)" % (case, reported.group(0) if reported else "<no match>", code))
        check(dev.generator_sources_digests() == kept, "%s left the deployed artifacts unchanged" % case)
    finally:
        path.unlink()

accepted = dev.CASE_ACCEPTED_BOOLEAN_ROW_MAP_INSPECTOR
case, expected = accepted[0], accepted[-1]
paths = [dev.SCRIPT_SOURCES / name for name, _ in accepted[1]]
for path, (_, text) in zip(paths, accepted[1]):
    path.write_text(dev.CASE_HEADER + text)
try:
    code, output = dev.run_generator(case + "-" + PHASE)
    summary = re.search(r"generateScriptTables: .*", output)
    check(code == 0 and expected in output,
          "%s exit %d carrying %r (saw %r)" % (case, code, expected, summary.group(0) if summary else None))
finally:
    for path in paths:
        path.unlink()

print("P5296_SPECIAL phase=%s failures=%d" % (PHASE, len(failures)))
sys.exit(1 if failures else 0)