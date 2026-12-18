"""Validate the six different behaviours and their portable, in-range controls."""
from pathlib import Path
import json
import sys

if not __debug__:
    raise SystemExit("Verification requires assertions")

HERE = Path(__file__).resolve().parent
LANGS = ("kotlin", "csharp")


def verify(out):
    rejection = json.loads((HERE.parent / "shared_scene_diagnostics.json").read_text())["null_semantics_probe/kotlin"]

    def read(name, code, lang="kotlin", guard=False):
        text = (out / (name + ".log")).read_text()
        assert text.strip().endswith(f"[exit {code}]"), name
        assert "leaked" not in text and "still in use" not in text, name
        lines = text.splitlines()
        errors = [s for s in lines if s.startswith(("SCRIPT ERROR:", "USER ERROR:", "ERROR:"))]
        assert errors == (rejection if lang == "kotlin" and not guard else []), (name, errors)
        if lang == "kotlin":
            count = 0 if guard else 3
            assert {f"instance_create={count}", f"instance_free={count}", "instances_alive=0"} <= set(text.split()), name
        return [s for s in lines if s.startswith(("TRANSFER_", "PREFLIGHT_"))]

    def check_guard(name, failures):
        actual = read(name + ".guard", int(bool(failures)), guard=True)
        assert actual == ["PREFLIGHT_FAIL " + item for item in failures] + [
            f"PREFLIGHT_RESULT nodes=2 failures={len(failures)}"], actual

    def check_scene(name, lang, invalid):
        slots = "24 true false" if lang == "csharp" and name.endswith(".read") else "0 true true"
        numbers, strict = "7 2", "strict=37 strictSquad=Beta"
        if invalid:
            if lang == "kotlin":
                numbers, strict = "0 1", "strict= strictSquad="
            else:
                numbers, strict = "0 -1", "strict=37+- strictSquad=Beta+-"
        calls = "string=null node=<null>" if lang == "kotlin" else "string=text: node=node"
        assert read(name, 0, lang) == [
            "TRANSFER_SLOTS 4 " + slots,
            f"TRANSFER_VALUES {numbers} looks=37+-+37 squad=Alpha+-+Beta+Alpha {strict}",
            f"TRANSFER_CALL {calls} recovered=node", "TRANSFER_RESULT failures=0"], name

    for source in LANGS:
        for case in ("normal", "edge"):
            name = source + "-" + case
            invalid = name == "csharp-edge"
            check_scene(name + ".write", source, invalid)
            check_guard(name + "-kotlin", ["Slots.strictLooks[1] null", "Slots.strictSquad[1] null",
                                          "Stats.stance enum"] if invalid else [])
            for target in LANGS:
                check_scene(name + "-" + target + ".read", target, invalid)
                original = (out / (name + ".tscn")).read_text()
                migrated = (out / (name + "-" + target + ".tscn")).read_text()
                for stem, managed in (("null_slot_store.kt", "NullSlotStore.cs"),
                                      ("export_scalar_store.kt", "ExportScalarStore.cs")):
                    names = {"kotlin": stem, "csharp": managed}
                    original = original.replace("res://scripts/" + names[source], "res://scripts/" + names[target])
                assert original == migrated, name
    for name in ("min", "max", "under", "over", "missing"):
        failures = {"under": ["Stats.lives int32"], "over": ["Stats.lives int32"],
                    "missing": ["Stats.lives missing_override"]}
        check_guard(name, failures.get(name, []))
    print("Verified 4 saves, 8 fresh loads and 9 preflights including unsafe C# overrides")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
