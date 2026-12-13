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


def enable_tools(projects, out, logs):
    fixture = out / "fixture"
    library = "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
    shutil.copyfile(fixture / library, projects["kotlin"] / library)
    kotlin = projects["kotlin"] / "scripts/export_scalar_store.kt"
    shutil.copyfile(fixture / "scripts" / kotlin.name, kotlin)
    managed = projects["csharp"] / "scripts/ExportScalarStore.cs"
    managed.write_text(managed.read_text().replace("public partial class ExportScalarStore", "[Tool]\npublic partial class ExportScalarStore"))
    predicate = "fun _property_can_revert" in kotlin.read_text()
    getter = "fun _property_get_revert" in kotlin.read_text()
    hooks = []
    scalars = predicate and "property.text in setOf(" in kotlin.read_text()
    if scalars:
        hooks.append('public override bool _PropertyCanRevert(StringName property) => property.ToString() is '
                     '"label" or "count" or "ratio" or "armed" or "lives" or "pace" or "tag" or "speed" or "stance";')
    elif predicate:
        hooks.append('public override bool _PropertyCanRevert(StringName property) => property == "lives";')
    if getter:
        hooks.append('public override Variant _PropertyGetRevert(StringName property) => property == "lives" ? 17 : default(Variant);')
    if hooks:
        methods = "".join(f"    {method}\n" for method in hooks)
        managed.write_text(managed.read_text().replace("    public string kotlin_state", methods + "\n    public string kotlin_state"))
    for path in (managed, kotlin):
        shutil.copyfile(path, logs / path.name)
    if scalars:
        return "scalars"
    return "both" if predicate and getter else "getter" if getter else "predicate" if predicate else "none"


def prepare(project, tool, custom):
    parent(project, 1)
    scene = DERIVED
    if custom == "scalars":
        scene = scene.replace("stance = 0", "stance = 2", 1).replace("speed = 41", """speed = 41
count = 4294967296
ratio = 2.5
pace = 4.25
armed = true
label = "edited"
tag = &"changed"
""".rstrip())
        plugin = project / "addons/scalars"
        for file in ("scalars.gd", "scalars_reload.gd"):
            shutil.copyfile(Path(__file__).with_name(file), plugin / file)
        cfg = plugin / "plugin.cfg"
        cfg.write_text(cfg.read_text().replace("inherited.gd", "scalars.gd"))
    (project / "derived.tscn").write_text(scene)
    for file in ("inherited.gd", "inherited_reload.gd"):
        source = Path(__file__).with_name(file).read_text()
        (project / "addons/scalars" / file).write_text(source.replace("@IS_TOOL@", str(tool).lower()).replace("@HOOKS@", custom))


def reload_saved(project, logs, name, engine, env, custom):
    saved = project / "derived.tscn"
    shutil.copy2(saved, logs / f"{name}-saved.tscn")
    lines = saved.read_text().splitlines()
    overrides = [s for s in lines if s.startswith(("lives = ", "stance = "))]
    expected = {"both": ["lives = 17"] * 2, "predicate": ["lives = 0"] * 2}
    if custom == "scalars":
        expected[custom] = ["lives = 0", "stance = 0", "lives = 27", "stance = 0"]
    if overrides != expected.get(custom, []):
        raise SystemExit("Reverted values still pin a local override")
    if [s for s in lines if s.startswith("speed = ")] != ["speed = 0" if custom == "scalars" else "speed = 41", "speed = 42"]:
        raise SystemExit("Unrelated speed overrides lost")
    for revision in (1, 2):
        parent(project, revision)
        shutil.copy2(project / "base.tscn", logs / f"{name}-base{revision}.tscn")
        reload_file = "scalars_reload.gd" if custom == "scalars" else "inherited_reload.gd"
        cmd = [engine, "--headless", "--path", project, "--script", f"res://addons/scalars/{reload_file}", "--quit-after", "240"]
        code, output, _ = run(cmd, logs / f"{name}-reload{revision}.log",
                              env=dict(env, PARENT_REVISION=str(revision)), timeout=30)
        if code or "ERROR:" in output or "INHERIT_RESULT passed=true" not in output or output.count("INHERIT ") != (9 if custom == "scalars" else 6):
            raise SystemExit(f"{name} failed on parent revision {revision}")
