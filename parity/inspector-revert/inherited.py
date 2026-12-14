"""Validate actual inherited-scene serialization and the effects of later parent edits."""
from pathlib import Path
import shutil

import math_fields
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


def parent(project, revision, custom):
    lives, stance = (12, 2) if revision == 1 else (19, 0)
    node = (project / "scalars.tscn").read_text().split('[node name="Child"')[0]
    if custom in ("refs", "nodes", "nested", "unique", "selective", "file_drop"):
        width, size = (32, 21) if revision == 1 else (48, 27)
        resources = f"""[sub_resource type="PlaceholderTexture2D" id="texture"]
size = Vector2({width}, 16)

[sub_resource type="LabelSettings" id="style"]
font_size = {size}

"""
        if custom in ("unique", "selective", "file_drop"):
            resources = f"""[sub_resource type="Gradient" id="ramp"]

[sub_resource type="GradientTexture2D" id="texture"]
gradient = SubResource("ramp")
width = {width}
height = 16

[sub_resource type="LabelSettings" id="style"]
font_size = {size}

"""
        if custom == "file_drop":
            color = "1, 0, 0" if revision == 1 else "0, 1, 0"
            (project / "wrong.tres").write_text('[gd_resource type="LabelSettings" format=3]\n[resource]\n')
            (project / "icon.tres").write_text(
                '[gd_resource type="GradientTexture2D" load_steps=2 format=3]\n'
                '[sub_resource type="Gradient" id="ramp"]\n'
                f'colors = PackedColorArray({color}, 1, 1, 1, 1, 1)\n'
                '[resource]\ngradient = SubResource("ramp")\nwidth = 64\nheight = 16\n')
        if custom == "selective":
            color = "0, 0, 0" if revision == 1 else "0, 1, 0"
            (project / "ramp.tres").write_text(
                '[gd_resource type="Gradient" format=3]\n[resource]\n'
                f'colors = PackedColorArray({color}, 1, 1, 1, 1, 1)\n')
            resources = resources.replace('[sub_resource type="Gradient" id="ramp"]',
                                          '[ext_resource type="Gradient" path="res://ramp.tres" id="ramp"]')
            resources = resources.replace('SubResource("ramp")', 'ExtResource("ramp")')
        node = node.replace("load_steps=2", "load_steps=5" if custom in ("unique", "selective", "file_drop") else "load_steps=4").replace("[node ", resources + "[node ")
        node += 'icon = SubResource("texture")\nsettings = SubResource("style")\n'
    node += f"lives = {lives}\nstance = {stance}\n"
    if custom == "composite":
        node += ("directionMode = 1\nlayoutBits = 3\nusageBits = 6\n" if revision == 1 else
                 "directionMode = 2\nlayoutBits = 8\nusageBits = 16\n")
    if custom == "flags":
        node += "loadError = 44\nimageFlags = 3\n" if revision == 1 else "loadError = 2\nimageFlags = 1\n"
    if custom == "math":
        node += math_fields.parent_fields(revision)
    if custom in ("nodes", "nested"):
        child = "First" if revision == 1 else "Second"
        if custom == "nested":
            child += "/Anchor"
        node = node.replace('type="Node2D"]', 'type="Node2D" node_paths=PackedStringArray("body")]')
        node += f'body = NodePath("{child}")\n'
        for name in ("First", "Second", "Third"):
            node += f'\n[node name="{name}" type="Node2D" parent="."]\n'
            if custom == "nested":
                node += f'[node name="Anchor" type="Node2D" parent="{name}"]\n'
    (project / "base.tscn").write_text(node)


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
    math = scalars and "fun kotlin_delta()" in kotlin.read_text()
    refs = scalars and "fun kotlin_icon()" in kotlin.read_text()
    nodes = refs and "fun kotlin_body()" in kotlin.read_text()
    flags = scalars and "fun kotlin_imageFlags()" in kotlin.read_text()
    composite = scalars and "fun kotlin_layoutBits()" in kotlin.read_text()
    if composite:
        hooks.extend([
            "[Export] public Control.LayoutDirectionEnum directionMode = Control.LayoutDirectionEnum.ApplicationLocale;",
            "public long kotlin_directionMode() => (long)directionMode;",
            "[Export] public Control.SizeFlags layoutBits = Control.SizeFlags.ExpandFill;",
            "[Export] public PropertyUsageFlags usageBits = PropertyUsageFlags.Default;",
            "public long kotlin_layoutBits() => (long)layoutBits;",
            "public long kotlin_usageBits() => (long)usageBits;",
            'public override bool _PropertyCanRevert(StringName property) => property.ToString() is "directionMode" or "layoutBits" or "usageBits";',
        ])
    elif flags:
        hooks.extend([
            "[Export] public Godot.Error loadError = (Godot.Error)44;",
            "[Export] public ImageFormatLoader.LoaderFlags imageFlags = (ImageFormatLoader.LoaderFlags)3;",
            "public long kotlin_loadError() => (long)loadError;",
            "public long kotlin_imageFlags() => (long)imageFlags;",
            'public override bool _PropertyCanRevert(StringName property) => property.ToString() is "loadError" or "imageFlags";',
        ])
    elif refs:
        if nodes:
            hooks.extend(["[Export] public Node2D body;",
                          'public string kotlin_body() => body == null ? "none" : body.Name.ToString();'])
        keys = '"icon" or "settings" or "body"' if nodes else '"icon" or "settings"'
        hooks.extend([
            "[Export] public Texture2D icon;",
            "[Export] public LabelSettings settings;",
            'public string kotlin_icon() => icon == null ? "none" : $"{icon.GetWidth()}x{icon.GetHeight()}";',
            'public string kotlin_settings() => settings == null ? "none" : settings.FontSize.ToString();',
            'public override bool _PropertyCanRevert(StringName property) => property.ToString() is ' + keys + ';',
        ])
    elif math:
        hooks.extend(math_fields.managed())
    elif scalars:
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
    if composite:
        return "composite"
    if flags:
        return "flags"
    if refs:
        return "nodes" if nodes else "refs"
    if scalars:
        return "math" if math else "scalars"
    return "both" if predicate and getter else "getter" if getter else "predicate" if predicate else "none"


def prepare(project, tool, custom):
    parent(project, 1, custom)
    scene = DERIVED
    if custom in ("flags", "composite", "nested", "unique", "selective", "file_drop"):
        plugin = project / "addons/scalars"
        if custom in ("selective", "file_drop"):
            shutil.copyfile(Path(__file__).with_name("unique.gd"), plugin / "unique.gd")
        for file in (custom + ".gd", custom + "_reload.gd"):
            shutil.copyfile(Path(__file__).with_name(file), plugin / file)
        cfg = plugin / "plugin.cfg"
        cfg.write_text(cfg.read_text().replace("inherited.gd", custom + ".gd"))
    if custom in ("nodes", "nested"):
        scene += ('\n[node name="Pinned" parent="." node_paths=PackedStringArray("body") instance=ExtResource("1")]\n'
                  'body = NodePath("Third")\n')
        if custom == "nested":
            scene = scene.replace('NodePath("Third")', 'NodePath("Third/Anchor")')
    if custom in ("refs", "nodes"):
        plugin = project / "addons/scalars"
        for file in ("refs.gd", "refs_reload.gd"):
            shutil.copyfile(Path(__file__).with_name(file), plugin / file)
        cfg = plugin / "plugin.cfg"
        cfg.write_text(cfg.read_text().replace("inherited.gd", "refs.gd"))
    if custom == "math":
        plugin = project / "addons/scalars"
        for file in ("math.gd", "math_reload.gd", "math_runtime.gd"):
            (plugin / file).write_text(math_fields.driver(Path(__file__).with_name(file).read_text()))
        cfg = plugin / "plugin.cfg"
        cfg.write_text(cfg.read_text().replace("inherited.gd", "math.gd"))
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
    if custom in ("flags", "composite", "nodes", "nested", "unique", "selective", "file_drop", "refs", "math"):
        expected[custom] = ["lives = 27", "stance = 0"] * 2
    if overrides != expected.get(custom, []):
        raise SystemExit("Reverted values still pin a local override")
    if [s for s in lines if s.startswith("speed = ")] != ["speed = 0" if custom == "scalars" else "speed = 41", "speed = 42"]:
        raise SystemExit("Unrelated speed overrides lost")
    if custom == "math":
        cmd = [engine, "--headless", "--path", project, "--script", "res://addons/scalars/math_runtime.gd", "--quit-after", "240"]
        code, output, _ = run(cmd, logs / (name + "-runtime.log"), env=env, timeout=30)
        if code or "ERROR:" in output or "MATH_RUNTIME_RESULT passed=true" not in output or output.count("MATH_RUNTIME ") != len(math_fields.FIELDS):
            raise SystemExit(f"{name} failed runtime validation")
    count = {"file_drop": 2, "selective": 2, "unique": 2, "nested": 3, "composite": 3, "flags": 2, "nodes": 3, "refs": 2, "scalars": 9, "math": len(math_fields.FIELDS)}.get(custom, 6)
    for revision in (1, 2):
        parent(project, revision, custom)
        if custom == "file_drop":
            shutil.copy2(project / "icon.tres", logs / f"{name}-icon{revision}.tres")
        if custom == "selective":
            shutil.copy2(project / "ramp.tres", logs / f"{name}-ramp{revision}.tres")
        shutil.copy2(project / "base.tscn", logs / f"{name}-base{revision}.tscn")
        reload_file = custom + "_reload.gd" if custom in ("math", "scalars", "refs", "flags", "composite", "nested", "unique", "selective", "file_drop") else "inherited_reload.gd"
        if custom == "nodes":
            reload_file = "refs_reload.gd"
        cmd = [engine, "--headless", "--path", project, "--script", f"res://addons/scalars/{reload_file}", "--quit-after", "240"]
        code, output, _ = run(cmd, logs / f"{name}-reload{revision}.log",
                              env=dict(env, PARENT_REVISION=str(revision), INSPECTOR_CASE=custom), timeout=30)
        if code or "ERROR:" in output or "INHERIT_RESULT passed=true" not in output or output.count("INHERIT ") != count:
            raise SystemExit(f"{name} failed on parent revision {revision}")
