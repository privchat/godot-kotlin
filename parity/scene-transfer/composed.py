"""Compose two independently overridden instances of the same inherited scene."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def exercise(out, preflight, load_scene):
    fields = json.loads((HERE / "rules.json").read_text())
    rules = out / "branches.json"
    rules.write_text(json.dumps({f"{side}/{key}": rule for side in ("Left", "Right")
                                 for key, rule in fields.items()}, indent=2))
    for source in ("kotlin", "csharp"):
        for target in ("kotlin", "csharp"):
            stem = f"{source}-normal-{target}"
            derived = out / f"{stem}-derived.tscn"
            derived.write_text(f'''[gd_scene format=3]

[ext_resource type="PackedScene" path="{stem}.tscn" id="1"]

[node name="Derived" instance=ExtResource("1")]

[node name="Stats" parent="." index="0"]
lives = 13
''')
            path = out / f"{stem}-branches.tscn"
            text = f'''[gd_scene format=3]

[ext_resource type="PackedScene" path="{derived.name}" id="1"]

[node name="World" type="Node2D"]

[node name="Left" parent="." instance=ExtResource("1")]

[node name="Right" parent="." instance=ExtResource("1")]

[node name="Stats" parent="Right" index="0"]
lives = 21
stance = 0

[editable path="Right"]
'''
            path.write_text(text)
            if target == "kotlin":
                preflight(path, rules)
                for case, bad in (
                    ("placeholder", text.replace('[editable path="Right"]', '[node name="Deferred" parent="." instance_placeholder="res://later.tscn"]')),
                    ("overflow", text.replace("21", "2147483648")),
                    ("enum", text.replace("stance = 0", "stance = -1")),
                    ("slot", text.replace('[editable', '[node name="Slots" parent="Right" index="1"]\nstrictLooks = [null]\n\n[editable')),
                    ("base", text.replace(derived.name, f"{stem}-invalid.tscn")),
                ):
                    if case == "base":
                        (out / f"{stem}-invalid.tscn").write_text(derived.read_text().replace("13", "2147483648"))
                    invalid = out / f"{stem}-{case}.tscn"
                    invalid.write_text(bad)
                    preflight(invalid, rules)
            load_scene(target, path)


def verify_composed(out):
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    for source in ("kotlin", "csharp"):
        for case in ("normal", "edge"):
            lines = (out / f"{source}-{case}.write.log").read_text().splitlines()
            assert [s for s in lines if s.startswith("INT32_")] == ["INT32_GUARD limits=2 refused=9 recovered=7"]
        for target in ("kotlin", "csharp"):
            stem = f"{source}-normal-{target}"
            log = (out / f"{stem}-branches.branches.log").read_text()
            assert "ERROR:" not in log and "leaked" not in log and log.strip().endswith("[exit 0]"), stem
            assert [s for s in log.splitlines() if s.startswith("COMPOSED")] == [
                "COMPOSED Left lives=13 stance=2 refs=true alias=true strict=37 strictSquad=Beta",
                "COMPOSED Right lives=21 stance=0 refs=true alias=true strict=37 strictSquad=Beta",
                "COMPOSED released=true"], stem
            if target == "kotlin":
                assert {"instance_create=4", "instance_free=4", "instances_alive=0"} <= set(log.split())
        cases = {"branches": [], "placeholder": ["Deferred unresolved_placeholder"], "overflow": ["Right/Stats.lives int32"], "enum": ["Right/Stats.stance enum"],
                 "slot": ["Right/Slots.strictLooks[0] null"], "base": ["Left/Stats.lives int32", "Right/Stats.lives int32"]}
        for case, errors in cases.items():
            log = (out / f"{source}-normal-kotlin-{case}.guard.log").read_text()
            assert "ERROR:" not in log and "leaked" not in log and log.strip().endswith(f"[exit {int(bool(errors))}]")
            assert {"instance_create=0", "instance_free=0", "instances_alive=0"} <= set(log.split())
            assert [s for s in log.splitlines() if s.startswith("PREFLIGHT")] == [
                *("PREFLIGHT_FAIL " + e for e in errors), f"PREFLIGHT_RESULT nodes=4 failures={len(errors)}"]
    print("Verified 4 source guards, 4 composed loads and 12 nested/inherited preflights")


if __name__ == "__main__":
    import sys
    verify_composed(Path(sys.argv[1]))
