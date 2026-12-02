@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.Vector2
import kotlinx.cinterop.*

/** Minimal API bridge for the pinned float32 Godot API snapshot. Hashes come from extension_api.json. */
internal object NodeAccess {
    /** P2-9 — the instance id of the engine singleton [name] (`Engine`, `OS`, …), for the generated `object`s. */
    fun singletonId(name: String): Long {
        val pointer = Gd.globalGetSingleton?.invoke(cachedStringName(name).address)
            ?: error("The engine has no singleton named $name")
        return idOf(pointer)
    }

    /** P5-169 — whether this process is the editor (asked once; the answer does not change while a process runs). */
    private val insideEditor: Boolean by lazy { godot.api.Engine.isEditorHint() }

    /** P5-164 — [singletonId] for an editor singleton: 0 where the process has none (an exported game). */
    fun singletonIdOrZero(name: String): Long {
        // Asked only inside the editor: elsewhere the engine answers an editor singleton with
        // `ERROR: Can't retrieve singleton '…' outside of editor.` (measured in a tools-build game run).
        if (!godot.api.Engine.isEditorHint()) return 0L
        val pointer = Gd.globalGetSingleton?.invoke(cachedStringName(name).address) ?: return 0L
        return idOf(pointer)
    }

    fun isAlive(id: Long): Boolean = Gd.objectFromId?.invoke(id.toULong()) != null

    /** The live pointer behind an id, or null once the object is gone — the form the Variant writers need. */
    fun pointerOrNull(id: Long): GDExtensionObjectPtr? = Gd.objectFromId?.invoke(id.toULong())

    /**
     * Class tests that answer instead of raising. A script parameter declared `Node2D` can be handed any
     * engine object — a Resource, a RefCounted, an already-freed id — and "that is not a Node2D" is the
     * argument check's answer, which has to be `INVALID_ARGUMENT`, not a Kotlin exception through the call
     * boundary. [objectOf] keeps the throwing form for the API methods, where a wrong id *is* a fault.
     */
    private fun isClass(id: Long, type: String): Boolean {
        val obj = Gd.objectFromId?.invoke(id.toULong()) ?: return false
        val tag = Gd.classTag?.invoke(cachedStringName(type).address) ?: return false
        return Gd.objectCast?.invoke(obj, tag) != null
    }

    fun isNode(id: Long): Boolean = isClass(id, "Node")
    fun isNode2D(id: Long): Boolean = isClass(id, "Node2D")
    fun isRefCounted(id: Long): Boolean = isClass(id, "RefCounted")

    /** The same class test the base-type check needs, for a class name the script table declares. */
    fun isClassOf(id: Long, type: String): Boolean = isClass(id, type)
    private fun objectOf(id: Long, type: String): GDExtensionObjectPtr {
        val obj = Gd.objectFromId?.invoke(id.toULong()) ?: error("Godot object $id is no longer alive")
        val tag = Gd.classTag?.invoke(cachedStringName(type).address) ?: error("Missing class $type")
        return Gd.objectCast?.invoke(obj, tag) ?: error("Godot object $id is not a $type")
    }

    private fun objectOf(id: Long): GDExtensionObjectPtr =
        Gd.objectFromId?.invoke(id.toULong()) ?: error("Godot object $id is no longer alive")

    internal fun idOf(pointer: GDExtensionObjectPtr): Long =
        requireNotNull(Gd.objectGetId).invoke(pointer).toLong()

    private fun method(type: String, name: String, hash: Long): GDExtensionMethodBindPtr {
        return Gd.getMethodBind?.invoke(cachedStringName(type).address, cachedStringName(name).address, hash)
            ?: error("Missing Godot method $type.$name")
    }

    /**
     * `MethodBind::ptrcall` reads exactly `get_argument_count()` entries and default arguments are only filled
     * on the Variant path, so every declared argument has to be handed over even when it is a default.
     */
    private fun ptrcall(
        id: Long,
        type: String,
        name: String,
        hash: Long,
        args: CArrayPointer<GDExtensionConstTypePtrVar>? = null,
        ret: GDExtensionTypePtr? = null,
    ) {
        requireNotNull(Gd.methodBindPtrcall).invoke(method(type, name, hash), objectOf(id, type), args, ret)
    }

    /** Calls a zero-argument bound method through the Variant path and renders its answer as text. */
    private fun callText(id: Long, type: String, name: String, hash: Long): String = memScoped {
        val invoke = requireNotNull(Gd.methodBindCall)
        // Resolved before the slot exists: both can throw, and a throw after the allocation would leave the
        // `finally` releasing 32 bytes no engine proc ever constructed. See [callGenerated] for the rule.
        val bind = method(type, name, hash)
        val receiver = objectOf(id, type)
        val result = VariantSlot.raw(this)
        val callError = alloc<GDExtensionCallError>()
        try {
            invoke.invoke(bind, receiver, null, 0, result.pointer, callError.ptr)
            result.markConstructed()
            check(callError.error == GDEXTENSION_CALL_OK) { "Godot could not call $type.$name" }
            variantText(result.pointer) ?: error("Godot returned no text for $type.$name")
        } finally { result.destroy() }
    }

    /**
     * A `StringName` Variant built from arbitrary UTF-8 text; the caller destroys it.
     * `string_name_new_with_latin1_chars` mangles a Chinese node name, so the text goes through a String
     * Variant and the `VariantConstructor<StringName, String>` registered at
     * core/variant/variant_construct.cpp:178.
     */
    private fun stringNameVariant(mem: MemScope, text: String): VariantSlot = with(mem) {
        val source = VariantSlot.raw(this)
        check(variantWriteString(source.pointer, text)) { "Cannot encode $text" }
        source.markConstructed()
        val result = VariantSlot.raw(this)
        val construct = requireNotNull(Gd.variantConstruct)
        val callError = alloc<GDExtensionCallError>()
        val args = allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = source.pointer }
        construct.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME, result.pointer, args, 1, callError.ptr)
        result.markConstructed()
        source.destroy()
        if (callError.error != GDEXTENSION_CALL_OK) {
            // The proc placement-constructs a NIL before it matches, so a refused name still has to be released;
            // the caller never sees this slot, so nothing else will.
            result.destroy()
            error("Cannot build a StringName from $text")
        }
        result
    }

    /**
     * `ClassDB.instantiate` is the entry point GDScript uses, and it runs `_initialize()`/`_postinitialize()`
     * (core/core_bind.cpp:1623-1634 → class_db.cpp:686-688). `classdb_construct_object3` deliberately skips
     * them (class_db.cpp:698-700), which would leave a node without `signal_mutex` and without
     * `NOTIFICATION_POSTINITIALIZE`, so it is not usable for game objects.
     *
     * [block] runs while the returned Variant is still alive. That is the whole point of the shape: for a
     * RefCounted class that Variant holds a `Ref<RefCounted>` over the new object — `Ref::ref_pointer` takes the
     * reference (core/object/ref_counted.h:67-88) and dropping the slot gives it back through `Ref::unref`,
     * which `memdelete`s the object when the count reaches zero (ref_counted.h:200-213) — so anything that wants
     * to keep the object has to take its own reference from inside this window. Measured: with the reference
     * taken here the created resource survives the slot and reads back at exactly one reference
     * (`scene/refcount_probe.gd` R-b).
     */
    private fun withInstantiated(className: String, block: (GDExtensionObjectPtr) -> Long): Long = memScoped {
        val singleton = Gd.globalGetSingleton?.invoke(cachedStringName("ClassDB").address)
            ?: error("The ClassDB singleton is not available")
        val invoke = requireNotNull(Gd.methodBindCall)
        val nameVariant = stringNameVariant(this, className)
        // Both resolved before the return slot is carved — see [callGenerated] for why the order matters.
        val bind = method("ClassDB", "instantiate", 2760726917L)
        val args = argsOf(this, nameVariant.pointer)
        val result = VariantSlot.raw(this)
        val callError = alloc<GDExtensionCallError>()
        var createdObject: GDExtensionObjectPtr? = null
        try {
            invoke.invoke(bind, singleton, args, 1, result.pointer, callError.ptr)
            result.markConstructed()
            check(callError.error == GDEXTENSION_CALL_OK) { "Godot could not instantiate $className" }
            check(requireNotNull(Gd.variantGetType).invoke(result.pointer) == GDEXTENSION_VARIANT_TYPE_OBJECT) {
                "$className is not an instantiable class"
            }
            val toObject = requireNotNull(Gd.variantToTypeConstructor)
                .invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: error("Object Variant reader unavailable")
            val holder = alloc<COpaquePointerVar>().also { it.value = null }
            toObject.invoke(holder.ptr, result.pointer)
            createdObject = holder.value ?: error("$className produced no object")
            block(createdObject)
        } catch (t: Throwable) {
            // A plain Object is not owned by its Variant and needs explicit rollback. A RefCounted is:
            // leave it alive until result.destroy() returns the Variant's reference in the finally block.
            createdObject?.let {
                if (!isClass(idOf(it), "RefCounted")) Gd.objectDestroy?.invoke(it)
            }
            throw t
        } finally {
            result.destroy()
            nameVariant.destroy()
        }
    }

    /**
     * P1-8c — `KotlinScript.new()`: the same two steps GDScript's `Script.new()` takes
     * (modules/gdscript/gdscript.cpp, `GDScript::_new`): instantiate the script's declared native base through
     * `ClassDB.instantiate` (so `_initialize`/`_postinitialize` run, see [withInstantiated]), then attach [script]
     * with `Object.set_script`, which reaches this language's `_instance_create`. The answer is copied into
     * [rReturn] while the instantiate Variant is still alive, so a `RefCounted` base leaves here with exactly the
     * caller's reference and an `Object`/`Node` base is the caller's to free, as it is for GDScript.
     *
     * Refusals roll back: an attach that did not produce a Kotlin instance (the engine refused the base, or the
     * table is unbound) frees a non-refcounted object instead of handing back a script-less one.
     */
    fun instantiateScripted(className: String, script: GDExtensionObjectPtr, rReturn: GDExtensionVariantPtr?): Boolean =
        memScoped {
            val singleton = Gd.globalGetSingleton?.invoke(cachedStringName("ClassDB").address) ?: return false
            val invoke = Gd.methodBindCall ?: return false
            val nameVariant = stringNameVariant(this, className)
            val instantiate = method("ClassDB", "instantiate", 2760726917L)
            val setScript = method("Object", "set_script", 1114965689L)
            val result = VariantSlot.raw(this)
            val scriptVariant = VariantSlot.raw(this)
            val callError = alloc<GDExtensionCallError>()
            var created: GDExtensionObjectPtr? = null
            var ok = false
            try {
                invoke.invoke(instantiate, singleton, argsOf(this, nameVariant.pointer), 1, result.pointer, callError.ptr)
                result.markConstructed()
                if (callError.error != GDEXTENSION_CALL_OK) return false
                if (requireNotNull(Gd.variantGetType).invoke(result.pointer) != GDEXTENSION_VARIANT_TYPE_OBJECT) return false
                val toObject = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: return false
                val holder = alloc<COpaquePointerVar>().also { it.value = null }
                toObject.invoke(holder.ptr, result.pointer)
                created = holder.value ?: return false
                val fromObject = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: return false
                val scriptHolder = alloc<COpaquePointerVar>().also { it.value = script }
                fromObject.invoke(scriptVariant.pointer, scriptHolder.ptr)
                scriptVariant.markConstructed()
                val ignored = VariantSlot.raw(this)
                invoke.invoke(setScript, created, argsOf(this, scriptVariant.pointer), 1, ignored.pointer, callError.ptr)
                ignored.markConstructed()
                ignored.destroy()
                if (callError.error != GDEXTENSION_CALL_OK) return false
                if (KotlinScriptType.instanceState(idOf(created)) == null) return false
                val copy = Gd.variantNewCopy ?: return false
                copy.invoke(rReturn, result.pointer)
                ok = true
                return true
            } finally {
                if (!ok) created?.let { if (!isClass(idOf(it), "RefCounted")) Gd.objectDestroy?.invoke(it) }
                scriptVariant.destroy()
                result.destroy()
                nameVariant.destroy()
            }
        }

    private fun argsOf(mem: MemScope, first: GDExtensionConstVariantPtr): CArrayPointer<GDExtensionConstVariantPtrVar> =
        mem.allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = first }

    /**
     * A Node answer, for the two callers that return a `Node` wrapper.
     *
     * RefCounted classes are refused here because their reference has to be taken inside [withInstantiated], and
     * *everything else* is refused too: the promise is the return type, not the engine's ability to construct.
     * `ClassDB.instantiate("Object")` succeeds, and a `Node` wrapper over it is worse than a failure — every
     * method the wrapper offers (`addChild`, `get_child`, `free` through the Node path) is a ptrcall against a
     * hash that object does not have, so the lie only surfaces far away from the call that made it. Measured as
     * `desktop:creation_smoke` C-i.
     */
    fun construct(className: String): Long {
        val id = withInstantiated(className) { built ->
            val created = idOf(built)
            check(!isClass(created, "RefCounted")) { "$className is RefCounted; use Godot.instantiateRef" }
            check(isClass(created, "Node")) {
                "$className is not a Node; Godot.instantiate returns a Node — use Godot.instantiateRef for a " +
                    "reference counted class"
            }
            created
        }
        check(isAlive(id)) { "The created $className object is not addressable" }
        return id
    }

    /**
     * A RefCounted answer, with the binding's own reference already on it.
     *
     * `RefCounted.reference()` ([core/object/ref_counted.cpp:74-90](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.cpp#L74))
     * is the increment `Ref<T>` itself performs, so taking it before the instantiate Variant dies leaves the
     * object at exactly one reference owned here — the same shape as `Ref<Resource> r = ClassDB::instantiate(…)`.
     */
    fun constructRef(className: String): Long {
        val id = withInstantiated(className) { built ->
            check(isClass(idOf(built), "RefCounted")) {
                "$className is not reference counted; use Godot.instantiate"
            }
            check(RefCountBridge.reference(built)) { "$className is already dead" }
            idOf(built)
        }
        check(isAlive(id)) { "The created $className object is not addressable" }
        return id
    }

    /** `RefCounted.get_reference_count` — what the engine itself says about an object's lifetime. */
    fun referenceCount(id: Long): Long = memScoped {
        val result = alloc<IntVar>()
        ptrcall(id, "RefCounted", "get_reference_count", 3905245786L, ret = result.ptr)
        result.value.toLong()
    }

    /** The engine class name, e.g. `LabelSettings`. */
    fun classNameOf(id: Long): String = callText(id, "Object", "get_class", 201670096L)

    /** Immediate deletion, the same work GDScript's `free()` does; `Object.free` itself is not ClassDB-bound. */
    fun destroy(id: Long) {
        Gd.objectDestroy?.invoke(objectOf(id)) ?: error("object_destroy is not available")
    }

    fun addChild(parentId: Long, childId: Long, forceReadableName: Boolean, internalMode: Long) = memScoped {
        val readable = alloc<UByteVar>().also { it.value = if (forceReadableName) 1u else 0u }
        // Enum ptrcall arguments use Godot's int64_t storage, even for small enum values.
        val internal = alloc<LongVar>().also { it.value = internalMode }
        val args = allocArray<GDExtensionConstTypePtrVar>(3)
        args[0] = objectSlot(childId, "Node")
        args[1] = readable.ptr
        args[2] = internal.ptr
        ptrcall(parentId, "Node", "add_child", 3863233950L, args)
    }

    fun removeChild(parentId: Long, childId: Long) = memScoped {
        val args = allocArray<GDExtensionConstTypePtrVar>(1).also { it[0] = objectSlot(childId, "Node") }
        ptrcall(parentId, "Node", "remove_child", 1078189570L, args)
    }

    /**
     * An object argument is a **slot holding** the pointer, not the pointer itself:
     * `PtrToArg<T*>::convert` is `*reinterpret_cast<T *const *>(p_ptr)`
     * (core/variant/method_ptrcall.h:248-256). Handing the object pointer over directly makes the engine
     * dereference it as memory, which measured as SIGBUS inside `MethodBind::ptrcall`.
     */
    private fun MemScope.objectSlot(id: Long, type: String): GDExtensionTypePtr =
        alloc<COpaquePointerVar>().also { it.value = objectOf(id, type) }.ptr

    fun queueFree(id: Long) = ptrcall(id, "Node", "queue_free", 3218959716L)

    fun childCount(id: Long): Long = memScoped {
        val internal = alloc<UByteVar>().also { it.value = 0u }
        val args = allocArray<GDExtensionConstTypePtrVar>(1).also { it[0] = internal.ptr }
        val result = alloc<LongVar>()
        ptrcall(id, "Node", "get_child_count", 894402480L, args, result.ptr)
        result.value
    }

    fun parent(id: Long): Long? = memScoped {
        val result = alloc<COpaquePointerVar>().also { it.value = null }
        ptrcall(id, "Node", "get_parent", 3160264692L, null, result.ptr)
        result.value?.let { idOf(it) }
    }

    fun nameOf(id: Long): String = callText(id, "Node", "get_name", 2002593661L)

    fun setName(id: Long, value: String) = memScoped {
        val invoke = requireNotNull(Gd.methodBindCall)
        val nameVariant = stringNameVariant(this, value)
        val bind = method("Node", "set_name", 3304788590L)
        val receiver = objectOf(id, "Node")
        val result = VariantSlot.raw(this)
        val callError = alloc<GDExtensionCallError>()
        try {
            val args = allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = nameVariant.pointer }
            invoke.invoke(bind, receiver, args, 1, result.pointer, callError.ptr)
            result.markConstructed()
            check(callError.error == GDEXTENSION_CALL_OK) { "Godot could not rename node $id to $value" }
        } finally {
            result.destroy()
            nameVariant.destroy()
        }
    }

    fun pathOf(id: Long): String = callText(id, "Node", "get_path", 4075236667L)

    fun isInsideTree(id: Long): Boolean = byteFlag(id, "Node", "is_inside_tree", 36873697L)

    fun isNodeReady(id: Long): Boolean = byteFlag(id, "Node", "is_node_ready", 36873697L)

    private fun byteFlag(id: Long, type: String, name: String, hash: Long): Boolean = memScoped {
        val result = alloc<UByteVar>().also { it.value = 0u }
        ptrcall(id, type, name, hash, null, result.ptr)
        result.value.toInt() != 0
    }

    /**
     * A `real_t` crosses ptrcall as a **double** even in a float32 build: `PtrToArg<float>` is
     * `PtrToArgConvert<float, double>` (core/variant/method_ptrcall.h:167), unlike `Vector2`, which is
     * `PtrToArgDirect` and so really is two floats (method_ptrcall.h:174).
     */
    fun rotation(id: Long): Double = realOf(id, "get_rotation", 1740695150L)

    fun setRotation(id: Long, value: Double) = memScoped {
        val radians = alloc<DoubleVar>().also { it.value = value }
        require(radians.value.isFinite()) { "Rotation must be a finite angle" }
        val args = allocArray<GDExtensionConstTypePtrVar>(1).also { it[0] = radians.ptr }
        ptrcall(id, "Node2D", "set_rotation", 373806689L, args)
    }

    fun scale(id: Long): Vector2 = vectorOf(id, "get_scale", 3341600327L)

    fun setScale(id: Long, value: Vector2) = setVector(id, "set_scale", 743155724L, value)

    fun globalPosition(id: Long): Vector2 = vectorOf(id, "get_global_position", 3341600327L)

    fun setGlobalPosition(id: Long, value: Vector2) = setVector(id, "set_global_position", 743155724L, value)

    private fun realOf(id: Long, name: String, hash: Long): Double = memScoped {
        val result = alloc<DoubleVar>()
        ptrcall(id, "Node2D", name, hash, null, result.ptr)
        result.value
    }

    /** `Vector2` is a direct slot, so its width follows the build: two floats in this pinned float32 snapshot. */
    private fun vectorOf(id: Long, name: String, hash: Long): Vector2 = memScoped {
        val value = allocArray<FloatVar>(2)
        ptrcall(id, "Node2D", name, hash, null, value)
        Vector2(value[0].toDouble(), value[1].toDouble())
    }

    private fun setVector(id: Long, name: String, hash: Long, value: Vector2) = memScoped {
        val vector = allocArray<FloatVar>(2)
        vector[0] = value.x.toFloat()
        vector[1] = value.y.toFloat()
        require(vector[0].isFinite() && vector[1].isFinite()) { "$name needs a value that fits Godot float32" }
        val args = allocArray<GDExtensionConstTypePtrVar>(1).also { it[0] = vector }
        ptrcall(id, "Node2D", name, hash, args)
    }

    fun require2D(id: Long) { objectOf(id, "Node2D") }

    fun is2D(id: Long): Boolean {
        val obj = objectOf(id, "Node")
        val tag = requireNotNull(Gd.classTag).invoke(cachedStringName("Node2D").address)
        return requireNotNull(Gd.objectCast).invoke(obj, tag) != null
    }

    /** Construct an actual NodePath Variant instead of assuming its native storage layout. */
    fun nodeAtPath(id: Long, path: String): Long? = memScoped {
        val obj = objectOf(id, "Node")
        val construct = requireNotNull(Gd.variantConstruct)
        val invoke = requireNotNull(Gd.methodBindCall)
        val toObject = requireNotNull(Gd.variantToTypeConstructor)
            .invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: error("Object Variant reader unavailable")
        val resolver = method("Node", "get_node_or_null", 2734337346L)
        val text = VariantSlot.raw(this)
        check(variantWriteString(text.pointer, path))
        text.markConstructed()
        try {
            val args = allocArray<GDExtensionConstVariantPtrVar>(1)
            args[0] = text.pointer
            val nodePath = VariantSlot.raw(this)
            val callError = alloc<GDExtensionCallError>()
            construct.invoke(GDEXTENSION_VARIANT_TYPE_NODE_PATH, nodePath.pointer, args, 1, callError.ptr)
            nodePath.markConstructed()
            try {
                check(callError.error == GDEXTENSION_CALL_OK) { "Cannot construct NodePath: $path" }
                args[0] = nodePath.pointer
                val result = VariantSlot.raw(this)
                invoke.invoke(resolver, obj, args, 1, result.pointer, callError.ptr)
                result.markConstructed()
                try {
                    check(callError.error == GDEXTENSION_CALL_OK) { "Cannot resolve NodePath: $path" }
                    val type = requireNotNull(Gd.variantGetType).invoke(result.pointer)
                    if (type == GDEXTENSION_VARIANT_TYPE_NIL) return@memScoped null
                    check(type == GDEXTENSION_VARIANT_TYPE_OBJECT)
                    val found = alloc<COpaquePointerVar>().also { it.value = null }
                    toObject.invoke(found.ptr, result.pointer)
                    found.value?.let { requireNotNull(Gd.objectGetId).invoke(it).toLong() }
                } finally { result.destroy() }
            } finally { nodePath.destroy() }
        } finally { text.destroy() }
    }

    /**
     * The generated engine table's one call entry: [name] on object [id], bound as class [type] with the compat
     * hash [hash] that the pinned `extension_api.json` reports for that pair.
     *
     * The Variant path, for the reason [EngineCall] states: the engine substitutes the default values it declares
     * for arguments this side leaves off, and every argument is a Variant, so no builtin struct layout is
     * assumed. [objectOf] with the *declaring* class is the check that a `Label` wrapper really points at a
     * Label — a wrapper is only an id, and a generated extension called on the wrong object has to fail here
     * rather than hand a `Node2D` pointer to a `Label` method bind.
     *
     * **The bind and the receiver are resolved before the return slot is carved.** `object_method_bind_call` takes
     * a `GDExtensionUninitializedVariantPtr r_return` and placement-constructs into it *unconditionally* —
     * `memnew_placement(r_return, Variant(mb->call(o, args, p_arg_count, error)))`
     * ([core/extension/gdextension_interface.cpp:1335-1348](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1335)),
     * so once the proc returns the slot holds a live Variant on every path including a call error, and exactly one
     * release is owed. Before the proc runs it holds whatever this stack frame left there. The wrong hash, the
     * wrong class and the dead receiver are all answers from [method] and [objectOf], i.e. *before* the proc, so
     * evaluating them inside the argument list — as this function did — put a throw between the allocation and the
     * construction, and the `finally` below released 32 unconstructed bytes. The slot is now
     * [VariantSlot.returnSlot] and only becomes releasable when [VariantSlot.markConstructed] records that the proc
     * ran, so a future edit that reintroduces the order costs one counted `slot_return_unconstructed` instead of an
     * unreadable crash.
     *
     * That counter is separate from the process-wide `slot_destroy_skipped` for two measured reasons. A stale-hash
     * refusal makes the engine `ERR_PRINT`, `_err_print_error` asks every language for its backtrace
     * (core/error/error_macros.cpp:126), and this binding's `debug_*` virtuals carve nine slots of their own on the
     * way — so a driver that could only read the process-wide total could not say anything about *this* slot. And
     * the release-side cells do not fire on their own: with the old order *and* the old "the next statement
     * constructs it" promise, `slot_alloc == slot_destroyed`, both refusal cells stay 0 and the engine prints
     * nothing, because `variant_destroy` over the zeros a `memScoped` frame leaves destroys a NIL
     * (logs/qoder-parity/p0-1-slot-before.log). `slot_return_carved` is the cell that names that shape, and it is
     * why the driver asserts a refusal carved *no* return slot rather than only that it released none.
     */
    fun callGenerated(
        id: Long,
        type: String,
        name: String,
        hash: Long,
        declaredArgs: Int,
        values: List<SArg>,
        allowDictionaryValueKeys: Boolean = false,
        allowDictionaryArrayKeys: Boolean = false,
        /** A mutable engine argument can be copied before its temporary Variant leaves this call. */
        afterInvocation: ((List<VariantSlot>) -> Unit)? = null,
        /** An alternate reader for a return whose raw Variant metadata must be preserved. */
        consumeRaw: ((GDExtensionConstVariantPtr) -> Unit)? = null,
        /** P2-3 — runs with the read answer while the engine's returned Variant (and any reference it holds) is alive. */
        whileAlive: ((SArg) -> Unit)? = null,
    ): SArg = memScoped {
        // Our own arity guard, because the engine's is debug-only: `call_with_variant_args_dv` checks
        // TOO_MANY/TOO_FEW inside `#ifdef DEBUG_ENABLED` (core/variant/binder_common.h:177-183, :188-194), so on a
        // release template an under-arity call indexes the bind's empty default-argument vector at -1 (:201) and
        // traps instead of answering. It runs before anything is carved, so a refusal here costs no slot at all —
        // `desktop:api_probe` M6 pins both `ret=0/0` and one `api_call_arity_refused`.
        // P5-164 — editor API outside the editor is refused by name before anything is built or looked up: in an
        // exported game the class is not registered at all (templates are built without the editor), and in a game run
        // from the editor binary the class exists but the editor singleton does not (its object resolved to id 0).
        // P5-169 — and outside the editor at all: a game run of the tools binary registers the editor classes (an
        // `EditorPlugin` can even be instantiated there) but has no editor behind them, and their binds reach for it.
        val staticCall = id == 0L && "$type.$name" in godot.api.generatedStaticCalls
        if (type in godot.api.generatedEditorClasses &&
            ((!staticCall && id == 0L) || !insideEditor || Gd.classTag?.invoke(cachedStringName(type).address) == null)) {
            KotlinScriptType.count("api_editor_refused")
            error("$type is editor API: it is available only inside the Godot editor, not in this process")
        }
        // P5-156 — a vararg bind's count arrives as `-(fixed + 1)`: at least `fixed` arguments, any number after.
        val arityOk = if (declaredArgs >= 0) values.size == declaredArgs else values.size >= -declaredArgs - 1
        if (!arityOk) {
            KotlinScriptType.count("api_call_arity_refused")
            error(
                "Godot method $type.$name declares $declaredArgs argument(s) but this call site passed " +
                    "${values.size}; the engine's own arity check is DEBUG-only, so the call is refused here"
            )
        }
        val invoke = requireNotNull(Gd.methodBindCall)
        val built = ArrayList<VariantSlot>(values.size)
        try {
            for (value in values) {
                val slot = value.build(this) ?: run {
                    KotlinScriptType.count("api_call_refused")
                    error("Godot could not call $type.$name: argument ${built.size} (${value.kind()}) cannot be written")
                }
                built.add(slot)
            }
            val args = if (built.isEmpty()) null else allocArray<GDExtensionConstVariantPtrVar>(built.size).also { array ->
                for (index in built.indices) array[index.toLong()] = built[index].pointer
            }
            val bind = method(type, name, hash)
            // P2-8 — a static bind has no receiver. Only the generated static set may ask for one, so a wrapper whose
            // id is still 0 calling an instance method is refused by `objectOf` exactly as before.
            val receiver = if (staticCall) null else objectOf(id, type)
            val result = VariantSlot.returnSlot(this)
            val callError = alloc<GDExtensionCallError>()
            val borrows = ArrayList<Long>()
            try {
                invoke.invoke(bind, receiver, args, built.size.toLong(), result.pointer, callError.ptr)
                result.markConstructed()
                check(callError.error == GDEXTENSION_CALL_OK) {
                    "Godot could not call $type.$name on object $id (engine call error ${callError.error})"
                }
                afterInvocation?.invoke(built)
                if (consumeRaw != null) {
                    consumeRaw(result.pointer)
                    SArg.Nil
                } else {
                    readSignalArgument(result.pointer, borrows, allowDictionaryValueKeys, allowDictionaryArrayKeys)
                        .also { answer -> whileAlive?.invoke(answer) }
                }
            } finally {
                if (borrows.isNotEmpty()) CallableBridge.endCall(borrows)
                result.destroy()
            }
        } finally { for (slot in built) slot.destroy() }
    }

    /** Counts an emission this layer will not report as a success, and raises the reason a driver reads back. */
    private fun refused(name: String, reason: String): Nothing {
        KotlinScriptType.count("sig_emit_refused")
        error("Godot could not emit signal $name: $reason")
    }

    /** `core/error/error_list.h:49` — the third entry of the `Error` enum, so `OK` is 0 and this is 2. */
    private const val ERR_UNAVAILABLE = 2L
    // `core/error/error_list.h:84`, the 38th entry of the enum (OK is 0).
    private const val ERR_METHOD_NOT_FOUND = 37L

    /**
     * `Object.emit_signal` is a vararg MethodBind, so the Variant path is the only one that reaches it with an
     * arity other than one — `ptrcall` reads exactly `get_argument_count()`, which for this bind is the signal
     * name alone. Every argument is a snapshot (see [SArg]): the engine copies each Variant into its own call
     * storage before the `memScoped` block below ends, so a handler that keeps the argument keeps the engine's
     * copy and never a pointer into this frame. A main-thread dispatch hook runs after the arguments are ready.
     */
    fun emitSignal(id: Long, name: String, values: List<SArg>, beforeDispatch: (() -> Unit)? = null) = memScoped {
        val invoke = requireNotNull(Gd.methodBindCall)
        val signal = VariantSlot.raw(this)
        check(variantWriteString(signal.pointer, name))
        signal.markConstructed()
        val arguments = ArrayList<VariantSlot>(values.size)
        try {
            for (value in values) {
                val slot = value.build(this) ?: run {
                    KotlinScriptType.count("sig_emit_refused")
                    error("Godot could not emit signal $name: argument ${arguments.size} (${value.kind()}) cannot be written")
                }
                arguments.add(slot)
            }
            if (!MainThread.isCurrent()) {
                // P5-6 (matrix 6.7) — off the main thread the engine refuses `emit_signalp` on a node in the tree
                // ("The caller thread can't call the function `emit_signalp()` on this node. Use `call_deferred()`",
                // logs/qoder-parity/p5-6-thread-signal-before.log), and running the connections on a worker would be
                // wrong for a resource too. The emission is queued instead: `call_deferred` is the engine's
                // thread-safe entry (MessageQueue), and the main thread delivers it with these same arguments.
                if (!KotlinScriptType.declaresSignal(id, name)) refused(name, "no script on this node declares it")
                val method = VariantSlot.raw(this)
                check(variantWriteString(method.pointer, "emit_signal"))
                method.markConstructed()
                try {
                    val deferredArgs = allocArray<GDExtensionConstVariantPtrVar>(values.size + 2)
                    deferredArgs[0] = method.pointer
                    deferredArgs[1] = signal.pointer
                    for (index in arguments.indices) deferredArgs[(index + 2).toLong()] = arguments[index].pointer
                    val result = VariantSlot.raw(this)
                    val error = alloc<GDExtensionCallError>()
                    invoke.invoke(method("Object", "call_deferred", 3400424181L), objectOf(id), deferredArgs,
                        (values.size + 2).toLong(), result.pointer, error.ptr)
                    result.markConstructed()
                    result.destroy()
                    check(error.error == GDEXTENSION_CALL_OK) { "Godot could not queue signal $name from a worker thread" }
                    KotlinScriptType.count("sig_emit_deferred")
                } finally { method.destroy() }
                return@memScoped
            }
            val args = allocArray<GDExtensionConstVariantPtrVar>(values.size + 1)
            args[0] = signal.pointer
            for (index in arguments.indices) args[(index + 1).toLong()] = arguments[index].pointer
            val bind = method("Object", "emit_signal", 4047867050L)
            // Not `objectOf(id, "Node")`: `emit_signalp` is an `Object` method and a script attached to a
            // `Resource` emits the same way a node does, so the cast would be the binding inventing a
            // restriction the engine does not have.
            val receiver = objectOf(id)
            val result = VariantSlot.raw(this)
            val error = alloc<GDExtensionCallError>()
            try {
                beforeDispatch?.invoke()
                invoke.invoke(bind, receiver, args, (values.size + 1).toLong(), result.pointer, error.ptr)
                result.markConstructed()
                try {
                    check(error.error == GDEXTENSION_CALL_OK) { "Godot could not emit signal $name" }
                    when (variantReadInt(result.pointer)) {
                        // OK — at least one connection took the emission.
                        0L -> KotlinScriptType.count("sig_emits")
                        // `ERR_UNAVAILABLE` (`core/error/error_list.h:49`, the third entry of the enum, so 2) is
                        // what the engine answers for a declared signal with no connections yet, because
                        // `SignalData` only exists after the first `connect` — and for a signal nobody declared
                        // at all. The declaration list is the only thing that separates the two, and an
                        // unlistened signal is not an error.
                        ERR_UNAVAILABLE -> if (KotlinScriptType.declaresSignal(id, name)) {
                            KotlinScriptType.count("sig_emit_quiet")
                        } else {
                            refused(name, "no script on this node declares it")
                        }
                        // Matrix 6.11 — `ERR_METHOD_NOT_FOUND` (37) is `emit_signalp`'s answer when a *connected
                        // handler* failed (core/object/object.cpp:1370-1386): the engine has already called every
                        // other connection and printed that one's failure. The emission itself happened, so the
                        // emitter carries on — as GDScript's `emit_signal` and C#'s `EmitSignal` both only return
                        // the code. Throwing here made one failing listener abort the emitting Kotlin method.
                        ERR_METHOD_NOT_FOUND -> KotlinScriptType.count("sig_emit_handler_failed")
                        else -> refused(name, "the engine answered error ${variantReadInt(result.pointer)}")
                    }
                } finally { result.destroy() }
            } finally {
                for (slot in arguments) slot.destroy()
            }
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

    fun child(id: Long, index: Long, includeInternal: Boolean): Long = memScoped {
        require(index in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()) { "Node.getChild index must fit int32" }
        val number = alloc<LongVar>().also { it.value = index }
        val internal = alloc<UByteVar>().also { it.value = if (includeInternal) 1u else 0u }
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

/**
 * P5-6 — the thread the extension was initialised on, which is the engine's main thread (GDExtension initialisation
 * runs there). Compared through `pthread_self`, rendered as text so the comparison is the same on every target's
 * `pthread_t` representation (a pointer on Apple, an integer elsewhere).
 */
internal object MainThread {
    private var recorded = ""

    fun record() {
        recorded = platform.posix.pthread_self().toString()
    }

    fun isCurrent(): Boolean = recorded.isEmpty() || platform.posix.pthread_self().toString() == recorded
}
