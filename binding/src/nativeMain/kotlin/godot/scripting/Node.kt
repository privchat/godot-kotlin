package godot.scripting

import godot.api.NodeInternalMode
import godot.binding.NodeAccess

@Target(AnnotationTarget.FUNCTION)
annotation class Signal

/**
 * An interned engine name — the Kotlin spelling of Godot's `StringName`.
 *
 * The value a script holds is the **text**; the interning happens at the boundary in both directions, because
 * a `StringName`'s identity lives in the engine's name table and this binding has no reason to keep a second
 * one. Equality is therefore text equality, which is what the engine compares too (`StringName` hashes its
 * contents), and a name that only differs by case stays different — Godot does not fold case.
 *
 * It exists as a declared type because a name and a string are not the same thing to Godot: an `AnimationPlayer`
 * track name, a node name, a signal name and a `PropertyPath` element are all `StringName`s, and a script that
 * hands one back as a `String` gets a `TYPE_STRING` Variant where the receiver asked for `TYPE_STRING_NAME`.
 */
class StringName(val text: String) {
    override fun equals(other: Any?): Boolean = other is StringName && other.text == text

    override fun hashCode(): Int = text.hashCode()

    override fun toString(): String = text
}

/**
 * Any live engine object, by id — the base every wrapper in this file hangs off.
 *
 * The declared type a script uses when it does not care about the class: an inventory of mixed `Resource`s, a
 * list of hit candidates from several queries, a dictionary of name → whatever owns it. C# reaches the same
 * thing with `Godot.GodotObject`, and the class test is the engine's own: an element is accepted because
 * `ObjectDB` answers for its id, not because a Kotlin type says so.
 *
 * The wrapper is a **borrow**, exactly like [Node] and [RefCounted]: it carries an id, re-validates it on every
 * access, and keeps nothing alive. [asNode] and its siblings are the runtime form of a downcast, and answer null
 * for an object that is gone or is not of that class.
 */
open class GodotObject : GodotScript() {
    /** False once the engine object is gone. A wrapper never keeps its object alive. */
    open val isAlive: Boolean get() = NodeAccess.isAlive(instanceId)

    /** The engine class, e.g. `LabelSettings` — the answer Godot gives, not the declared Kotlin type. */
    open val className: String get() = NodeAccess.classNameOf(instanceId)

    /** The same object as a [Node], or null when it is gone or is not a Node. */
    fun asNodeOrNull(): Node? =
        if (NodeAccess.isNode(instanceId)) Node().also { it.instanceId = instanceId } else null

    /** [asNodeOrNull] for the class a script actually wants, with the message a debugger reads. */
    fun asNode(): Node = asNodeOrNull() ?: error("Godot object $instanceId is not a Node")

    /** The same object as a [Node2D], or null when it is gone or is not a Node2D. */
    fun asNode2DOrNull(): Node2D? =
        if (NodeAccess.isNode2D(instanceId)) Node2D().also { it.instanceId = instanceId } else null

    fun asNode2D(): Node2D = asNode2DOrNull() ?: error("Godot object $instanceId is not a Node2D")

    /** The same object as a [RefCounted], or null when it is gone or is not reference counted. */
    fun asRefCountedOrNull(): RefCounted? =
        if (NodeAccess.isRefCounted(instanceId)) RefCounted.wrap(instanceId) else null

    /**
     * [asRefCountedOrNull] with the ownership question made explicit: the answer owns **nothing**. Downcasting
     * through this wrapper does not take a reference, which is why a `List<GodotObject>` of resources hands the
     * engine's array the same one-reference-per-element contract a `List<RefCounted>` does.
     */
    fun asRefCounted(): RefCounted =
        asRefCountedOrNull() ?: error("Godot object $instanceId is not RefCounted")

    /**
     * Matrix 1.5 — a reference-counted value read by property path (`get_indexed`), owned by [owner]'s script
     * instance: C#'s `(AnimationNodeStateMachinePlayback)tree.Get("parameters/playback")`. The generic
     * `getIndexed` refuses a RefCounted answer because nothing would own its reference; this takes one for [owner],
     * exactly as a typed getter such as `getWorld2d(owner)` does, and [RefCounted.release] gives it back early.
     * Answers null for a NIL value; a value that is not an object is refused by name.
     */
    fun getRef(path: String, owner: GodotScript): RefCounted? =
        godot.binding.EngineCall.ownedRef(owner, instanceId, "Object", "get_indexed", 4006125091L, 1,
            godot.binding.nodePathSArg(NodePath(path)))?.let { (id, ticket) ->
            RefCounted().also { value -> value.instanceId = id; value.referenceTicket = ticket }
        }

    /**
     * Reads metadata while retaining a top-level RefCounted object or Callable for [owner]'s script instance.
     * Owning results can be released early. Ordinary objects are still borrowed and plain Variant values are copied.
     */
    fun getOwnedMeta(owner: GodotScript, name: StringName, default: Any? = null): Any? =
        godot.binding.EngineCall.ownedVariant(owner, instanceId, "Object", "get_meta", 3990617847L, 2,
            godot.binding.SArg.Name(name.text), godot.binding.variantSArg(default))

    internal companion object {
        /** A borrowed wrapper for any live object id — the shape every read channel hands out. */
        fun wrap(id: Long): GodotObject = GodotObject().also { it.instanceId = id }
    }
}

/** A borrowed engine node. The ID is resolved on each access; this wrapper never owns the node. */
open class Node : GodotObject() {
    companion object {}

    open fun _ready() {}
    open fun _enter_tree() {}
    open fun _exit_tree() {}
    open fun _process(delta: Double) {}
    /** P2-11 — the physics step; the engine dispatches it like `_process` (node.cpp's GDVIRTUAL probe). */
    open fun _physics_process(delta: Double) {}

    /**
     * The node's name in the tree. Godot sanitises characters it cannot represent, so reading the name
     * back after [setName] reports what the tree actually holds.
     */
    var name: String
        get() = NodeAccess.nameOf(instanceId)
        set(value) = NodeAccess.setName(instanceId, value)

    /** The scene path of this node, e.g. `/root/Main/Player`. */
    val path: String get() = NodeAccess.pathOf(instanceId)

    val childCount: Long get() = NodeAccess.childCount(instanceId)

    /** The parent, or null for an unparented node — the state a freshly created object is in. */
    val parent: Node? get() = NodeAccess.parent(instanceId)?.let { Node().also { wrapped -> wrapped.instanceId = it } }

    val isInsideTree: Boolean get() = NodeAccess.isInsideTree(instanceId)

    val isNodeReady: Boolean get() = NodeAccess.isNodeReady(instanceId)

    fun setProcess(enabled: Boolean) = NodeAccess.setProcess(instanceId, enabled)

    // Resolve the current script on each borrow. The generated holder is per file,
    // whereas its user object carries the actual Kotlin inheritance hierarchy.
    @PublishedApi
    internal fun attachedScript(): GodotScript? {
        if (!NodeAccess.isAlive(instanceId)) return null
        return godot.binding.KotlinScriptType.instanceState(instanceId)?.scriptUser
    }

    /** Borrow the live Kotlin script, including a derived script, without acquiring ownership. */
    inline fun <reified T : GodotScript> asScriptOrNull(): T? = attachedScript() as? T

    inline fun <reified T : GodotScript> getScriptNodeOrNull(path: String): T? =
        getNodeOrNull(path)?.asScriptOrNull<T>()

    inline fun <reified T : GodotScript> getScriptNodeOrNull(path: NodePath): T? =
        getScriptNodeOrNull<T>(path.path)

    /** The existing getNode path error is preserved. A wrong or absent script throws ClassCastException. */
    inline fun <reified T : GodotScript> getScriptNode(path: String): T =
        getNode(path).asScriptOrNull<T>() ?: throw ClassCastException("Incompatible Kotlin script at $path")

    inline fun <reified T : GodotScript> getScriptNode(path: NodePath): T = getScriptNode<T>(path.path)

    /** Non-internal children use Godot's signed indices, including -1 for the last child. */
    inline fun <reified T : GodotScript> getScriptChildOrNull(index: Long): T? {
        val count = childCount
        if (index < -count || index >= count) return null
        return getChild(index).asScriptOrNull<T>()
    }

    inline fun <reified T : GodotScript> getScriptChild(index: Long): T =
        getChild(index).asScriptOrNull<T>() ?: throw ClassCastException("Incompatible Kotlin script at child $index")

    fun getChild(index: Long): Node = getChild(index, includeInternal = false)

    /** With [includeInternal], the index includes the internal front and back groups. */
    fun getChild(index: Long, includeInternal: Boolean): Node =
        Node().also { it.instanceId = NodeAccess.child(instanceId, index, includeInternal) }

    fun getChild2D(index: Long): Node2D = getChild2D(index, includeInternal = false)

    fun getChild2D(index: Long, includeInternal: Boolean): Node2D = Node2D().also {
        it.instanceId = NodeAccess.child(instanceId, index, includeInternal)
        NodeAccess.require2D(it.instanceId)
    }

    /** Makes [child] a child of this node and hands Godot ownership of it. The child must be inside the caller's thread. */
    fun addChild(child: Node) = addChild(child, false, NodeInternalMode.DISABLED)

    fun addChild(child: Node, internalMode: NodeInternalMode) = addChild(child, false, internalMode)

    /** Allows a readable generated name and placement in an internal child group. */
    fun addChild(child: Node, forceReadableName: Boolean, internalMode: NodeInternalMode = NodeInternalMode.DISABLED) {
        require(internalMode == NodeInternalMode.DISABLED || internalMode == NodeInternalMode.FRONT ||
            internalMode == NodeInternalMode.BACK) { "Invalid Godot Node.InternalMode: ${internalMode.value}" }
        NodeAccess.addChild(instanceId, child.instanceId, forceReadableName, internalMode.value)
    }

    /** Removes [child] from this node without freeing it; the caller owns it again. */
    fun removeChild(child: Node) = NodeAccess.removeChild(instanceId, child.instanceId)

    /**
     * Deletes this node and its children now. A node that is still in the tree removes itself during
     * deletion, so this is safe on a child of a live parent; calling it twice raises
     * "Godot object ... is no longer alive" rather than touching freed memory.
     */
    fun free() = NodeAccess.destroy(instanceId)

    /** Defers deletion to the end of the current frame, which is what Godot wants inside `_process`. */
    fun queueFree() = NodeAccess.queueFree(instanceId)

    fun getNodeOrNull(path: String): Node? = NodeAccess.nodeAtPath(instanceId, path)?.let { id ->
        Node().also { it.instanceId = id }
    }

    fun getNode(path: String): Node = getNodeOrNull(path) ?: error("Node path does not exist: $path")

    fun getNodeOrNull(path: NodePath): Node? = getNodeOrNull(path.path)

    fun getNode(path: NodePath): Node = getNode(path.path)

    /** Returns null for a missing path or a node whose native type is not Node2D. */
    fun getNode2DOrNull(path: String): Node2D? = NodeAccess.nodeAtPath(instanceId, path)?.let { id ->
        if (NodeAccess.is2D(id)) Node2D().also { it.instanceId = id } else null
    }

    fun getNode2D(path: String): Node2D = getNode2DOrNull(path) ?: error("Node2D path does not exist or has wrong type: $path")
}

data class Vector2(val x: Double, val y: Double) {
    operator fun plus(other: Vector2) = Vector2(x + other.x, y + other.y)
    operator fun minus(other: Vector2) = Vector2(x - other.x, y - other.y)
    operator fun times(scale: Double) = Vector2(x * scale, y * scale)
    fun length(): Double = kotlin.math.sqrt(x * x + y * y)
}

/**
 * The engine's own chain is `Node2D : CanvasItem : Node`, and the wrapper has to sit on it: `CanvasItem` is a
 * generated wrapper holding 108 members, so deriving from `Node` directly hid every one of them from this class and
 * its 50 descendants (P5-312). `visible` is deliberately not redeclared here — the inherited `CanvasItem.visible`
 * reads and writes the same `is_visible`/`set_visible` pair this wrapper used to call by hand.
 */
open class Node2D : godot.api.CanvasItem() {
    var position: Vector2
        get() = NodeAccess.position(instanceId)
        set(value) = NodeAccess.setPosition(instanceId, value)

    var globalPosition: Vector2
        get() = NodeAccess.globalPosition(instanceId)
        set(value) = NodeAccess.setGlobalPosition(instanceId, value)

    var scale: Vector2
        get() = NodeAccess.scale(instanceId)
        set(value) = NodeAccess.setScale(instanceId, value)

    /** Rotation in radians; the engine normalises the angle, so read it back rather than assume it. */
    var rotation: Double
        get() = NodeAccess.rotation(instanceId)
        set(value) = NodeAccess.setRotation(instanceId, value)
}

/**
 * Engine-side object creation for Kotlin game code.
 *
 * Everything produced here is unparented, so the caller owns it: either [Node.addChild] it — after which
 * the parent frees it with the rest of the tree — or [Node.free]/[Node.queueFree] it yourself. A wrapper
 * never owns what it wraps, which is why the returned object outlives nothing but the engine's own
 * reference; dropping the Kotlin wrapper does not release the node.
 */
object Godot {
    /**
     * Creates an instance of the Godot class [className] (`"Node2D"`, `"Sprite2D"`, `"Label"`, …).
     *
     * The promise is the return type, so a class that is not a `Node` fails here with a Kotlin error — unknown,
     * abstract and non-exposed classes included. `"Object"` is the case worth naming: `ClassDB.instantiate` builds
     * it happily, and a `Node` wrapper over it would turn every `addChild`/`get_child`/`free` into a ptrcall
     * against a hash the object does not have, surfacing far from the call that made the mistake. Reference counted
     * answers belong to [instantiateRef], which is the only path that can take the reference
     * `ClassDB.instantiate` hands to its Variant before that Variant dies; a non-Node, non-RefCounted class has no
     * factory here at all until the complete API adds one that returns a [GodotObject].
     */
    fun instantiate(className: String): Node {
        val id = NodeAccess.construct(className)
        val created = if (NodeAccess.is2D(id)) Node2D() else Node()
        created.instanceId = id
        return created
    }

    /**
     * Creates a reference counted object (`"Resource"`, `"LabelSettings"`, `"Gradient"`, …) and answers a
     * wrapper that owns its first reference on behalf of [owner] — the script instance calling this.
     *
     * The ownership is why [owner] is required: the binding has no garbage collector, so a reference taken by
     * user code needs a declared lifetime, and "until the instance that took it dies" is the one the engine can
     * actually honour. Pass `this` from inside a script method. Use [RefCounted.release] to give it back sooner.
     */
    fun instantiateRef(className: String, owner: GodotScript): RefCounted {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = NodeAccess.constructRef(className)
        val ticket = try {
            godot.binding.OwnedRefs.register(owner, id)
        } catch (failure: Throwable) {
            godot.binding.RefCountBridge.pointerOf(id)?.let { godot.binding.RefCountBridge.release(it) }
            throw failure
        }
        val created = RefCounted.wrap(id)
        created.referenceTicket = ticket
        return created
    }

    /** [instantiate] for the classes a 2D game spawns; deletes the object again when it turns out not to be a Node2D. */
    fun instantiate2D(className: String): Node2D {
        val id = NodeAccess.construct(className)
        if (!NodeAccess.is2D(id)) {
            NodeAccess.destroy(id)
            error("$className is not a Node2D")
        }
        return Node2D().also { it.instanceId = id }
    }

    /**
     * Whether the engine still has the object this id names — the answer `ObjectDB` gives, without a wrapper.
     * A driver needs it because 4.8-beta2's GDScript `is_instance_valid()` takes a Variant and returns false
     * for anything that is not an OBJECT, so an `InstanceID` integer always reads as dead.
     */
    fun isAlive(id: Long): Boolean = NodeAccess.isAlive(id)

    /**
     * A [GodotObject] wrapper for any engine object by instance id — C#'s `GodotObject.InstanceFromId`, with the
     * same promise and no more: the wrapper borrows, resolves the id on every access, and answers a dead one as
     * `isAlive == false` rather than touching memory.
     *
     * No class test happens here, which is the point: an id is the engine's own name for an object, and what it
     * *is* (`asNodeOrNull`, `asRefCountedOrNull`, `className`) is the caller's question to ask. A script that
     * already knows the class should use the class'd read instead of paying for a runtime cast it could have
     * declared.
     */
    fun objectOf(id: Long): GodotObject = GodotObject.wrap(id)

    /**
     * Connects a Kotlin closure to [signal] on [target] and answers the connection id for [disconnect].
     *
     * The closure becomes an engine `Callable`, so GDScript and the scene's Connections panel see a normal
     * connection; `emit_signal` reaches it through the same guarded entry as [callConnection]. Two rules come
     * with it:
     *  * the closure is owned by [owner]'s script instance — when that instance is freed its connections are
     *    disconnected, which is what makes "the node that connected dies before the node that emits" safe;
     *  * the closure is a *borrow* of nothing: it captures Kotlin values, so a captured wrapper reads its engine
     *    object by id at call time and refuses if that object is gone.
     *
     * Handlers take the one Long argument the typed signal layer emits (`@Signal fun damaged(amount: Long)`);
     * [connectArgs] is the version for every other shape, including GDScript's own signals.
     *
     * [target] is unclassed because `Object::connect` is: a signal lives on whatever declares it, and a scripted
     * `Resource` emits one exactly as a node does. C# spells the same reach `GodotObject.Connect`.
     */
    fun connect(target: GodotObject, signal: String, owner: GodotScript, handler: (Long) -> Unit): Long {
        godot.binding.OwnedRefs.requireOwner(owner)
        return godot.binding.CallableBridge.connect(target.instanceId, signal, owner.instanceId, handler)
    }

    /**
     * Connects a closure that reads the emission itself, and answers the connection id for [disconnect].
     *
     * This is the half that makes an *engine* signal reachable: `Node2D.mouse_entered` has no arguments,
     * `Area2D.body_entered` has one `Node`, and a `GDScript` signal a scene declares can carry anything. Nothing
     * here checks the arity — the connection is made by name, so there is no declaration to check against, and
     * `Object::emit_signalp` forwards whatever the emitter passed. The handler asks for each argument through
     * [SignalArgs], and a wrong-shaped read is refused at that getter.
     *
     * Same ownership rules as [connect]: the closure dies with [owner]'s script instance, and the arguments are
     * snapshots taken before the handler runs, so they stay readable after the emission returns.
     */
    fun connectArgs(target: GodotObject, signal: String, owner: GodotScript, handler: (SignalArgs) -> Unit): Long {
        godot.binding.OwnedRefs.requireOwner(owner)
        return godot.binding.CallableBridge.connectArgs(target.instanceId, signal, owner.instanceId, handler)
    }

    /** Gives up a connection made by [connect]. Answers false for an id this process never had or already dropped. */
    fun disconnect(connection: Long): Boolean = godot.binding.CallableBridge.disconnect(connection)

    /** Whether Godot's own connection list still holds this connection. */
    fun isConnected(connection: Long): Boolean = godot.binding.CallableBridge.isConnected(connection)

    /**
     * Invokes a stored connection now, from Kotlin — the shape of a deferred callback (a timer, a queued event)
     * without a `Callable` crossing the boundary as an argument. An id whose owner is gone is refused, never called.
     */
    fun callConnection(connection: Long, value: Long): Boolean =
        godot.binding.CallableBridge.call(connection, value)

    /**
     * [callConnection] for a connection made by [connectArgs]: the same guarded entry, with an argument list
     * instead of one `Long`. A value this binding cannot write (a container, a `Callable`) is refused with a
     * message naming the index and counted as `sig_emit_refused` — the snapshots are built before the handler
     * runs, so a refusal never leaves a half-read emission in the handler's hands.
     */
    fun callConnectionArgs(connection: Long, vararg values: Any?): Boolean =
        godot.binding.CallableBridge.callValues(
            connection,
            values.mapIndexed { index, value -> godot.binding.signalArgumentAt(value, "connection $connection", index) },
        )

    /**
     * A stable main-thread callable for an unbound method reference, e.g. Player::onPressed.
     * Repeated requests on this script share the same registration until release or detach.
     * Disconnect before explicit release. Use makeCallableArgs for independent closures.
     */
    fun <T : GodotScript> methodCallable(owner: T, method: kotlin.reflect.KFunction1<T, Unit>): Callable =
        owner.methodCallback(method) {
            godot.binding.CallableBridge.makeMethodHandout(owner.instanceId, method.name, 0) { method(owner) }
        }

    /** One Godot INT argument, e.g. Godot.methodCallable(this, Player::onDamage). */
    fun <T : GodotScript> methodCallable(owner: T, method: kotlin.reflect.KFunction2<T, Long, Unit>): Callable =
        owner.methodCallback(method) {
            godot.binding.CallableBridge.makeMethodHandout(owner.instanceId, method.name, 1) { method(owner, it.long(0)) }
        }

    /**
     * Builds a `Callable` out of a Kotlin closure and answers a wrapper that GDScript can hold.
     *
     * This is the outgoing half of the `Callable` boundary type: a script returns one, the caller stores it in a
     * variable, connects it to some other node's signal or calls it three frames later, and every one of those
     * reaches [handler] through the same guarded entry a connection uses. [label] only names the boundary error
     * site (`Callable.<label>` in `boundary_sites`).
     *
     * Like a connection, the callable belongs to [owner]'s script instance: when that instance dies the closure is
     * unregistered, and a GDScript variable still holding it gets an invalid callable whose `call()` is refused —
     * never a call into a dead Kotlin object. Use [Callable.release] to give it back sooner.
     */
    fun makeCallable(owner: GodotScript, label: String = "callable", handler: (Long) -> Unit): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = godot.binding.CallableBridge.makeHandout(owner.instanceId, label, handler)
        if (id < 0) error("could not build a Callable for $label")
        return Callable.ofHandout(id)
    }

    /**
     * An action for `EditorContextMenuPlugin` in the FileSystem dock. The engine calls it with the modern
     * context dictionary. The snapshot and owner rules are the same as for the menu's listing callback
     * and [makeCallable], respectively.
     */
    fun makeFileSystemMenuCallable(
        owner: GodotScript,
        label: String = "filesystem-menu",
        handler: (FileSystemMenuContext) -> Unit,
    ): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = godot.binding.CallableBridge.makeFileSystemMenuHandout(owner.instanceId, label, handler)
        if (id < 0) error("could not build a FileSystem menu Callable for $label")
        return Callable.ofHandout(id)
    }

    /**
     * An owner-scoped action for the Scene Tree dock's modern context menu. The engine's original selection is
     * checked at activation. If a node is no longer usable, the action is skipped for the entire selection.
     */
    fun makeSceneTreeMenuCallable(
        owner: GodotScript,
        label: String = "scene-tree-menu",
        handler: (SceneTreeMenuContext) -> Unit,
    ): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = godot.binding.CallableBridge.makeSceneTreeMenuHandout(owner.instanceId, label, handler)
        if (id < 0) error("could not build a Scene Tree menu Callable for $label")
        return Callable.ofHandout(id)
    }

    /** An owner-scoped Script Editor code menu action. Activation for a different or closed tab is ignored. */
    fun makeScriptCodeMenuCallable(
        owner: GodotScript,
        label: String = "script-code-menu",
        handler: (ScriptCodeMenuContext) -> Unit,
    ): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = godot.binding.CallableBridge.makeScriptCodeMenuHandout(owner.instanceId, label, handler)
        if (id < 0) error("could not build a Script Editor code menu Callable for $label")
        return Callable.ofHandout(id)
    }

    /** An owner-scoped action for scene tabs, script documents or FileSystem creation. */
    fun makeEditorPathMenuCallable(
        owner: GodotScript,
        label: String = "editor-path-menu",
        handler: (EditorPathMenuContext) -> Unit,
    ): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = godot.binding.CallableBridge.makeEditorPathMenuHandout(owner.instanceId, label, handler)
        if (id < 0) error("could not build an editor path menu Callable for $label")
        return Callable.ofHandout(id)
    }

    /**
     * An owner-scoped action for a canvas hit or Inspector property. A stale target, or a canvas click with no
     * hit to identify its scene, is ignored. The canvas metadata remains available to the listing callback.
     */
    fun makeEditorObjectMenuCallable(
        owner: GodotScript,
        label: String = "editor-object-menu",
        handler: (EditorObjectMenuContext) -> Unit,
    ): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = godot.binding.CallableBridge.makeEditorObjectMenuHandout(owner.instanceId, label, handler)
        if (id < 0) error("could not build an editor object menu Callable for $label")
        return Callable.ofHandout(id)
    }

    /**
     * [makeCallable] for a closure that reads the arguments GDScript gives it.
     *
     * A handout is callable-shaped, not signal-shaped: whoever holds it decides the arity, so a GDScript caller
     * can `callable.call()`, `callable.callv([…])`, or connect it to a signal with any declaration and each of
     * those reaches [handler] with the emission read as a snapshot.
     */
    fun makeCallableArgs(owner: GodotScript, label: String = "callable", handler: (SignalArgs) -> Unit): Callable {
        godot.binding.OwnedRefs.requireOwner(owner)
        val id = godot.binding.CallableBridge.makeHandoutArgs(owner.instanceId, label, handler)
        if (id < 0) error("could not build a Callable for $label")
        return Callable.ofHandout(id)
    }
}
