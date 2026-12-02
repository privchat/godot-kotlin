from importlib.util import module_from_spec, spec_from_file_location
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
log = Path(sys.argv[2]).resolve()
spec = spec_from_file_location("authored", repo / "parity/debugger_authored_conditions.py")
module = module_from_spec(spec)
spec.loader.exec_module(module)


def step_fixture(source):
    fixture, expected = module.split_parameterized_references(source)
    body = module.method_lines(source, "kotlin_split_parameterized_references")
    after_reference = next(line for line, text in body if "if (nested(emptyList()))" in text)
    fixture["step_after"] = [fixture["anchors"][0]]
    expected.insert(1, ([module.STORE, after_reference, "kotlin_split_parameterized_references"],
                        {"continuationTrace": "", "observed": 1}))
    return fixture, expected


module.CASES["step-parameterized-references"] = step_fixture
sys.argv[1:] = ["--case", "step-parameterized-references", "--log", str(log)]
module.main()
