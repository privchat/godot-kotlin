"""Guard the full local acceptance plan while splitting it across Actions runners."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

import ci


class CISuites(unittest.TestCase):
    def test_shards_cover_local_headless_checks(self):
        module = ast.parse((ci.ROOT / "dev.py").read_text())
        main = next(n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        suites = [n.test.values[-1].comparators[0].elts[-1].value for n in main.body
                  if isinstance(n, ast.If) and "args.check_suite in" in ast.unparse(n.test)]
        self.assertEqual(suites, ["runtime", "editor", "recovery", "compiler", "context", "navigation", "submodules", "integration", "debugger", "expressions"])
        workflow = (ci.ROOT / ".github/workflows/ci.yml").read_text()
        matrix = workflow.split("suite: [", 1)[1].split("]", 1)[0].split(", ")
        self.assertCountEqual(matrix, suites + ["exports"])
        shared = dict(headless=True, mono_archive=Path("mono"), analysis_api_dir=Path("analysis"))
        local = ci.plan(SimpleNamespace(**shared, suite=None))
        exports = ci.plan(SimpleNamespace(**shared, suite="exports"))
        self.assertEqual(exports[-2][-1], "--analysis-suite")
        self.assertEqual([s[:-1] if s[-1] == "--analysis-suite" else s for s in exports], [s for s in local if s != ["dev.py", "check", "--headless"]])
        self.assertEqual(len(exports), 9)
        for suite in suites:
            args = SimpleNamespace(headless=True, mono_archive=None, analysis_api_dir=None, suite=suite)
            self.assertEqual(ci.plan(args), [local[0], ["dev.py", "check", "--headless", "--check-suite", suite]])
