"""Validate actual inherited-scene serialization and the effects of later parent edits."""
from pathlib import Path
import shutil

from csharp_reference import run

DERIVED = '''[gd_scene load_steps=2 format=3]
[ext_resource type="PackedScene" path="res://base.tscn" id="1"]

[node name="Derived" instance=ExtResource("1")]
lives = 27
stance = 0
speed = 41

[node name="Unit" parent="." instance=ExtResource("1")]
lives = 27
stance = 0
speed = 42
'''


def parent(project, revision):
    lives, stance = (12, 2) if revision == 1 else (19, 0)
    node = (project / "scalars.tscn").read_text().split('[node name="Child"')[0]
    (project / "base.tscn").write_text(node + f"lives = {lives}\nstance = {stance}\n")


def prepare(project):
    parent(project, 1)
    (project / "derived.tscn").write_text(DERIVED)
    for file in ("inherited.gd", "inherited_reload.gd"):
        shutil.copy2(Path(__file__).with_name(file), project / "addons/scalars")


def reload_saved(project, logs, name, engine, env):
    saved = project / "derived.tscn"
    shutil.copy2(saved, logs / f"{name}-saved.tscn")
    lines = saved.read_text().splitlines()
    if any(s.startswith(("lives = ", "stance = ")) for s in lines):
        raise SystemExit("Reverted values still pin a local override")
    if [s for s in lines if s.startswith("speed = ")] != ["speed = 41", "speed = 42"]:
        raise SystemExit("Unrelated speed overrides lost")
    for revision in (1, 2):
        parent(project, revision)
        shutil.copy2(project / "base.tscn", logs / f"{name}-base{revision}.tscn")
        cmd = [engine, "--headless", "--path", project, "--script", "res://addons/scalars/inherited_reload.gd", "--quit-after", "240"]
        code, output, _ = run(cmd, logs / f"{name}-reload{revision}.log",
                              env=dict(env, PARENT_REVISION=str(revision)), timeout=30)
        if code or "ERROR:" in output or "INHERIT_RESULT passed=true" not in output or output.count("INHERIT ") != 6:
            raise SystemExit(f"{name} failed on parent revision {revision}")
