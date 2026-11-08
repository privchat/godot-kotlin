package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * Matrix 3.1 — the `ResourceFormatSaver` for `.kt`, so the editor's "New Script" dialog can create a Kotlin script.
 *
 * `ScriptCreateDialog::_create_new` asks the language for `make_template(...)` and then calls
 * `ResourceSaver::save(script, "res://…/x.kt")` (editor/script/script_create_dialog.cpp:369-397); with no saver that
 * call fails and the dialog reports "Could not create script in filesystem". The text written is the script object's
 * own source ([scriptSourceOf]): the template for a new script, the `.kt` its table came from for a bound one.
 *
 * It writes **two** files: the project path the editor asked for, and the same file name in the build input
 * directory (`godot_kotlin/build/source_dir`, default `res://../binding/src/scripts/kotlin`) — the directory the
 * compiler reads and the deployment check compares against — so a new script is part of the next build and the two
 * copies never disagree. A path outside `res://scripts/` is refused: that directory is where the build deploys
 * sources, and a `.kt` anywhere else would never be compiled.
 *
 * Added to `ResourceSaver` only in the editor; a running game never saves source.
 */
internal object KotlinFormatSaverType {
    const val CLASS_NAME = "KotlinFormatSaver"
    const val PARENT_NAME = "ResourceFormatSaver"

    var handle: NativeClassHandle? = null
        private set
    private var ownedSaver: GDExtensionObjectPtr? = null
    var saves = 0L
        private set
    var refusals = 0L
        private set

    fun register(): Boolean {
        val classHandle = registerNativeClass(
            className = CLASS_NAME,
            parentClass = PARENT_NAME,
            create = staticCFunction(::saverCreate),
            free = staticCFunction(::saverFree),
            recreate = staticCFunction(::saverRecreate),
            virtuals = listOf(
                NativeVirtual("_save", staticCFunction(::gdVirtualSaverSave)),
                NativeVirtual("_recognize", staticCFunction(::gdVirtualSaverRecognize)),
                NativeVirtual("_get_recognized_extensions", staticCFunction(::gdVirtualSaverExtensions)),
                NativeVirtual("_recognize_path", staticCFunction(::gdVirtualSaverRecognizePath)),
            ),
        ) ?: run {
            report("KotlinFormatSaver class registration failed")
            return false
        }
        handle = classHandle
        return true
    }

    fun start(): Boolean {
        if (ownedSaver != null) return true
        val name = handle?.nameRef?.address ?: return false
        val saver = Gd.constructObject3?.invoke(name) ?: return false
        if (!changeSaver("add_resource_format_saver", 362894272L, saver)) {
            RefCountBridge.release(saver)
            return false
        }
        ownedSaver = saver
        report("Kotlin resource saver started (editor)")
        return true
    }

    /**
     * P5-7 (NEXT_TODO line 56) — the P2-12 rule for the saver: a `KotlinFormatSaver` user code created and left in
     * `ResourceSaver` would be released after this class is gone, through a destructor ClassDB no longer has (measured:
     * exit 139, logs/qoder-parity/p5-7-leaked-saver-before.log). Before the class goes, every live saver other than
     * the extension's own is taken out of `ResourceSaver` and named.
     */
    private val liveSavers = LinkedHashSet<SaverState>()
    var objectsCreated = 0L
        private set
    var objectsFreed = 0L
        private set
    var objectsReclaimed = 0L
        private set

    fun noteCreated(state: SaverState) = withBindingLock { liveSavers.add(state); objectsCreated++ }

    fun noteFreed(state: SaverState) = withBindingLock { liveSavers.remove(state); objectsFreed++ }

    private fun reclaimUserSavers() {
        val stranded = withBindingLock { liveSavers.mapNotNull { it.objectPtr }.filter { it != ownedSaver } }
        for (saver in stranded) {
            val removed = changeSaver("remove_resource_format_saver", 3373026878L, saver)
            withBindingLock { objectsReclaimed++ }
            report("WARNING: a KotlinFormatSaver created by user code was still registered at shutdown; " +
                "removed it from ResourceSaver before unregistering the class (removed=$removed)")
        }
    }

    fun unregister() {
        reclaimUserSavers()
        ownedSaver?.let { saver ->
            if (changeSaver("remove_resource_format_saver", 3373026878L, saver)) {
                ownedSaver = null
                RefCountBridge.release(saver)
                report("Kotlin resource saver stopped: saves=$saves refused=$refusals")
            }
        }
        val survivors = withBindingLock { liveSavers.size }
        report("Kotlin resource savers at shutdown: created=$objectsCreated freed=$objectsFreed reclaimed=$objectsReclaimed")
        if (survivors > 0) {
            report("ERROR: $survivors KotlinFormatSaver object(s) are still referenced after shutdown removal; " +
                "their last release will run after the class is gone")
        }
        handle?.let { unregisterNativeClass(it.className) }
        handle = null
    }

    private fun changeSaver(method: String, hash: Long, saver: GDExtensionObjectPtr): Boolean {
        val singleton = Gd.globalGetSingleton?.invoke(cachedStringName("ResourceSaver").address) ?: return false
        val bind = Gd.getMethodBind?.invoke(
            cachedStringName("ResourceSaver").address, cachedStringName(method).address, hash,
        ) ?: return false
        val call = Gd.methodBindPtrcall ?: return false
        memScoped {
            val objectSlot = alloc<COpaquePointerVar>().also { it.value = saver }
            val front = alloc<UByteVar>().also { it.value = 1u }
            val args = allocArray<GDExtensionConstTypePtrVar>(2)
            args[0] = objectSlot.ptr
            args[1] = front.ptr
            call.invoke(bind, singleton, args, null)
        }
        return true
    }

    fun noteSave(ok: Boolean) = withBindingLock { if (ok) saves++ else refusals++ }
}

internal class SaverState {
    /** P5-7 — the engine object this state belongs to, so shutdown can find the savers still registered. */
    var objectPtr: GDExtensionObjectPtr? = null
}

/** P5-16 — a saver object that outlived the old library (hot reload) gets a state from the new one. */
private fun saverRecreate(userdata: COpaquePointer?, objectPtr: GDExtensionObjectPtr?): GDExtensionClassInstancePtr? {
    val state = SaverState()
    state.objectPtr = objectPtr
    KotlinFormatSaverType.noteCreated(state)
    return StableRef.create(state).asCPointer()
}

private fun saverCreate(userdata: COpaquePointer?, notifyPostinitialize: GDExtensionBool): GDExtensionObjectPtr? {
    val state = SaverState()
    val created = createWithParent(
        parent = KotlinFormatSaverType.PARENT_NAME,
        className = KotlinFormatSaverType.CLASS_NAME,
        state = state,
        notifyPostinitialize = notifyPostinitialize,
    )
    if (created != null) {
        state.objectPtr = created
        KotlinFormatSaverType.noteCreated(state)
    }
    return created
}

private fun saverFree(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    val ref = instance.asStableRef<SaverState>()
    KotlinFormatSaverType.noteFreed(ref.get())
    ref.dispose()
}

/** The `Object*` inside a `Ref<Resource>` argument slot (its first and only member). */
private fun refArgObject(slot: GDExtensionConstTypePtr?): GDExtensionObjectPtr? =
    slot?.reinterpret<COpaquePointerVar>()?.pointed?.value

private fun isKotlinScript(objectPtr: GDExtensionObjectPtr?): Boolean {
    if (objectPtr == null) return false
    return NodeAccess.isClassOf(NodeAccess.idOf(objectPtr), "KotlinScript")
}

private fun gdVirtualSaverRecognize(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writeBoolSlot(rRet, isKotlinScript(refArgObject(args?.get(0))))

private fun gdVirtualSaverRecognizePath(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writeBoolSlot(rRet, isKotlinScript(refArgObject(args?.get(0))) && stringFromSlot(args?.get(1))?.endsWith(".kt") == true)

private fun gdVirtualSaverExtensions(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    if (isKotlinScript(refArgObject(args?.get(0)))) writePackedStrings(rRet, listOf("kt"))
}

private const val ERR_FILE_BAD_PATH = 9L
private const val ERR_FILE_CANT_WRITE = 13L
private const val ERR_UNAVAILABLE = 2L

/** `Error _save(Ref<Resource>, String path, int flags)`. */
private fun gdVirtualSaverSave(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    val script = refArgObject(args?.get(0))
    val path = stringFromSlot(args?.get(1)) ?: ""
    val text = if (isKotlinScript(script)) scriptSourceOf(script) else null
    val result = when {
        text == null -> ERR_UNAVAILABLE
        !path.startsWith("res://scripts/") || !path.endsWith(".kt") || path.substringAfter("res://scripts/").contains('/') ->
            ERR_FILE_BAD_PATH
        else -> {
            val project = godot.api.ProjectSettings.globalizePath(path)
            val input = buildInputDirectory() + "/" + path.substringAfterLast('/')
            if (writeTextFile(input, text) && writeTextFile(project, text)) 0L else ERR_FILE_CANT_WRITE
        }
    }
    KotlinFormatSaverType.noteSave(result == 0L)
    report("save $path result=$result")
    writeIntSlot(rRet, result)
}

/** The build input directory, canonical. */
internal fun buildInputDirectory(): String {
    val configured = godot.api.ProjectSettings.getSetting("godot_kotlin/build/source_dir", "")?.toString().orEmpty()
    val dir = if (configured.isNotEmpty()) godot.api.ProjectSettings.globalizePath(configured)
        else godot.api.ProjectSettings.globalizePath("res://") + "../binding/src/scripts/kotlin"
    return normalizePath(dir)
}

/**
 * `a/b/../c/./d/` → `a/c/d`, textually. `realpath` would also resolve links but does not exist on every target this
 * library builds for (P4-4: MinGW), and the paths this layer canonicalises are project-relative `..` joins.
 */
internal fun normalizePath(path: String): String {
    val unified = path.replace('\\', '/')
    val absolute = unified.startsWith("/")
    val drive = Regex("^[A-Za-z]:").find(unified)?.value
    val body = if (drive != null) unified.substring(drive.length) else unified
    val parts = ArrayList<String>()
    for (part in body.split('/')) {
        when {
            part.isEmpty() || part == "." -> {}
            part == ".." && parts.isNotEmpty() && parts.last() != ".." -> parts.removeAt(parts.size - 1)
            else -> parts.add(part)
        }
    }
    return (drive ?: "") + (if (absolute || drive != null) "/" else "") + parts.joinToString("/")
}

internal fun writeTextFile(path: String, text: String): Boolean {
    val file = platform.posix.fopen(path, "wb") ?: return false
    try {
        val bytes = text.encodeToByteArray()
        if (bytes.isEmpty()) return true
        val written = bytes.usePinned { pinned ->
            platform.posix.fwrite(pinned.addressOf(0), 1u, bytes.size.convert(), file)
        }
        return written.toLong() == bytes.size.toLong()
    } finally {
        platform.posix.fclose(file)
    }
}
