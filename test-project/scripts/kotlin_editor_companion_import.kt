package test.project

import godot.api.EditorImportPlugin
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.ResourceSaver
import godot.api.asResource
import godot.scripting.EditorImportOutput
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValue
import godot.scripting.EditorImportValues
import godot.scripting.EditorWorkspaceValue
import godot.scripting.Godot
import godot.scripting.NodePath
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3
import godot.scripting.Vector3i
import godot.scripting.Rect2i
import godot.scripting.Color
import godot.scripting.importCompanion

@Tool
class KotlinEditorCompanionImport : EditorImportPlugin() {
    private val parent = "res://manifest.r153manifest"
    private val child = "res://payload.r153payload"
    private val importer = "parity.companion.import"
    private val caption = StringName("caption")
    private val weight = StringName("weight")
    private var childCalls = 0L
    private var successfulParent = false
    private var rejected = false
    private var nestedCycle = false
    private var rawLimitation = false

    fun _get_importer_name(): String = importer
    fun _get_visible_name(): String = "Companion importer"
    fun _get_recognized_extensions(): List<String> = listOf("r153manifest", "r153payload")
    fun _get_save_extension(): String = "res"
    fun _get_resource_type(): String = "Resource"
    fun _get_preset_count(): Long = 1L
    fun _get_preset_name(preset: Long): String = "Default"
    fun _get_priority(): Double = 1.0
    fun _get_import_order(): Long = 0L
    fun _can_import_threaded(): Boolean = false
    fun _get_import_options(path: String, preset: Long): EditorImportSchema = EditorImportSchema(listOf(
        EditorImportSchema.Option("caption", EditorImportValue.Name(StringName("initial"))),
        EditorImportSchema.Option("weight", EditorImportValue.Decimal(1.0)),
    ) + mathOptions(edited = false).map { (name, value) -> EditorImportSchema.Option(name.text, value) })

    fun _import(
        path: String, savePath: String, options: EditorImportValues,
        platforms: EditorImportOutput, files: EditorImportOutput,
    ): GodotError {
        val body = FileAccess.getFileAsString(path).trim()
        if (path == child) {
            childCalls++
            val name = options.name(caption)?.text ?: return GodotError.ERR_INVALID_DATA
            if (mathOptions(edited = name == "配套").any { (key, value) -> options[key] != value }) {
                return GodotError.ERR_INVALID_DATA
            }
            if (name == "配套") nestedCycle = importCompanion(parent) == GodotError.ERR_CYCLIC_LINK
            return save("$body:$name:${options.decimal(weight)}", savePath)
        }
        if (body == "compose") {
            rawLimitation = runCatching {
                appendImportExternalResource(child, mapOf("caption" to StringName("never")), importer,
                    mapOf("source" to mapOf(StringName("origin") to parent)))
            }.exceptionOrNull()?.message?.contains("no Variant spelling") == true
            val metadataRow = linkedMapOf<StringName, EditorWorkspaceValue>(
                StringName("origin") to EditorWorkspaceValue.Path(NodePath("Root/Payload")),
                StringName("revision") to EditorWorkspaceValue.Integer(9_007_199_254_740_993L),
            )
            val metadata = mapOf(StringName("source") to EditorWorkspaceValue.Table(metadataRow))
            val result = importCompanion(child, mapOf(caption to EditorImportValue.Name(StringName("配套")),
                weight to EditorImportValue.Decimal(2.5)) + mathOptions(edited = true), importer, metadata)
            metadataRow.clear()
            successfulParent = result == GodotError.OK &&
                importCompanion(child) == GodotError.ERR_ALREADY_IN_USE && nestedCycle
        } else if (body == "reject") {
            val before = childCalls
            val validFirst = caption to EditorImportValue.Name(StringName("unwritten"))
            val invalidOptions = importCompanion(child, linkedMapOf(validFirst, weight to EditorImportValue.Decimal(Double.NaN)))
            val invalidMath = importCompanion(child, linkedMapOf(validFirst,
                StringName("offset") to EditorImportValue.Vector2(Vector2(Double.MAX_VALUE, 0.5))))
            val invalidMetadata = importCompanion(child, mapOf(validFirst), generatorParameters = mapOf(
                StringName("source") to EditorWorkspaceValue.Sequence(listOf(
                    EditorWorkspaceValue.Integer(3), EditorWorkspaceValue.Text("bad\u0000text"),
                )),
            ))
            rejected = invalidOptions == GodotError.ERR_INVALID_DATA && invalidMath == GodotError.ERR_INVALID_DATA &&
                invalidMetadata == GodotError.ERR_INVALID_DATA &&
                importCompanion("res://./payload.r153payload") == GodotError.ERR_INVALID_PARAMETER &&
                importCompanion("res://missing.r153payload") == GodotError.ERR_FILE_NOT_FOUND &&
                importCompanion(parent) == GodotError.ERR_CYCLIC_LINK && childCalls == before
        }
        return save(body, savePath)
    }

    private fun mathOptions(edited: Boolean): Map<StringName, EditorImportValue> = mapOf(
        StringName("offset") to EditorImportValue.Vector2(if (edited) Vector2(-0.75, 0.5) else Vector2(0.25, -0.5)),
        StringName("extent") to EditorImportValue.Vector2i(if (edited) Vector2i(4, 7) else Vector2i(2, 3)),
        StringName("direction") to EditorImportValue.Vector3(if (edited) Vector3(0.5, -0.25, -1.0) else Vector3(-1.0, 0.5, 0.25)),
        StringName("anchor") to EditorImportValue.Vector3i(if (edited) Vector3i(Int.MAX_VALUE, 1, Int.MIN_VALUE) else Vector3i(Int.MIN_VALUE, 0, Int.MAX_VALUE)),
        StringName("region") to EditorImportValue.Rect2i(if (edited) Rect2i(Vector2i(-1, 6), Vector2i(2, 3)) else Rect2i(Vector2i(1, 2), Vector2i(3, 4))),
        StringName("tint") to EditorImportValue.Color(if (edited) Color(0.0, 1.0, 0.0, 1.0) else Color(1.0, 0.0, 0.0, 1.0)),
    )

    private fun save(name: String, path: String): GodotError {
        val owned = Godot.instantiateRef("Resource", this)
        return try {
            val resource = owned.asResource()
            resource.resourceName = name
            ResourceSaver.save(resource, "$path.res")
        } finally {
            owned.release()
        }
    }

    fun child_calls(): Long = childCalls
    fun composed(): Boolean = successfulParent
    fun refused(): Boolean = rejected
    fun legacy_limit(): Boolean = rawLimitation
    fun outside_scope(): Boolean = importCompanion(child) == GodotError.ERR_UNAVAILABLE
}
