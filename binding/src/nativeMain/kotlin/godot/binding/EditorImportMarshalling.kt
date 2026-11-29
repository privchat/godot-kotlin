@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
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
