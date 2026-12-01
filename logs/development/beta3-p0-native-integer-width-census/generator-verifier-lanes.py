import inspect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import dev

source = inspect.getsource(dev.verify_generator)
negatives_start = source.index('    for spec in CASE_REFUSALS:')
positives_start = source.index('    # …and the positive controls')
lane = sys.argv[1]
namespace = dict(vars(dev))
if lane == 'positive':
    exec(source[:negatives_start] + source[positives_start:], namespace)
else:
    namespace['failures'] = {}
    if lane == 'retry':
        requested = set(sys.argv[2:])
        namespace['CASE_REFUSALS'] = [spec for spec in dev.CASE_REFUSALS if spec[0] in requested]
        assert len(namespace['CASE_REFUSALS']) == len(requested)
    else:
        index = int(lane)
        namespace['CASE_REFUSALS'] = dev.CASE_REFUSALS[index::3]
    snippet = source[:positives_start]
    marker = '        finally:\n            for path in paths:\n                path.unlink()\n'
    assert snippet.count(marker) == 1
    snippet = snippet.replace(marker, '        except RuntimeError as error:\n'
                             '            failures[case] = str(error)\n'
                             '            print(f"FAILED {case}: {error}")\n' + marker)
    snippet += '''
    (LOGS / "generator-lane.json").write_text(json.dumps({
        "expected": [spec[0] for spec in CASE_REFUSALS], "passed": evidence, "failures": failures,
    }, indent=2) + "\\n")
    print(f"GENERATOR_LANE checked={len(CASE_REFUSALS)} passed={len(evidence)} failures={len(failures)}")
    if failures:
        raise SystemExit(1)
'''
    exec(snippet, namespace)
namespace['verify_generator']()
