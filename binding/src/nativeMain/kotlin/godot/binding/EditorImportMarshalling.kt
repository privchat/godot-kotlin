@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.api.PropertyHint
import godot.api.VariantType
import godot.gdext.*
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValue
import godot.scripting.StringName
import kotlinx.cinterop.*

/** Builds both replacement arrays before applying either to the editor's shared output slots. */
internal fun writeEditorImportOutputs(
    platforms: GDExtensionConstVariantPtr?,
    files: GDExtensionConstVariantPtr?,
    originalPlatforms: List<String>,
    updatedPlatforms: List<String>,
    updatedFiles: List<String>,
): Boolean = memScoped {
    val call = Gd.variantCall ?: return false
    if (platforms == null || files == null) return false
    val arrays = ArrayList<VariantSlot>()
    try {
        for (values in listOf(originalPlatforms, updatedPlatforms, updatedFiles)) {
            val array = SArg.Items(values.map { CValue.Text(it) }, GDEXTENSION_VARIANT_TYPE_STRING.toLong()).build(this)
                ?: return false
            arrays.add(array)
        }
        val argument = alloc<GDExtensionConstVariantPtrVar>()
        val error = alloc<GDExtensionCallError>()
        val method = cachedStringName("assign")
        fun assign(destination: GDExtensionConstVariantPtr, source: VariantSlot): Boolean {
            argument.value = source.pointer
            val result = VariantSlot.uninitialized(this)
            error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
            call.invoke(destination.reinterpret(), method.address, argument.ptr, 1, result.pointer, error.ptr)
            result.destroy()
            return error.error == GDEXTENSION_CALL_OK
        }
        if (!assign(platforms, arrays[1])) return false
        if (assign(files, arrays[2])) return true
        assign(platforms, arrays[0])
        false
    } finally {
        arrays.forEach { it.destroy() }
    }
}

internal fun validImportOptionName(name: String): Boolean =
    name.isNotEmpty() && name.length <= 256 && '\u0000' !in name

private fun validImportText(text: String): Boolean =
    text.length <= 4096 && '\u0000' !in text

private fun checkedImportSchema(
    schema: EditorImportSchema, maximumUsage: Long, allowMath: Boolean = false,
): List<Pair<EditorImportSchema.Option, CValue>>? {
    if (schema.options.size > MAX_VALUE_ROW_SIZE) return null
    val names = HashSet<String>()
    return schema.options.map { option ->
        if (!validImportOptionName(option.name) || !names.add(option.name) ||
            option.hint.value !in 0L until PropertyHint.MAX.value || !validImportText(option.hintString) ||
            option.usage !in 0L..maximumUsage
        ) return null
        option to (editorImportCell(option.defaultValue, allowMath) ?: return null)
    }
}

internal fun editorImportSchemaItems(schema: EditorImportSchema): List<CValue.Entries>? =
    checkedImportSchema(schema, UInt.MAX_VALUE.toLong(), allowMath = true)?.map { (option, value) ->
        CValue.Entries(listOf(
            "name" to CValue.Text(option.name),
            "default_value" to value,
            "property_hint" to CValue.Number(option.hint.value),
            "hint_string" to CValue.Text(option.hintString),
            "usage" to CValue.Number(option.usage),
        ))
    }

/** The native void callback owns the option list. Stage the complete schema before appending any of it. */
internal fun publishSceneImportSchema(
    schema: EditorImportSchema,
    append: (VariantType, String, Any, PropertyHint, String, Long) -> Unit,
): Boolean {
    val rows = checkedImportSchema(schema, Int.MAX_VALUE.toLong()) ?: return false
    for ((option, _) in rows) {
        val (type, value) = when (val default = option.defaultValue) {
            is EditorImportValue.Toggle -> VariantType.BOOL to default.value
            is EditorImportValue.Integer -> VariantType.INT to default.value
            is EditorImportValue.Decimal -> VariantType.FLOAT to default.value
            is EditorImportValue.Text -> VariantType.STRING to default.value
            is EditorImportValue.Name -> VariantType.STRING_NAME to default.value
            is EditorImportValue.Vector2i,
            is EditorImportValue.Vector2,
            is EditorImportValue.Vector3,
            is EditorImportValue.Vector3i,
            is EditorImportValue.Rect2i,
            is EditorImportValue.Color -> return false
        }
        append(type, option.name, value, option.hint, option.hintString, option.usage)
    }
    return true
}

internal fun editorImportCell(value: EditorImportValue, allowMath: Boolean = false): CValue? = when (value) {
    is EditorImportValue.Toggle -> CValue.Flag(value.value)
    is EditorImportValue.Integer -> CValue.Number(value.value)
    is EditorImportValue.Decimal -> value.value.takeIf(Double::isFinite)?.let { CValue.Decimal(it) }
    is EditorImportValue.Text -> value.value.takeIf(::validImportText)?.let { CValue.Text(it) }
    is EditorImportValue.Name -> value.value.text.takeIf(::validImportText)?.let { CValue.Name(it) }
    is EditorImportValue.Vector2i -> if (allowMath) editorImportMath(Vector2iValue(value.value)) else null
    is EditorImportValue.Vector2 -> if (allowMath) editorImportMath(Vector2Value(value.value)) else null
    is EditorImportValue.Vector3 -> if (allowMath) editorImportMath(Vector3Value(value.value)) else null
    is EditorImportValue.Vector3i -> if (allowMath) editorImportMath(Vector3iValue(value.value)) else null
    is EditorImportValue.Rect2i -> if (allowMath) editorImportMath(Rect2iValue(value.value)) else null
    is EditorImportValue.Color -> if (allowMath) editorImportMath(ColorValue(value.value)) else null
}

private fun editorImportMath(value: MathPropValue): CValue.Prop? =
    value.takeIf { math -> math.kind.integer || math.components().all { it.toFloat().isFinite() } }
        ?.let { CValue.Prop(it) }

internal fun editorImportValue(value: CValue): EditorImportValue? = when (value) {
    is CValue.Flag -> EditorImportValue.Toggle(value.value)
    is CValue.Number -> EditorImportValue.Integer(value.value)
    is CValue.Decimal -> value.value.takeIf(Double::isFinite)?.let { EditorImportValue.Decimal(it) }
    is CValue.Text -> value.value.takeIf(::validImportText)?.let { EditorImportValue.Text(it) }
    is CValue.Name -> value.value.takeIf(::validImportText)?.let { EditorImportValue.Name(StringName(it)) }
    is CValue.Prop -> when (val property = value.value) {
        is Vector2iValue -> if (editorImportMath(property) != null) EditorImportValue.Vector2i(property.value) else null
        is Vector2Value -> if (editorImportMath(property) != null) EditorImportValue.Vector2(property.value) else null
        is Vector3Value -> if (editorImportMath(property) != null) EditorImportValue.Vector3(property.value) else null
        is Vector3iValue -> if (editorImportMath(property) != null) EditorImportValue.Vector3i(property.value) else null
        is Rect2iValue -> if (editorImportMath(property) != null) EditorImportValue.Rect2i(property.value) else null
        is ColorValue -> if (editorImportMath(property) != null) EditorImportValue.Color(property.value) else null
        else -> null
    }
    else -> null
}
