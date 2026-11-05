@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * P5-16 — editor GDExtension hot reload of the Kotlin library, the half the engine cannot do for a script language.
 *
 * `GDExtensionManager::reload_extension` migrates the *extension classes'* instances itself: `KotlinScript`
 * objects, the loader, the saver and the language object get a fresh state from the new library through their
 * `recreate_instance_func`. An editor **placeholder** (every non-`@Tool` Kotlin node) is an engine object that only
 * asks the script for metadata, so it follows the recreated `KotlinScript` with nothing to do here.
 *
 * A **real** script instance — a `@Tool` node's — is different: its `ScriptInstance` function table and its Kotlin
 * object live in the library being replaced. On macOS that image is not unmapped (a Kotlin/Native image has
 * thread-local storage, which dyld never unloads), so without this the old instance would keep running the old code
 * beside the new library forever. So:
 *  * [park], in the **old** library's SCENE deinitialization (only when the main loop is still alive, i.e. a reload
 *    and not an exit), copies every live instance's exported property values and its `Script` into metadata on the
 *    owner — engine Variants, which outlive both images — lists the owners on the `Engine` singleton, and detaches
 *    the script (`set_script(null)`), which frees the old instance through the old library;
 *  * [restore], in the **new** library's `_reload_all_scripts` (which `GDExtensionManager` defers until the reload
 *    has finished), puts the same `Script` back on each owner — now answered by the new library's table — writes
 *    the saved values through `Object.set`, and removes the metadata.
 * Values that are not exported are not carried, exactly as GDScript's own tool-script reload keeps only property
 * state.
 */
internal object HotReload {
    private const val OWNERS = "__kotlin_reload_owners"
    private const val SCRIPT = "__kotlin_reload_script"
    private const val PROPS = "__kotlin_reload_props"
    private const val PREFIX = "__kotlin_reload_p_"

    var parked = 0L
        private set
    var restored = 0L
        private set

    private fun objectMethod(type: String, name: String, hash: Long): GDExtensionMethodBindPtr =
        Gd.getMethodBind?.invoke(cachedStringName(type).address, cachedStringName(name).address, hash)
            ?: error("Missing Godot method $type.$name")

    /** `type.name(args…)` through the Variant path; the answer is a constructed slot the caller destroys. */
    private fun MemScope.call(
        receiver: GDExtensionObjectPtr,
        type: String,
        name: String,
        hash: Long,
        vararg args: VariantSlot,
    ): VariantSlot {
        val bind = objectMethod(type, name, hash)
        val result = VariantSlot.raw(this)
        val callError = alloc<GDExtensionCallError>()
        val argv = allocArray<GDExtensionConstVariantPtrVar>(maxOf(args.size, 1))
        args.forEachIndexed { index, slot -> argv[index] = slot.pointer }
        requireNotNull(Gd.methodBindCall).invoke(bind, receiver, argv, args.size.toLong(), result.pointer, callError.ptr)
        result.markConstructed()
        check(callError.error == GDEXTENSION_CALL_OK) { "Godot could not call $type.$name" }
        return result
    }

    private fun MemScope.text(value: String): VariantSlot {
        val slot = VariantSlot.raw(this)
        check(variantWriteString(slot.pointer, value)) { "Cannot encode $value" }
        slot.markConstructed()
        return slot
    }

    private fun MemScope.name(value: String): VariantSlot {
        val slot = VariantSlot.raw(this)
        check(variantWriteStringName(slot, value)) { "Cannot build the name $value" }
        slot.markConstructed()
        return slot
    }

    private fun MemScope.nil(): VariantSlot {
        val slot = VariantSlot.raw(this)
        variantWriteNil(slot.pointer)
        slot.markConstructed()
        return slot
    }

    private fun engine(): GDExtensionObjectPtr? = Gd.globalGetSingleton?.invoke(cachedStringName("Engine").address)

    /** Whether the main loop still exists: true for a reload, false at exit (the main loop is deleted first). */
    fun reloading(): Boolean = memScoped {
        val engine = engine() ?: return false
        val loop = call(engine, "Engine", "get_main_loop", 1016888095L)
        // A null `MainLoop *` is still an OBJECT Variant; the instance id is what says whether one exists.
        val alive = variantTypeOf(loop.pointer) == GDEXTENSION_VARIANT_TYPE_OBJECT && liveObjectId(loop.pointer) != null
        loop.destroy()
        alive
    }

    /** Old library: carry every live script instance's exported state into engine metadata, then detach it. */
    fun park(): Int {
        val owners = KotlinScriptType.liveInstances()
        val parkedIds = ArrayList<Long>()
        for ((ownerId, scriptName) in owners) {
            val owner = Gd.objectFromId?.invoke(ownerId.toULong()) ?: continue
            val names = generatedScriptClasses[scriptName]?.properties?.map { it.name } ?: emptyList()
            memScoped {
                val script = call(owner, "Object", "get_script", 1214101251L)
                call(owner, "Object", "set_meta", 3776071444L, name(SCRIPT), script).destroy()
                script.destroy()
                for (property in names) {
                    val value = call(owner, "Object", "get", 2760726917L, name(property))
                    call(owner, "Object", "set_meta", 3776071444L, name(PREFIX + property), value).destroy()
                    value.destroy()
                }
                call(owner, "Object", "set_meta", 3776071444L, name(PROPS), text(names.joinToString(","))).destroy()
                call(owner, "Object", "set_script", 1114965689L, nil()).destroy()
            }
            parkedIds.add(ownerId)
        }
        if (parkedIds.isNotEmpty()) {
            val engine = engine() ?: return 0
            memScoped {
                call(engine, "Object", "set_meta", 3776071444L, name(OWNERS), text(parkedIds.joinToString(","))).destroy()
            }
        }
        parked += parkedIds.size
        report("hot reload: parked ${parkedIds.size} script instance(s) for the new library")
        return parkedIds.size
    }

    private fun MemScope.meta(receiver: GDExtensionObjectPtr, key: String): VariantSlot =
        call(receiver, "Object", "get_meta", 3990617847L, name(key), nil())

    /** New library: put each parked script back, write the saved values, drop the metadata. */
    fun restore(): Int {
        val engine = engine() ?: return 0
        val ids = memScoped {
            // `get_meta(key, null)` reads a null default as "no default" and prints an error for an absent key.
            val has = call(engine, "Object", "has_meta", 2619796661L, name(OWNERS))
            val parkedAny = variantText(has.pointer) == "true"
            has.destroy()
            if (!parkedAny) return 0
            val list = meta(engine, OWNERS)
            val value = if (variantTypeOf(list.pointer) == GDEXTENSION_VARIANT_TYPE_STRING) variantText(list.pointer) else null
            list.destroy()
            value
        } ?: return 0
        var count = 0
        for (ownerId in ids.split(",").mapNotNull { it.toLongOrNull() }) {
            val owner = Gd.objectFromId?.invoke(ownerId.toULong()) ?: continue
            memScoped {
                val script = meta(owner, SCRIPT)
                call(owner, "Object", "set_script", 1114965689L, script).destroy()
                script.destroy()
                val props = meta(owner, PROPS)
                val names = variantText(props.pointer)?.split(",")?.filter { it.isNotEmpty() } ?: emptyList()
                props.destroy()
                for (property in names) {
                    val value = meta(owner, PREFIX + property)
                    call(owner, "Object", "set", 3776071444L, name(property), value).destroy()
                    value.destroy()
                    call(owner, "Object", "remove_meta", 3304788590L, name(PREFIX + property)).destroy()
                }
                call(owner, "Object", "remove_meta", 3304788590L, name(PROPS)).destroy()
                call(owner, "Object", "remove_meta", 3304788590L, name(SCRIPT)).destroy()
            }
            count++
        }
        memScoped { call(engine, "Object", "remove_meta", 3304788590L, name(OWNERS)).destroy() }
        restored += count
        report("hot reload: restored $count script instance(s) on the new library")
        return count
    }
}
