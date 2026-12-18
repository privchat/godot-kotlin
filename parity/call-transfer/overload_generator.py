"""Exercise same-class and inherited overload diagnostics and restore the normal tables."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import dev

dev.LOGS = Path(sys.argv[1]).resolve()
dev.LOGS.mkdir(parents=True)
before = dev.generator_sources_digests()
cases = {"overload-same-arity", "chain-overload-windows-overlap", "overload-windows-overlap"}
try:
    for name, body, phrase, *rest in dev.CASE_REFUSALS:
        if name not in cases:
            continue
        created = {}
        try:
            for filename, source in [("tmp_" + name.replace("-", "_") + ".kt", body), *(rest[0] if rest else [])]:
                path = dev.SCRIPT_SOURCES / filename
                with path.open("x") as stream:
                    stream.write(dev.CASE_HEADER + source)
                created[path] = dev.CASE_HEADER + source
            code, output = dev.run_generator(name)
            rows = [s for s in output.splitlines() if phrase in s and any(p.name + ":" in s for p in created)]
            if not code or not any(" vs " in s and "Use distinct Godot method names" in s for s in rows):
                raise RuntimeError(name)
            print(name, code, rows[0])
            cases.remove(name)
        finally:
            for path, contents in created.items():
                if path.read_text() == contents:
                    path.unlink()
    assert not cases
finally:
    code, _ = dev.run_generator("normal")
    if code or dev.generator_sources_digests() != before:
        raise RuntimeError("normal generation or deployed artifact check failed")
    print("normal generation passed, deployed artifacts unchanged")
