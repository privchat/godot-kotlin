@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.api.GodotError
import godot.gdext.*
import godot.scripting.EditorEmbeddedPack
import godot.scripting.EditorExportArchiveResult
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

private fun <T> exportField(
    dict: GDExtensionConstVariantPtr,
    key: String,
    read: (GDExtensionConstVariantPtr) -> T?,
): T? = memScoped {
    val get = Gd.variantGetKeyed ?: return@memScoped null
    val field = CValue.Text(key).build(this) ?: return@memScoped null
    val answer = VariantSlot.raw(this)
    val valid = alloc<UByteVar>()
    try {
        valid.value = 0.toUByte()
        get.invoke(dict, field.pointer, answer.pointer, valid.ptr)
        answer.markConstructed()
        if (valid.value == 0.toUByte()) null else read(answer.pointer)
    } finally {
        answer.destroy()
        field.destroy()
    }
}

private fun exportNumber(dict: GDExtensionConstVariantPtr, key: String): Long? =
    exportField(dict, key, ::variantReadInt)

private fun readArchiveSharedObject(row: GDExtensionConstVariantPtr): EditorExportSharedObject? {
    if (variantTypeOf(row) != GDEXTENSION_VARIANT_TYPE_DICTIONARY || exportVariantSize(row) != 3L) return null
    return exportField(row, "path") { path ->
        exportField(row, "tags") { tags ->
            exportField(row, "target_folder") { folder ->
                readEditorExportSharedObject(path, tags, folder)
            }
        }
    }
}

internal fun readEditorExportArchive(value: GDExtensionConstVariantPtr?, embedded: Boolean): EditorExportArchiveResult {
    val invalid = EditorExportArchiveResult.Failed(GodotError.ERR_INVALID_DATA)
    if (value == null || variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return invalid
    val fields = exportVariantSize(value) ?: return invalid
    val code = exportNumber(value, "result")?.takeIf {
        it in GodotError.OK.value..GodotError.ERR_PRINTER_ON_FIRE.value
    } ?: return invalid
    if (code != GodotError.OK.value) {
        return if (fields == 1L) EditorExportArchiveResult.Failed(GodotError(code)) else invalid
    }
    if (fields != if (embedded) 4L else 2L) return invalid
    val items = exportField(value, "so_files") { rows ->
        if (variantTypeOf(rows) == GDEXTENSION_VARIANT_TYPE_ARRAY) {
            walkIndexedWith(rows, ::readArchiveSharedObject)
        } else null
    } ?: return invalid
    val region = if (embedded) {
        val start = exportNumber(value, "embedded_start") ?: return invalid
        val size = exportNumber(value, "embedded_size") ?: return invalid
        if (start < 0L || size <= 0L || start > Long.MAX_VALUE - size) return invalid
        EditorEmbeddedPack(start, size)
    } else null
    return EditorExportArchiveResult.Saved(items, region)
}
