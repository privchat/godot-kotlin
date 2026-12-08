package test.project

import godot.api.EditorSceneFormatImporter
import godot.api.PropertyHint
import godot.api.owner
import godot.api.setMeta
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValue
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.SceneImportOptions
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3
import godot.scripting.Vector3i
import godot.scripting.Rect2i
import godot.scripting.Color

@Tool
class KotlinSceneFormatOptions : EditorSceneFormatImporter() {
    private val mode = "r156/layout"
    private val label = "r156/label"
    private var visible = 0L
    private var hidden = 0L
    private var calls = 0L

    fun _get_extensions(): List<String> = listOf("r156scene")

    fun _get_import_options(path: String): EditorImportSchema {
        if (path.isNotEmpty() && !path.endsWith(".r156scene")) return EditorImportSchema(emptyList())
        val layout = EditorImportSchema.Option(mode, EditorImportValue.Integer(0), PropertyHint.ENUM, "Basic,Wide")
        val name = EditorImportSchema.Option(label, EditorImportValue.Name(StringName("装配")))
        val math = listOf(
            EditorImportSchema.Option("r156/offset", EditorImportValue.Vector2(Vector2(0.25, -0.5))),
            EditorImportSchema.Option("r156/extent", EditorImportValue.Vector2i(Vector2i(2, 3))),
            EditorImportSchema.Option("r156/direction", EditorImportValue.Vector3(Vector3(-1.0, 0.5, 0.25))),
            EditorImportSchema.Option("r156/anchor", EditorImportValue.Vector3i(Vector3i(Int.MIN_VALUE, 0, Int.MAX_VALUE))),
            EditorImportSchema.Option("r156/region", EditorImportValue.Rect2i(Rect2i(Vector2i(1, 2), Vector2i(3, 4)))),
            EditorImportSchema.Option("r156/tint", EditorImportValue.Color(Color(1.0, 0.0, 0.0, 1.0))),
        )
        return EditorImportSchema(when {
            path.endsWith("duplicate.r156scene") -> listOf(layout, name, layout)
            path.endsWith("wide_flags.r156scene") -> listOf(layout, name.copy(usage = 2_147_483_648L))
            path.endsWith("overflow.r156scene") -> listOf(layout, name,
                EditorImportSchema.Option("r156/offset", EditorImportValue.Vector2(Vector2(Double.MAX_VALUE, 0.0))))
            else -> listOf(layout, name) + math
        })
    }

    fun _get_option_visibility(path: String, forAnimation: Boolean, option: String): Boolean? {
        if (!path.endsWith(".r156scene") || forAnimation || option != label) return null
        return if (path.endsWith("hidden.r156scene")) {
            hidden++
            false
        } else {
            visible++
            true
        }
    }

    fun _import_scene(path: String, flags: Long, options: SceneImportOptions): Node {
        calls++
        val root = Godot.instantiate("Node3D")
        val layout = options.long(mode)
        val name = options.string(label)
        root.name = when {
            layout == null && name == null -> "NoOptions"
            layout == 0L -> "BasicScene"
            layout == 1L -> "WideScene"
            else -> "IncompleteScene"
        }
        if (name != null) {
            val child = Godot.instantiate("Node3D")
            child.name = name
            root.addChild(child)
            child.owner = root
        }
        val math = mapOf(
            "offset" to options.vector2("r156/offset"),
            "extent" to options.vector2i("r156/extent"),
            "direction" to options.vector3("r156/direction"),
            "anchor" to options.vector3i("r156/anchor"),
            "region" to options.rect2i("r156/region"),
            "tint" to options.color("r156/tint"),
        )
        for ((key, value) in math) {
            if (value != null) root.setMeta(StringName(key), value)
        }
        return root
    }

    fun visible_count(): Long = visible
    fun hidden_count(): Long = hidden
    fun import_calls(): Long = calls
}
