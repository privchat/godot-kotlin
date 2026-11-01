@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.Vector2
import kotlinx.cinterop.*

/** Minimal API bridge for the pinned float32 Godot API snapshot. Hashes come from extension_api.json. */
internal object NodeAccess {
    fun isAlive(id: Long): Boolean = Gd.objectFromId?.invoke(id.toULong()) != null
    private fun objectOf(id: Long, type: String): GDExtensionObjectPtr {
        val obj = Gd.objectFromId?.invoke(id.toULong()) ?: error("Godot object $id is no longer alive")
        val tag = Gd.classTag?.invoke(cachedStringName(type).address) ?: error("Missing class $type")
        return Gd.objectCast?.invoke(obj, tag) ?: error("Godot object $id is not a $type")
    }

    private fun method(type: String, name: String, hash: Long): GDExtensionMethodBindPtr =
        Gd.getMethodBind?.invoke(cachedStringName(type).address, cachedStringName(name).address, hash)
            ?: error("Missing Godot method $type.$name")

    fun require2D(id: Long) { objectOf(id, "Node2D") }

    fun emitSignal(id: Long, name: String, value: Long) = memScoped {
        val invoke = requireNotNull(Gd.methodBindCall)
        val signal = VariantSlot.uninitialized(this)
        val argument = VariantSlot.uninitialized(this)
        val result = VariantSlot.uninitialized(this)
        check(variantWriteString(signal.pointer, name))
        try {
            check(variantWriteInt(argument.pointer, value))
            try {
                val args = allocArray<GDExtensionConstVariantPtrVar>(2)
                args[0] = signal.pointer
                args[1] = argument.pointer
                val error = alloc<GDExtensionCallError>()
                invoke.invoke(method("Object", "emit_signal", 4047867050L), objectOf(id, "Node"), args, 2, result.pointer, error.ptr)
                try {
                    check(error.error == GDEXTENSION_CALL_OK && variantReadInt(result.pointer) == 0L) {
                        "Godot could not emit signal $name"
                    }
                } finally { result.destroy() }
            } finally { argument.destroy() }
        } finally { signal.destroy() }
    }

    fun position(id: Long): Vector2 = memScoped {
        val value = allocArray<FloatVar>(2)
        requireNotNull(Gd.methodBindPtrcall).invoke(method("Node2D", "get_position", 3341600327L),
            objectOf(id, "Node2D"), null, value)
        Vector2(value[0].toDouble(), value[1].toDouble())
    }

    fun setPosition(id: Long, value: Vector2) = memScoped {
        require(value.x.toFloat().isFinite() && value.y.toFloat().isFinite()) { "Position must fit Godot float32" }
        val vector = allocArray<FloatVar>(2)
        vector[0] = value.x.toFloat()
        vector[1] = value.y.toFloat()
        val args = allocArray<GDExtensionConstTypePtrVar>(1)
        args[0] = vector
        requireNotNull(Gd.methodBindPtrcall).invoke(method("Node2D", "set_position", 743155724L),
            objectOf(id, "Node2D"), args, null)
    }

    fun setProcess(id: Long, enabled: Boolean) = memScoped {
        val value = alloc<UByteVar>().also { it.value = if (enabled) 1u else 0u }
        val args = allocArray<GDExtensionConstTypePtrVar>(1)
        args[0] = value.ptr
        requireNotNull(Gd.methodBindPtrcall).invoke(method("Node", "set_process", 2586408642L),
            objectOf(id, "Node"), args, null)
    }

    fun child(id: Long, index: Long): Long = memScoped {
        val number = alloc<LongVar>().also { it.value = index }
        val internal = alloc<UByteVar>().also { it.value = 0u }
        val args = allocArray<GDExtensionConstTypePtrVar>(2)
        args[0] = number.ptr
        args[1] = internal.ptr
        val result = alloc<COpaquePointerVar>().also { it.value = null }
        requireNotNull(Gd.methodBindPtrcall).invoke(method("Node", "get_child", 541253412L),
            objectOf(id, "Node"), args, result.ptr)
        val obj = result.value ?: error("Child $index does not exist")
        requireNotNull(Gd.objectGetId).invoke(obj).toLong()
    }
}
