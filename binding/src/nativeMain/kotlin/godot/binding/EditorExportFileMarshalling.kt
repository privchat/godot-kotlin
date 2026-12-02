@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.EditorExportFile
import godot.scripting.EditorExportSharedObject
import kotlinx.cinterop.*

private fun exportString(value: GDExtensionConstVariantPtr?, allowEmpty: Boolean = false): String? =
    if (value == null || variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_STRING) null
    else variantText(value)?.takeIf { allowEmpty || it.isNotEmpty() }

private fun exportVariantSize(value: GDExtensionConstVariantPtr): Long? = memScoped {
    val size = callNoArgs(this, value, "size") ?: return@memScoped null
    try {
        variantReadInt(size.pointer)
    } finally {
        size.destroy()
    }
}

internal fun readEditorExportFile(value: GDExtensionConstVariantPtr?): EditorExportFile? {
    if (value == null || variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_DICTIONARY || exportVariantSize(value) != 4L) {
        return null
    }
    val fields = readDictionaryWith(value) { field ->
        when (variantTypeOf(field)) {
            GDEXTENSION_VARIANT_TYPE_STRING -> exportString(field, allowEmpty = true)?.let { CValue.Text(it) }
            GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(field)?.let { CValue.Number(it) }
            else -> null
        }
    } ?: return null
    val path = (fields["path"] as? CValue.Text)?.value?.takeIf(String::isNotEmpty) ?: return null
    val sourcePath = (fields["source_path"] as? CValue.Text)?.value ?: return null
    val index = (fields["file_index"] as? CValue.Number)?.value?.takeIf { it in 0L..Int.MAX_VALUE } ?: return null
    val count = (fields["file_count"] as? CValue.Number)?.value?.takeIf { it in 0L..Int.MAX_VALUE } ?: return null
    return EditorExportFile(path, sourcePath, index.toInt(), count.toInt())
}

/** Borrow the native Vector only long enough to copy the documented contiguous PackedByteArray storage. */
internal fun readEditorExportBytes(value: GDExtensionConstVariantPtr?, limit: Int): ByteArray? {
    if (value == null || variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY) return null
    val size = exportVariantSize(value)?.takeIf { it in 0L..limit }?.toInt() ?: return null
    if (size == 0) return ByteArray(0)
    val getter = Gd.variantGetPtrInternalGetter?.invoke(GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY) ?: return null
    val packed = getter.invoke(value) ?: return null
    val first = Gd.packedByteArrayIndexConst?.invoke(packed, 0L) ?: return null
    return first.reinterpret<ByteVar>().readBytes(size)
}

internal fun readEditorExportSharedObject(
    file: GDExtensionConstVariantPtr?, packedTags: GDExtensionConstVariantPtr?, target: GDExtensionConstVariantPtr?,
): EditorExportSharedObject? {
    val path = exportString(file) ?: return null
    val targetFolder = exportString(target, allowEmpty = true) ?: return null
    if (packedTags == null || variantTypeOf(packedTags) != GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) return null
    val tags = walkIndexedWith(packedTags) { exportString(it, allowEmpty = true) } ?: return null
    return EditorExportSharedObject(path, tags, targetFolder)
}
