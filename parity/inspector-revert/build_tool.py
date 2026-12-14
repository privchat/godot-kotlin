"""Compile the actual scalar reference fixture with @Tool, using separate Gradle outputs."""
import argparse
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
import dev

parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
hooks = parser.add_mutually_exclusive_group()
hooks.add_argument("--composite", action="store_true", help="Overlapping flag sets and duplicate values")
hooks.add_argument("--flags", action="store_true", help="Predicate-only for generated Error and LoaderFlags")
hooks.add_argument("--nodes", action="store_true", help="Include per-instance Node2D references alongside resources")
hooks.add_argument("--refs", action="store_true", help="Predicate-only for nullable resources")
hooks.add_argument("--math", action="store_true", help="Predicate-only for math properties")
hooks.add_argument("--scalars", action="store_true", help="Predicate-only for all exported scalars")
hooks.add_argument("--single", choices=("getter", "predicate"))
hooks.add_argument("--custom", action="store_true", help="Include an explicit Inspector revert for lives")
args = parser.parse_args()
out = args.output.resolve()
src = out / "source"
src.mkdir(parents=True, exist_ok=True)
file = "export_scalar_store.kt"
text = (root / "binding/src/scripts/kotlin" / file).read_text()
assert text.count("class ExportScalarStore :") == 1
text = text.replace("import godot.scripting.Export", "import godot.scripting.Tool\nimport godot.scripting.Export")
if args.composite:
    text = text.replace("import godot.scripting.Export", "import godot.api.Control\nimport godot.api.PropertyUsageFlags\nimport godot.scripting.Export")
    text = text.replace("    fun kotlin_state", """    @Export var directionMode: Control.LayoutDirection = Control.LayoutDirection.APPLICATION_LOCALE
    fun kotlin_directionMode(): Long = directionMode.value

    @Export(exactInt64Inspector = true) var layoutBits: Control.SizeFlags = Control.SizeFlags.EXPAND_FILL
    @Export(exactInt64Inspector = true) var usageBits: PropertyUsageFlags = PropertyUsageFlags.DEFAULT

    fun kotlin_layoutBits(): Long = layoutBits.value
    fun kotlin_usageBits(): Long = usageBits.value
    fun _property_can_revert(property: StringName): Boolean = property.text in setOf("directionMode", "layoutBits", "usageBits")

    fun kotlin_state""")
if args.flags:
    text = text.replace("import godot.scripting.Export", "import godot.api.GodotError\nimport godot.api.ImageFormatLoader\nimport godot.scripting.Export")
    text = text.replace("    fun kotlin_state", """    @Export var loadError: GodotError = GodotError.ERR_BUSY
    @Export(exactInt64Inspector = true) var imageFlags: ImageFormatLoader.LoaderFlags = ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR

    fun kotlin_loadError(): Long = loadError.value
    fun kotlin_imageFlags(): Long = imageFlags.value
    fun _property_can_revert(property: StringName): Boolean = property.text in setOf("loadError", "imageFlags")

    fun kotlin_state""")
if args.refs or args.nodes:
    text = text.replace("import godot.scripting.Export", "import godot.api.Texture2D\nimport godot.api.LabelSettings\nimport godot.scripting.Export")
    text = text.replace("    fun kotlin_state", """    @Export var icon: Texture2D? = null
    @Export var settings: LabelSettings? = null

    fun kotlin_icon(): String = icon?.let { "${it.getWidth()}x${it.getHeight()}" } ?: "none"
    fun kotlin_settings(): String = settings?.let { it.fontSize.toString() } ?: "none"
    fun _property_can_revert(property: StringName): Boolean = property.text in setOf("icon", "settings")

    fun kotlin_state""")
if args.nodes:
    text = text.replace('setOf("icon", "settings")', 'setOf("icon", "settings", "body")')
    text = text.replace("    fun kotlin_icon", """    @Export var body: Node2D? = null
    fun kotlin_body(): String = body?.name ?: "none"

    fun kotlin_icon""")
if args.math:
    import math_fields
    text = math_fields.kotlin(text)
if args.scalars:
    text = text.replace("    fun kotlin_state", """    fun _property_can_revert(property: StringName): Boolean =
        property.text in setOf("label", "count", "ratio", "armed", "lives", "pace", "tag", "speed", "stance")

    fun kotlin_state""")
if args.custom or args.single:
    text = text.replace("    fun kotlin_state", """    fun _property_can_revert(property: StringName): Boolean = property.text == "lives"

    fun _property_get_revert(property: StringName): Any? = if (property.text == "lives") 17L else null

    fun kotlin_state""")
if args.single:
    omit = "get" if args.single == "predicate" else "can"
    text = "".join(line for line in text.splitlines(keepends=True) if f"fun _property_{omit}_revert" not in line)
(src / file).write_text(text.replace("class ExportScalarStore :", "@Tool\nclass ExportScalarStore :"))
subprocess.run([str(dev.BINDING / "gradlew"), "-p", str(dev.BINDING), "--console=plain",
                f"-Pgodot.project={out / 'fixture'}", f"-Pgodot.scripts={src}", f"-Pgodot.buildDir={out / 'build'}",
                "deployDebugMacos"], env=dev.java_env(), check=True, timeout=1800)
assert (src / file).read_bytes() == (out / "fixture/scripts" / file).read_bytes()
print("TOOL_BUILD", dev.digest(out / "fixture/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"))
