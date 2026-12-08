// Generated-API driver for scene/api_probe.gd (B4 — the table the pinned dump emitted has to run).
//
// Everything below is written against `godot.api`: the classes, properties and methods `:generateEngineApi` emitted
// from `godot-api/4.8-beta3/extension_api.json`. The build-time half is already believed — `verifyEngineApi` says
// the 43 hand-written triples match the dump and the generator reads that same file. The open question is whether a
// *running* Godot answers those triples: whether `(Label, get_text, 201670096)` resolves to a real `MethodBind` on a
// real Label, whether a `float` property comes back as a `Double` instead of a refusal, whether an enum-shaped
// property crosses as the engine's own INT, and whether an answer this binding cannot name fails loudly.
//
// Each case parents what it creates under the script's own node and answers the values it read back; the driver then
// reads the **same** properties through GDScript (`node.wait_time`, `node.text`). That split is the point: a Kotlin
// write that never reached the engine would otherwise read back exactly what this side wrote, and only the engine's
// own channel can say the `MethodBind` really ran.
//
//   * [api_stats] — what this binary claims its surface is, for `dev.py` to compare with
//     `logs/development/api-coverage.json`. A dylib built from a different table than the report describes is the
//     failure mode worth catching automatically.
//   * [api_timer], [api_label], [api_control] — the three shapes a game writes: a `Double` property pair, a `String`
//     pair plus enum-valued ones, and an inherited member reached through a subclass wrapper (`tooltip_text` is
//     Control's, read here through a `Panel` and through a `Label`). `Timer.start(time_sec)` and
//     `Control.has_theme_font_size_override(…)` are the generated *call* half, with the engine's own defaults
//     transcribed into Kotlin parameters. [api_flags] is the same `Timer` bool group with nothing else touching the
//     object, because the three bool getters (and the three setters) share one hash each in the dump.
//   * [api_tree] — members generated onto the hand-written `Node` wrapper as extensions, plus the first generated
//     member that answers an object (`get_parent`; a Variant holds no reference on a node, so the id is all the
//     engine gives).
//   * [api_resource] — `Resource`'s own properties on a reference this instance owns, returned to GDScript as a
//     declared `RefCounted` so the driver reads `resource_name` from the engine side. `duplicate()` is not generated,
//     and that refusal is why.
//   * [api_object] — the `Object` members every wrapper inherits, including the argument the reserved-name rule had
//     to rename (`is_class(class)` → `isClass(arg0)`).
//   * [api_wrong_class], [api_dead_object], [api_stale_triple], [api_type_mismatch] — the four refusals: a generated
//     `Label` member called on a Timer, a member read through an id whose object is gone, a hash the pinned engine
//     has no bind for, and a reader whose declared type the engine did not answer. The first two are guards every
//     generated call passes through; the last two are written by hand at the call site because the generator cannot
//     emit a stale triple — which is the claim being tested.
//   * [slot_read], [slot_stale_hash], [slot_engine_refused], [slot_arity_refused] — the same refusals stripped to
//     one generated call each, so the driver can measure the Variant return slot around them. Those four cases
//     above create, name and parent nodes as they go; a slot delta taken around them would be the sum of
//     everything they touched.
//
// Ownership: every node is parented under this script's own node, so the scene owns it and the driver frees it; the
// one reference counted object is released by [api_resource_release] before the tail ledger reads.
//
// One spelling difference worth stating, because a C# reader would not expect it: the members of a class the
// generator does **not** own (`Node`, `Node2D`, `RefCounted`, `Object`) are emitted as Kotlin *extensions* on the
// hand-written wrapper, and Kotlin reaches an extension declared in another package only through an import — hence
// the `godot.api.*` line below. A generated class (`Label`, `Control`, `Timer`, `Resource`, `CanvasItem`) holds its
// own members, so reaching one through a variable of that type needs nothing.
package test.project

import godot.api.*
import godot.binding.EngineCall
import godot.binding.SArg
import godot.binding.SlotLedger
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.GridMapReplace
import godot.scripting.findGridMapEditorPlugin
import godot.scripting.replaceSelectedGridMapCells

class ApiStore : Node2D() {
    var resourceHeld: RefCounted? = null

    fun kotlin_state(): String = "script=ApiStore"

    fun api_engine_defaults(translation: Translation, body: godot.scripting.RID, joint: godot.scripting.RID): String {
        val message = StringName("welcome")
        translation.addMessage(message, StringName("默认译文"))
        translation.addMessage(message, StringName("菜单译文"), StringName("menu"))
        val names = translation.getMessage(message).text == "默认译文" &&
            translation.getMessage(message, StringName("menu")).text == "菜单译文"

        val regex = requireNotNull(RegEx.createFromString(this, "([A-Z]+)([0-9]+)"))
        val match = requireNotNull(regex.search(this, "x AB12 y"))
        val groups = match.getString() == "AB12" && match.getString(2L) == "12" &&
            match.getStart() == 2L && match.getEnd() == 6L
        match.release()
        regex.release()

        PhysicsServer2D.jointMakePin(joint, godot.scripting.Vector2(2.0, 3.0), body)
        val pinned = PhysicsServer2D.jointGetType(joint) == PhysicsServer2D.JointType.PIN
        return "names=$names groups=$groups pinned=$pinned"
    }

    fun api_optional_callables(
        mesh: NavigationMesh, geometry: NavigationMeshSourceGeometryData3D, root: Node,
        spawner: MultiplayerSpawner, multiplayer: SceneMultiplayer,
    ): String {
        NavigationServer3D.parseSourceGeometryData(mesh, geometry, root)
        val omitted = geometry.hasData()
        val spawn = requireNotNull(spawner.getSpawnFunction(this))
        val auth = requireNotNull(multiplayer.getAuthCallback(this))
        spawner.setSpawnFunction(spawn)
        multiplayer.setAuthCallback(auth)
        spawner.setSpawnFunction(null)
        multiplayer.setAuthCallback(null)
        val cleared = spawner.getSpawnFunction(this) == null && multiplayer.getAuthCallback(this) == null
        val copied = spawn.isValid() && auth.isValid()
        val spawnReleased = spawn.release()
        val authReleased = auth.release()
        return "omitted=$omitted cleared=$cleared copied=$copied released=${spawnReleased && authReleased}"
    }

    fun api_dynamic_object_properties(label: Label, settings: LabelSettings, printable: Node): String {
        val text = StringName("text")
        val setting = StringName("label_settings")
        label.setPropertyValue(text, "property through Object")
        val textOk = label.getPropertyValue(text) == "property through Object" && label.text == "property through Object"
        label.setPropertyValue(setting, settings)
        val refused = runCatching { label.getPropertyValue(setting) }.exceptionOrNull()
            ?.message?.contains("RefCounted inside a Variant") == true
        val reference = label.getRef(setting.text, this)
        val retained = reference?.ownsReference == true && reference.instanceId == settings.instanceId
        label.setPropertyValue(setting, null)
        val cleared = label.getPropertyValue(setting) == null && reference?.isAlive == true
        reference?.release()
        val released = reference?.ownsReference == false
        val printed = printable.engineString() == "ObjectVirtuals(asked=1)"
        return "text=$textOk refused=$refused retained=$retained cleared=$cleared released=$released printed=$printed"
    }

    fun api_graph_connections(graphId: Long): Boolean {
        val graph = GraphEdit.wrap(graphId)
        val edge = godot.scripting.GraphConnection(StringName("Source"), 0L, StringName("Target"), 0L, true)
        graph.connections = listOf(edge)
        if (graph.connections != listOf(edge) || graph.getConnectionList().size != 1) return false
        val tooWide = edge.copy(toPort = Int.MAX_VALUE.toLong() + 1L)
        val rejected = runCatching { graph.connections = listOf(edge, tooWide) }.exceptionOrNull()
        return rejected is IllegalArgumentException && graph.connections == listOf(edge)
    }

    fun api_clear_graph_connections(graphId: Long): Boolean {
        val graph = GraphEdit.wrap(graphId)
        graph.connections = emptyList()
        return graph.connections.isEmpty()
    }

    fun api_await_tween(tween: Tween, gate: godot.scripting.GodotSignal): Long =
        tween.tweenAwait(this, gate)?.instanceId ?: 0L

    fun api_packed_rows(navigationId: Long, gltfId: Long, pointerId: Long): Boolean {
        val navigation = godot.scripting.GodotObject.wrap(navigationId).asNavigationMeshSourceGeometryData2D()
        val gltf = godot.scripting.GodotObject.wrap(gltfId).asGLTFState()
        val property = godot.scripting.GodotObject.wrap(pointerId).asGLTFObjectModelProperty()
        val outline = listOf(
            godot.scripting.Vector2(0.0, 0.0), godot.scripting.Vector2(3.0, 0.0), godot.scripting.Vector2(0.0, 4.0),
        )
        val extra = outline.reversed()
        val buffers = listOf(listOf(0L, 127L, 255L), emptyList())
        val pointers = listOf(listOf("nodes", "0"), listOf("materials", "1"))

        navigation.setTraversableOutlines(emptyList())
        if (navigation.getTraversableOutlines().isNotEmpty()) return false
        navigation.appendTraversableOutlines(listOf(outline))
        if (navigation.getTraversableOutlines() != listOf(outline)) return false
        navigation.setTraversableOutlines(listOf(outline, extra))
        gltf.setBuffers(buffers)
        property.setJsonPointers(pointers)
        return navigation.getTraversableOutlines() == listOf(outline, extra) &&
            gltf.getBuffers() == buffers && property.getJsonPointers() == pointers
    }

    fun api_array_rows(meshId: Long, importerId: Long, oggId: Long): Boolean {
        val mesh = ArrayMesh.wrap(meshId)
        val importer = ImporterMesh.wrap(importerId)
        val ogg = OggPacketSequence.wrap(oggId)
        val vertices = listOf(
            godot.scripting.Vector3(0.0, 0.0, 0.0),
            godot.scripting.Vector3(2.0, 0.0, 0.0),
            godot.scripting.Vector3(0.0, 3.0, 0.0),
        )
        val surface = MutableList<Any?>(Mesh.ArrayType.MAX.value.toInt()) { null }
        surface[Mesh.ArrayType.VERTEX.value.toInt()] = godot.scripting.PackedArray.vector3(vertices)
        val blended = surface.toMutableList()
        blended[Mesh.ArrayType.VERTEX.value.toInt()] = godot.scripting.PackedArray.vector3(vertices.reversed())
        surface[Mesh.ArrayType.INDEX.value.toInt()] = godot.scripting.PackedArray.int32(listOf(0L, 1L, 2L, 0L, 1L, 2L))
        val lodIndices = listOf(0L, 1L, 2L)
        val lods = mapOf(2.5 to godot.scripting.PackedArray.int32(lodIndices))

        mesh.addSurfaceFromArrays(Mesh.PrimitiveType.TRIANGLES, surface, lods = lods)
        val serverMesh = RenderingServer.meshCreate()
        val serverLod = try {
            RenderingServer.meshAddSurfaceFromArrays(serverMesh, RenderingServer.PrimitiveType.TRIANGLES, surface, lods = lods)
            meshHasLod(serverMesh)
        } finally {
            RenderingServer.freeRid(serverMesh)
        }
        importer.addBlendShape("Morph")
        importer.addSurface(Mesh.PrimitiveType.TRIANGLES, surface, listOf(blended), lods, name = "Kotlin surface")
        val lodRefused = runCatching {
            importer.addSurface(Mesh.PrimitiveType.TRIANGLES, surface, listOf(blended), mapOf(true to lods.values.first()))
        }.exceptionOrNull()
        ogg.setPacketData(emptyList())
        if (ogg.getPacketData().isNotEmpty()) return false
        val bytes = listOf(0L, 127L, 255L)
        ogg.setPacketData(listOf(listOf(godot.scripting.PackedArray.bytes(bytes)), emptyList()))
        val refused = runCatching { ogg.setPacketData(listOf(listOf(Any()))) }.exceptionOrNull()
        val cycle = mutableListOf<Any?>()
        cycle.add(cycle)
        val cycleRefused = runCatching { ogg.setPacketData(listOf(cycle)) }.exceptionOrNull()
        return mesh.getSurfaceCount() == 1L && meshHasLod(mesh.getRid()) && serverLod &&
            importer.getSurfaceCount() == 1L &&
            importer.getSurfaceBlendShapeArrays(0, 0).firstOrNull() == vertices.reversed() &&
            importer.getSurfaceLodCount(0) == 1L && importer.getSurfaceLodSize(0, 0) == 2.5 &&
            importer.getSurfaceLodIndices(0, 0) == lodIndices &&
            lodRefused?.message == "Unsupported mesh LOD Dictionary key" &&
            ogg.getPacketData() == listOf(listOf(bytes), emptyList()) &&
            refused?.message == "Array row contains an unsupported Variant" &&
            cycleRefused?.message == refused?.message
    }

    fun api_debug_scalar_key_preview(): Boolean {
        val mixedKeys = linkedMapOf<Any?, Long>(
            null to 6L, false to 7L, 0L to 8L, 0.0 to 9L, true to 10L,
            1L to 11L, 1.0 to 12L, 1.5f to 13L, 1.0000000000000002 to 14L,
        )
        val floatAliases = linkedMapOf<Any, Long>(1.5f to 1L, 1.5 to 2L)
        val zeroAliases = linkedMapOf(0.0 to 1L, -0.0 to 2L)
        val nanKey = mapOf(Double.NaN to 3L)
        val infiniteKey = mapOf(Double.POSITIVE_INFINITY to 4L)
        return mixedKeys.size == 9 && floatAliases.size == 2 && zeroAliases.size == 2 &&
            nanKey.size == 1 && infiniteKey.size == 1
    }

    private fun meshHasLod(rid: godot.scripting.RID): Boolean {
        if (RenderingServer.meshGetSurfaceCount(rid) != 1L) return false
        val rows = RenderingServer.meshGetSurface(rid, 0)["lods"] as? List<*>
        val row = rows?.singleOrNull() as? Map<*, *> ?: return false
        return row["edge_length"] == 2.5 && (row["index_data"] as? List<*>)?.size == 6
    }

    fun api_typed_dictionaries(graphId: Long, textureId: Long): Boolean {
        val graph = GraphEdit.wrap(graphId)
        val texture = DPITexture.wrap(textureId)
        val red = godot.scripting.Color(1.0, 0.0, 0.0)
        val blue = godot.scripting.Color(0.0, 0.0, 1.0)
        val white = godot.scripting.Color(1.0, 1.0, 1.0)
        val black = godot.scripting.Color(0.0, 0.0, 0.0)
        val replacements = mapOf(red to blue, white to black)
        val names = mapOf(2L to "Output", -7L to "Input")

        // Godot's plain setter can store an untyped dictionary. The new typed view must reject the wrong entries.
        val refused = runCatching { graph.typeNames }.exceptionOrNull()?.message
        graph.typeNames = emptyMap()
        texture.colorMap = emptyMap()
        if (graph.typeNames.isNotEmpty() || texture.colorMap.isNotEmpty()) return false
        graph.typeNames = names
        texture.colorMap = replacements
        return refused?.contains("incompatible types") == true &&
            graph.typeNames == names && texture.colorMap == replacements
    }

    fun api_grid_map_editor_boundary(): Boolean = findGridMapEditorPlugin() == null

    // P5-343 — the replacement entry is editor-only as well, and it refuses on its own guard rather than letting the
    // engine see an editor call from a game process.
    fun api_grid_map_replace_boundary(): Boolean = replaceSelectedGridMapCells(0L, 1L).let {
        it is GridMapReplace.Refused && it.reason == "not-editor-main-thread"
    }

    /**
     * P5-343 — coexistence with other native plugins, read through the engine's own bookkeeping instead of a private
     * registry: the manager lists the extension manifests the process loaded (`gdextension_manager.cpp:243-249`, which
     * returns the map keys the loader inserted at `:157`), a project's *other* GDExtensions are in the same list, and
     * asking for a path already in that map answers `ALREADY_LOADED` before the library is touched (`:135-137`). The
     * repeat request is only ever made for a path the manager itself named, so this loads nothing.
     */
    fun api_extension_coexistence(): String {
        val manager = Engine.getSingleton(this, StringName("GDExtensionManager"))?.asGDExtensionManagerOrNull()
            ?: return "count=0 distinct=0 ours=false asked=false repeat=-1 others=0 clean=true no-manager=true"
        val loaded = manager.getLoadedExtensions()
        val ours = loaded.firstOrNull { it.endsWith("godot_kotlin.gdextension") }
        val asked = ours?.let { manager.isExtensionLoaded(it) } == true
        val repeat = ours?.let { manager.loadExtension(it).value } ?: -1L
        val already = repeat == GDExtensionManager.LoadStatus.ALREADY_LOADED.value
        val clean = loaded.distinct().size == loaded.size && (ours == null || (asked && already))
        return "count=${loaded.size} distinct=${loaded.distinct().size} ours=${ours != null} asked=$asked " +
            "repeat=$repeat others=${loaded.count { it != ours }} clean=$clean"
    }

    fun api_editor_static_boundary(): Boolean =
        runCatching { EditorInspector.getPropertyClipboard() }.exceptionOrNull()?.message
            ?.startsWith("EditorInspector is editor API") == true

    // P2-3 — a reference counted *return* from a generated call: `Resource.duplicate(owner, deep)` takes the answer's
    // reference while the engine's returned Variant is alive and registers it to this instance.
    private var duplicateSource: RefCounted? = null
    private var duplicated: Resource? = null

    fun api_duplicate(name: String): String {
        val source = Godot.instantiateRef("Resource", this)
        duplicateSource = source
        val original = source.asResource()
        original.resourceName = name
        val copy = original.duplicate(this) ?: return "copy=null"
        duplicated = copy
        return "copy_name=" + copy.resourceName + " distinct=" + (copy.instanceId != original.instanceId) +
            " owns=" + copy.ownsReference + " refs=" + copy.referenceCount
    }

    /** Read on a later frame: the copy has to have outlived the call that produced it. */
    fun api_duplicate_later(): String {
        val copy = duplicated ?: return "none"
        return "alive=" + Godot.isAlive(copy.instanceId) + " name=" + copy.resourceName + " refs=" + copy.referenceCount
    }

    /** Gives both references back; the copy had only this one, so releasing it frees it. */
    fun api_duplicate_release(): String {
        val copy = duplicated ?: return "none"
        val id = copy.instanceId
        val died = copy.release()
        duplicated = null
        duplicateSource?.release()
        duplicateSource = null
        return "died=" + died + " alive=" + Godot.isAlive(id) + " again=" + copy.release()
    }

    /** The generated table's own description of itself, from inside the running binary. */
    fun api_stats(): String = engineApiStatsLine()

    /** `Timer` — a `float` pair, three `bool` pairs, the enum-valued `process_callback`, and a generated call. */
    fun api_timer(seconds: Double, one_shot: Boolean, callback: Long): String {
        val timer = Godot.instantiate("Timer").asTimer()
        timer.name = "ProbeTimer"
        addChild(timer)
        timer.waitTime = seconds
        timer.oneShot = one_shot
        timer.autostart = true
        timer.processCallback = Timer.TimerProcessCallback(callback)
        // The three bools are read *before* the start/stop pair, because `Timer::stop()` writes
        // `autostart = false` ([scene/main/timer.cpp:129-133](file:///Users/brian/projects/MMORPG/godot/scene/main/timer.cpp#L129)) —
        // the engine's own rule, which the first api_probe run mistook for a channel disagreement. The post-`stop()`
        // read is here for the same reason in the other direction: the driver's engine-side read happens after the
        // stop, so the two channels only line up if Kotlin reads the same cleared flag.
        val flags = " one_shot=" + timer.oneShot + " autostart=" + timer.autostart + " paused=" + timer.paused
        timer.start(-1.0)
        val answer = "wait=" + timer.waitTime + flags + " callback=" + timer.processCallback +
            " stopped=" + timer.isStopped() + " left_positive=" + (timer.timeLeft > 0.0)
        timer.stop()
        return answer + " stopped_after=" + timer.isStopped() + " autostart_after_stop=" + timer.autostart
    }

    /**
     * The three `bool` properties of one Timer, written and read back with nothing else touching the object, under a
     * name the driver can reach.
     *
     * `is_one_shot`, `has_autostart` and `is_paused` share one hash in the dump (the hash covers the signature, and
     * all three are `bool get()`), and their setters share another, so a bind that resolved by hash instead of by
     * name would show up as a *pair* of properties agreeing. One call cannot catch every pair — three bools hold
     * two distinct values at most — so the driver runs two complementary patterns and compares each against the
     * engine's own property read. [api_timer] cannot answer this on its own: its `stop()` clears `autostart`
     * through the engine's own rule, which is a change of value, not a wrong bind.
     */
    fun api_flags(one_shot: Boolean, autostart: Boolean, paused: Boolean, slot: Long): String {
        val timer = Godot.instantiate("Timer").asTimer()
        timer.name = "ProbeFlagTimer" + slot
        addChild(timer)
        timer.oneShot = one_shot
        timer.autostart = autostart
        timer.paused = paused
        return "one_shot=" + timer.oneShot + " autostart=" + timer.autostart + " paused=" + timer.paused
    }

    /** `Label` — the property an over-broad name harvest used to delete, plus an INT/enum round trip. */
    /**
     * P2-4 — generated engine members whose arguments, returns and properties are math structs: three properties
     * written and read back, a method whose second argument comes from the dump's default, and two getters.
     */
    fun api_math(): String {
        val label = Godot.instantiate("Label").asLabel()
        label.name = "ProbeMathLabel"
        addChild(label)
        label.customMinimumSize = godot.scripting.Vector2(64.0, 16.0)
        label.pivotOffset = godot.scripting.Vector2(2.5, -1.0)
        label.modulate = godot.scripting.Color(1.0, 0.5, 0.25, 0.75)
        label.setSize(godot.scripting.Vector2(120.0, 40.0))
        return "min=" + label.customMinimumSize + " pivot=" + label.pivotOffset + " modulate=" + label.modulate +
            " size=" + label.getSize() + " rect=" + label.getRect() + " xf=" + label.getGlobalTransform()
    }

    /**
     * P2-5 — members of the classes this batch added to the generated surface, on real instances: game nodes added
     * to the tree (written here, read back by GDScript through the engine), and two resources owned by this instance.
     */
    fun api_classes(): String {
        val sprite = Godot.instantiate("Sprite2D").asSprite2D()
        sprite.name = "ProbeSprite"
        addChild(sprite)
        sprite.centered = false
        sprite.flipH = true
        sprite.offset = godot.scripting.Vector2(3.0, -4.0)
        sprite.hframes = 4
        sprite.frame = 2
        val camera = Godot.instantiate("Camera2D").asCamera2D()
        camera.name = "ProbeCamera"
        addChild(camera)
        camera.zoom = godot.scripting.Vector2(2.0, 0.5)
        val area = Godot.instantiate("Area2D").asArea2D()
        area.name = "ProbeArea"
        addChild(area)
        area.monitoring = false
        val button = Godot.instantiate("Button").asButton()
        button.name = "ProbeButton"
        addChild(button)
        button.text = "Go"
        button.toggleMode = true
        val layer = Godot.instantiate("CanvasLayer").asCanvasLayer()
        layer.name = "ProbeLayer"
        addChild(layer)
        layer.layer = 7
        val player = Godot.instantiate("AudioStreamPlayer").asAudioStreamPlayer()
        player.name = "ProbeAudio"
        addChild(player)
        player.volumeDb = -6.0
        val anim = Godot.instantiate("AnimationPlayer").asAnimationPlayer()
        anim.name = "ProbeAnim"
        addChild(anim)
        anim.speedScale = 1.5
        val settings = Godot.instantiateRef("LabelSettings", this)
        val labelSettings = settings.asLabelSettings()
        labelSettings.fontSize = 22
        labelSettings.outlineSize = 3
        val texture = Godot.instantiateRef("ImageTexture", this)
        val width = texture.asTexture2D().getWidth()
        val answer = "sprite=" + sprite.flipH + "/" + sprite.offset + "/" + sprite.frame + " zoom=" + camera.zoom +
            " monitoring=" + area.monitoring + " button=" + button.text + "/" + button.toggleMode +
            " layer=" + layer.layer + " volume=" + player.volumeDb + " speed=" + anim.speedScale +
            " font=" + labelSettings.fontSize + "/" + labelSettings.outlineSize + " texture_width=" + width
        settings.release()
        texture.release()
        return answer
    }

    /** P2-6 — enum-typed arguments and an enum (`Error`) return through generated members. */
    fun api_enums(): String {
        val panel = Godot.instantiate("Control").asControl()
        panel.name = "ProbeEnumPanel"
        addChild(panel)
        panel.setOffset(Side.LEFT, 12.0)
        panel.setAnchor(Side.RIGHT, 1.0) // keepOffset/pushOppositeAnchor from the dump's defaults
        val source = Godot.instantiateRef("Resource", this)
        val target = Godot.instantiateRef("Resource", this)
        source.asResource().resourceName = "enum-source"
        val error = target.asResource().copyFromResource(source.asResource())
        val copied = target.asResource().resourceName
        source.release()
        target.release()
        return "offset=" + panel.getOffset(Side.LEFT) + " error=" + error + " copied=" + copied
    }

    /** P2-7 — NodePath and Packed-array arguments, returns and properties through generated members. */
    fun api_packed(): String {
        val panel = Godot.instantiate("Control").asControl()
        panel.name = "ProbePackedPanel"
        addChild(panel)
        panel.setFocusNeighbor(Side.LEFT, godot.scripting.NodePath("../ProbeEnumPanel"))
        val label = Godot.instantiate("Label").asLabel()
        label.name = "ProbePackedLabel"
        addChild(label)
        label.tabStops = listOf(10.0, 24.5)
        val themeRef = Godot.instantiateRef("Theme", this)
        val theme = themeRef.asTheme()
        theme.setColor(StringName("font_color"), StringName("Label"), godot.scripting.Color(1.0, 0.0, 0.0))
        theme.setColor(StringName("outline_color"), StringName("Label"), godot.scripting.Color(0.0, 1.0, 0.0))
        val colors = theme.getColorList("Label").sorted()
        themeRef.release()
        return "neighbor=" + panel.getFocusNeighbor(Side.LEFT) + " path_ends=" + panel.getPath().path.endsWith("/ProbePackedPanel") +
            " has=" + hasNode(godot.scripting.NodePath("ProbeEnumPanel")) + " tabs=" + label.tabStops +
            " colors=" + colors
    }

    /** P2-8 — Variant arguments/returns (meta round trip of several shapes) and two static binds. */
    fun api_variant(): String {
        val holder = Godot.instantiate("Node")
        holder.name = "ProbeVariantHolder"
        addChild(holder)
        holder.setMeta(StringName("n"), 42L)
        holder.setMeta(StringName("d"), 2.5)
        holder.setMeta(StringName("s"), "text")
        holder.setMeta(StringName("v"), godot.scripting.Vector2(1.0, -1.0))
        holder.setMeta(StringName("l"), listOf(1L, 2L, 3L))
        holder.setMeta(StringName("o"), holder)
        val read = listOf("n", "d", "s", "v", "l").joinToString(" ") { key ->
            val value = holder.getMeta(StringName(key))
            key + "=" + value + ":" + (value?.let { it::class.simpleName } ?: "null")
        }
        val self = (holder.getMeta(StringName("o")) as? godot.scripting.GodotObject)?.instanceId == holder.instanceId
        val missing = holder.getMeta(StringName("absent"), "fallback")
        val id = Resource.generateSceneUniqueId()
        val mid = Tween.interpolateValue(0.0, 10.0, 0.5, 1.0, Tween.TransitionType.LINEAR, Tween.EaseType.IN)
        return read + " self=" + self + " missing=" + missing + " uid_len=" + id.length + " tween=" + mid
    }

    /** P2-9 — the singletons, the scene tree, a physics body, a shape, a 3D node, and a resource loaded for this owner. */
    fun api_singletons(): String {
        val previous = Engine.timeScale
        Engine.timeScale = 0.75
        val scale = Engine.timeScale
        Engine.timeScale = previous
        val tree = getTree() ?: return "no tree"
        val root = tree.getRoot()
        val body = Godot.instantiate("CharacterBody2D").asCharacterBody2D()
        body.name = "ProbeBody"
        addChild(body)
        body.velocity = godot.scripting.Vector2(30.0, 0.0)
        val collided = body.moveAndSlide()
        val shapeRef = Godot.instantiateRef("RectangleShape2D", this)
        val shape = shapeRef.asRectangleShape2D()
        shape.size = godot.scripting.Vector2(8.0, 4.0)
        val spatial = Godot.instantiate("Node3D").asNode3D()
        spatial.name = "ProbeSpatial"
        addChild(spatial)
        spatial.position = godot.scripting.Vector3(1.0, 2.0, 3.0)
        val loaded = ResourceLoader.load(this, "res://icon.svg")
        val answer = "scale=" + scale + " frames_ok=" + (Engine.getFramesDrawn() >= 0) + " editor=" + Engine.isEditorHint() +
            " os=" + OS.getName() + " ticks_ok=" + (Time.getTicksMsec() > 0) +
            " action=" + InputMap.hasAction(StringName("ui_accept")) + "/" + Input.isActionPressed(StringName("ui_accept")) +
            " nodes_ok=" + (tree.getNodeCount() > 2) + " root=" + root?.getName()?.text +
            " floor=" + body.isOnFloor() + " collided=" + collided + " velocity=" + body.velocity + " shape=" + shape.size +
            " spatial=" + spatial.position + " icon=" + (loaded != null) + "/" + (loaded?.ownsReference) +
            "/" + ResourceLoader.exists("res://icon.svg")
        loaded?.release()
        shapeRef.release()
        return answer
    }

    /** P2-14 — generated enum constants, whose values the driver compares with GDScript's own names. */
    // P5-29 — typed engine enums: a bitfield combines and tests flags, a value class compares by value, and a typed
    // property write is what the engine reads back.
    // P5-40 — three more singletons: an engine monitor, a physics-server body created, set, read and freed, and a
    // rendering-server canvas item created and freed — each compared with GDScript's own answer by the driver.
    fun api_more_singletons(): String {
        val objects = Performance.getMonitor(Performance.Monitor.OBJECT_COUNT).toLong()
        val body = PhysicsServer2D.bodyCreate()
        PhysicsServer2D.bodySetMode(body, PhysicsServer2D.BodyMode.KINEMATIC)
        val mode = PhysicsServer2D.bodyGetMode(body)
        PhysicsServer2D.freeRid(body)
        val item = RenderingServer.canvasItemCreate()
        val itemValid = item.id != 0L
        RenderingServer.freeRid(item)
        return "objects=$objects body=${body.id != 0L} mode=$mode item=$itemValid"
    }

    // Matrix 1.2 (P5-137) — container arguments of generated members: a Dictionary (Time), a typed RID array (a ray
    // query's exclusions), a typed String array (CodeEdit), an untyped Array (Object.callv).
    fun api_container_arguments(): String {
        val unix = Time.getUnixTimeFromDatetimeDict(mapOf("year" to 2026L, "month" to 11L, "day" to 6L,
            "hour" to 12L, "minute" to 0L, "second" to 0L))
        val body = PhysicsServer2D.bodyCreate()
        val query = requireNotNull(PhysicsRayQueryParameters2D.create(this, godot.scripting.Vector2(0.0, 0.0),
            godot.scripting.Vector2(10.0, 0.0), 1L, listOf(body)))
        val excluded = query.exclude
        val code = Godot.instantiate("CodeEdit").asCodeEdit()
        code.setCodeCompletionPrefixes(listOf(".", "("))
        val prefixes = code.getCodeCompletionPrefixes().size
        val label = Godot.instantiate("Label").asLabel()
        label.callv(StringName("set_text"), listOf("via callv"))
        val answer = "unix=$unix excluded=${excluded.size}/${excluded.firstOrNull()?.id == body.id} " +
            "prefixes=$prefixes text=${label.text}"
        code.free()
        label.free()
        query.release()
        PhysicsServer2D.freeRid(body)
        return answer
    }

    // Matrix 1.2/1.3 (P5-144) — container *properties* of generated wrappers, on objects the driver made: an untyped
    // Array (Label's bidi options), a typed NodePath array (Control accessibility), a typed RID array (a ray query's
    // exclusions), a Dictionary read and rewritten (CodeEdit's brace pairs), and a read-only Dictionary (RegExMatch
    // names). Negative: a Map with a non-String key has no Variant spelling and is refused before the call, leaving
    // the engine's value as it was; a wrongly typed element is the engine's to reject (the driver compares with the
    // same write from GDScript).
    fun api_container_properties(labelId: Long, controlId: Long, queryId: Long, codeId: Long, body: godot.scripting.RID): String {
        val label = godot.scripting.GodotObject.wrap(labelId).asLabel()
        label.structuredTextBidiOverrideOptions = listOf("en", 3L)
        val control = godot.scripting.GodotObject.wrap(controlId).asControl()
        control.accessibilityControlsNodes = listOf(godot.scripting.NodePath("../Peer"), godot.scripting.NodePath("Child"))
        val query = godot.scripting.GodotObject.wrap(queryId).asPhysicsRayQueryParameters2D()
        query.exclude = listOf(body)
        val code = godot.scripting.GodotObject.wrap(codeId).asCodeEdit()
        val before = code.autoBraceCompletionPairs.keys.map { it.toString() }.sorted().joinToString(",")
        code.autoBraceCompletionPairs = mapOf("<" to ">")
        val refused = runCatching { code.autoBraceCompletionPairs = mapOf(1L to ">") }.exceptionOrNull()?.message
        val after = code.autoBraceCompletionPairs.entries.joinToString(",") { "${it.key}${it.value}" }
        val regex = requireNotNull(RegEx.createFromString(this, "(?<word>[a-z]+)-(?<num>\\d+)"))
        val match = requireNotNull(regex.search(this, "id abc-42"))
        val names = match.names.entries.map { "${it.key}=${it.value}" }.sorted().joinToString(",")
        val answer = "options=${label.structuredTextBidiOverrideOptions} nodes=${control.accessibilityControlsNodes.map { it.path }} " +
            "exclude=${query.exclude.size}/${query.exclude.firstOrNull()?.id == body.id} " +
            "pairs_before=$before pairs_after=$after refused=${refused != null} names=$names"
        match.release()
        regex.release()
        return answer
    }

    // Indexed properties bind a single slot. The same parameterized accessors remain available for arbitrary slots.
    fun api_indexed_properties(cameraId: Long, lightId: Long): String {
        val camera = godot.scripting.GodotObject.wrap(cameraId).asCamera2D()
        val light = godot.scripting.GodotObject.wrap(lightId).asOmniLight3D()
        camera.limitLeft = -125L
        camera.setLimit(Side.RIGHT, 375L)
        light.omniRange = 9.5
        light.omniAttenuation = 0.75
        return "camera=${camera.getLimit(Side.LEFT)}/${camera.limitRight} " +
            "light=${light.omniRange}/${light.omniAttenuation}"
    }

    fun api_pin_mesh_after_clear(holderId: Long): Long {
        val holder = godot.scripting.GodotObject.wrap(holderId).asMeshInstance3D()
        val owned = holder.getMesh(this) ?: return 0L
        if (!owned.ownsReference) return 0L
        holder.setMesh(null)
        return owned.instanceId
    }

    // Matrix 1.2/1.3 (P5-145) — reference counted properties through their accessors: a texture set on a Sprite2D and
    // read back as an owned reference (released here), a mesh set and then cleared with `null`, and the texture
    // cleared in a second call so the driver can show, with a weakref, that nothing on this side kept it alive.
    fun api_refcounted_properties(spriteId: Long, meshId: Long): String {
        val sprite = godot.scripting.GodotObject.wrap(spriteId).asSprite2D()
        val made = Godot.instantiateRef("PlaceholderTexture2D", this)
        made.asPlaceholderTexture2D().size = godot.scripting.Vector2(8.0, 4.0)
        sprite.setTexture(made.asTexture2D())
        made.release()
        val read = sprite.getTexture(this)
        val answer = "texture=${read?.getWidth()}x${read?.getHeight()} owns=${read?.ownsReference} same=${read?.instanceId == made.instanceId}"
        read?.release()
        val holder = godot.scripting.GodotObject.wrap(meshId).asMeshInstance3D()
        val box = Godot.instantiateRef("BoxMesh", this)
        holder.setMesh(box.asMesh())
        box.release()
        val meshSet = holder.getMesh(this)?.let { mesh -> (mesh.instanceId == box.instanceId).also { mesh.release() } }
        holder.setMesh(null)
        val meshCleared = holder.getMesh(this) == null
        return "$answer mesh_set=$meshSet mesh_cleared=$meshCleared"
    }

    fun api_refcounted_clear(spriteId: Long): String {
        val sprite = godot.scripting.GodotObject.wrap(spriteId).asSprite2D()
        sprite.setTexture(null)
        return "cleared=${sprite.getTexture(this) == null}"
    }

    // Matrix 1.2/1.3 (P5-150) — typed arrays of reference counted elements through their accessors, under the owner
    // rule: `Font.fallbacks` (a `typedarray::Font` answer) and `Shortcut.events` (an untyped `Array` accessor typed
    // from its `typedarray::24/17:InputEvent` hint). Written, read as owned wrappers and released, replaced, and — in
    // separate calls — cleared and read back wrong. A write naming a dead wrapper is refused before the call.
    fun api_refcounted_arrays(fontId: Long, shortcutId: Long): String {
        val font = godot.scripting.GodotObject.wrap(fontId).asFont()
        val a = Godot.instantiateRef("SystemFont", this)
        val b = Godot.instantiateRef("SystemFont", this)
        val ids = listOf(a.instanceId, b.instanceId)
        font.setFallbacks(listOf(a.asFont(), b.asFont()))
        a.release()
        b.release()
        val read = font.getFallbacks(this)
        val readOk = read.map { it?.instanceId } == ids && read.all { it?.ownsReference == true }
        read.forEach { it?.release() }
        val c = Godot.instantiateRef("SystemFont", this)
        val cId = c.instanceId
        font.setFallbacks(listOf(c.asFont()))
        c.release()
        val again = font.getFallbacks(this)
        val replaced = again.map { it?.instanceId } == listOf(cId)
        again.forEach { it?.release() }
        val shortcut = godot.scripting.GodotObject.wrap(shortcutId).asShortcut()
        val k1 = Godot.instantiateRef("InputEventKey", this)
        k1.asInputEventKey().keycode = Key.A
        val k2 = Godot.instantiateRef("InputEventKey", this)
        k2.asInputEventKey().keycode = Key.B
        shortcut.setEvents(listOf(k1.asInputEvent(), k2.asInputEvent()))
        k1.release()
        k2.release()
        val events = shortcut.getEvents(this)
        val keys = events.map { it?.asInputEventKeyOrNull()?.keycode?.value }
        events.forEach { it?.release() }
        val doomed = Godot.instantiateRef("InputEventKey", this)
        val dead = doomed.asInputEvent()
        doomed.release()
        val refusedWrite = runCatching { shortcut.setEvents(listOf(dead)) }.isFailure
        val kept = shortcut.getEvents(this)
        val keptKeys = kept.map { it?.asInputEventKeyOrNull()?.keycode?.value }
        kept.forEach { it?.release() }
        return "fallbacks=$readOk replaced=$replaced ids=${ids.joinToString(",")},$cId keys=$keys refused_write=$refusedWrite kept=$keptKeys"
    }

    fun api_refcounted_arrays_clear(fontId: Long): String {
        val font = godot.scripting.GodotObject.wrap(fontId).asFont()
        font.setFallbacks(emptyList())
        return "cleared=${font.getFallbacks(this).size}"
    }

    fun api_refcounted_arrays_wrong(shortcutId: Long): String {
        val shortcut = godot.scripting.GodotObject.wrap(shortcutId).asShortcut()
        val failure = runCatching { shortcut.getEvents(this) }.exceptionOrNull()
        return "refused=${failure != null} named=${failure?.message?.contains("is not a InputEvent") == true}"
    }

    // Matrix 1.2/1.3 (P5-155) — `Object` answers (class unknown until it arrives) and `Callable` answers, each kept
    // under an owner. A RayCast2D's collider is a node, answered id-only and refused by name once freed; the Time
    // singleton through Engine.get_singleton; a shape owner that is a Resource, answered owned (one ticket, released
    // here). A MultiplayerSpawner's spawn function, kept as a retained copy across calls: empty, held, replaced on the
    // engine side (the copy keeps calling what it copied), expired (its object freed: Godot's is_valid() answers
    // false), and released.
    private var lastCollider: godot.scripting.GodotObject? = null
    private var heldSpawn: godot.scripting.Callable? = null

    fun api_object_returns(rayId: Long, wallId: Long, bodyId: Long, shapeOwner: Long): String {
        val ray = godot.scripting.GodotObject.wrap(rayId).asRayCast2D()
        ray.forceRaycastUpdate()
        val hit = ray.getCollider(this)
        lastCollider = hit
        val hitOk = hit?.instanceId == wallId && hit !is godot.scripting.RefCounted
        val single = Engine.getSingleton(this, StringName("Time"))
        val singleOk = single?.instanceId == Time.instanceId && single !is godot.scripting.RefCounted
        val body = godot.scripting.GodotObject.wrap(bodyId).asCollisionObject2D()
        val shapeOwnerObject = body.shapeOwnerGetOwner(this, shapeOwner) as? godot.scripting.RefCounted
        val owned = shapeOwnerObject?.ownsReference
        // `release()` answers whether the object died right there (GDScript still holds this one): the lease being
        // gone is the release, and the driver checks the engine's count came back.
        shapeOwnerObject?.release()
        val released = shapeOwnerObject?.ownsReference == false
        return "hit=$hitOk singleton=$singleOk owner_owned=$owned owner_released=$released"
    }

    fun api_object_expired(rayId: Long): String {
        val stale = runCatching { lastCollider?.getClass() }.exceptionOrNull()?.message?.contains("no longer alive") == true
        val ray = godot.scripting.GodotObject.wrap(rayId).asRayCast2D()
        ray.forceRaycastUpdate()
        return "stale_refused=$stale now=${ray.getCollider(this)}"
    }

    fun api_callable_returns(spawnerId: Long, phase: Long): String {
        val spawner = godot.scripting.GodotObject.wrap(spawnerId).asMultiplayerSpawner()
        return when (phase) {
            0L -> "empty=${spawner.getSpawnFunction(this) == null}"
            1L -> {
                heldSpawn = spawner.getSpawnFunction(this)
                "held=${heldSpawn?.isRetained} ran=${heldSpawn?.callWith(21L)} valid=${heldSpawn?.isValid()}"
            }
            2L -> {
                val fresh = spawner.getSpawnFunction(this)
                val answer = "old_ran=${heldSpawn?.callWith(5L)} new_ran=${fresh?.callWith(5L)} fresh_released=${fresh?.release()}"
                answer
            }
            3L -> {
                val expiring = spawner.getSpawnFunction(this)
                heldSpawn?.release()
                heldSpawn = expiring
                "kept=${expiring?.isValid()}"
            }
            else -> "expired_valid=${heldSpawn?.isValid()} released=${heldSpawn?.release()} again=${heldSpawn?.release()}"
        }
    }

    // Matrix 1.2/1.3 (P5-156) — vararg binds: Object.call / call_deferred, SceneTree.call_group and GDScript.new, each
    // with its tail written through the Variant path. Negative: an unknown method and a short call are the engine's
    // call errors, raised here as they are reported to GDScript; a reference counted GDScript.new() answer is refused
    // (no owner holds it), and nothing leaks either way.
    fun api_vararg(labelId: Long, holderId: Long): String {
        val label = godot.scripting.GodotObject.wrap(labelId).asLabel()
        label.call(StringName("set_text"), "via vararg")
        val read = label.call(StringName("get_text"))
        val children = godot.scripting.GodotObject.wrap(holderId).call(StringName("get_child_count"))
        label.callDeferred(StringName("set_text"), "deferred")
        val now = label.text
        val tree = requireNotNull(label.getTree())
        tree.callGroup(StringName("kotlin_x13"), StringName("set_text"), "grouped")
        val script = requireNotNull(ResourceLoader.load(this, "res://scene/vararg_target.gd")).asGDScript()
        val made = script.new(3L, "four") as? godot.scripting.GodotObject
        val madeWith = made?.call(StringName("get"), "made_with")
        made?.asNode()?.free()
        script.release()
        val unknown = runCatching { label.call(StringName("no_such_method")) }.exceptionOrNull()?.message
        // The *inner* bind's arity (set_text's one argument) is checked by the engine only under DEBUG_ENABLED
        // (core/variant/binder_common.h); on a release template a short `call` traps in the engine — for GDScript's
        // `label.call("set_text")` exactly as for this one — so the short call is made only where the engine checks.
        val short = if (OS.isDebugBuild()) runCatching { label.call(StringName("set_text")) }.exceptionOrNull()?.message
            else "engine call error R (release template: not attempted)"
        val refScript = requireNotNull(ResourceLoader.load(this, "res://scene/vararg_ref_target.gd")).asGDScript()
        val refAttempt = runCatching { refScript.new() }
        val refused = refAttempt.exceptionOrNull()?.message ?: "answered ${refAttempt.getOrNull()}"
        refScript.release()
        return "read=$read children=$children now=$now made=$madeWith unknown=${unknown?.substringAfter("engine call error ")?.take(1)} " +
            "short=${short?.substringAfter("engine call error ")?.take(1)} ref_refused=${refused.contains("RefCounted inside a Variant")}"
    }

    // Matrix 1.2 (P5-164) — the editor-only surface outside the editor: in a game (the desktop run, a tools build with no
    // editor) the editor singleton resolves to id 0, and in an exported product the class is not registered at all;
    // either way the call is refused by name — a Kotlin error, never an engine fault or a crash.
    fun api_editor_boundary(): String {
        val singleton = godot.api.EditorInterface.instanceId
        val refused = runCatching { godot.api.EditorInterface.getSelection() }.exceptionOrNull()?.message
        return "singleton=$singleton refused=${refused?.contains("is editor API") == true}"
    }

    // Matrix 3.x (P5-169) — EditorPlugin outside the editor. The engine itself refuses to instantiate the class there
    // (ClassDB: "can only be instantiated by editor"; the driver reads `ClassDB.can_instantiate`), so no plugin
    // instance can exist in a game; the binding's rule is the second line: a wrapper pointed at an ordinary node and
    // called is refused by name before anything is looked up or sent to the engine.
    fun api_plugin_boundary(nodeId: Long): String {
        val pointed = EditorPlugin().also { it.instanceId = nodeId }
        val refused = runCatching { pointed.removeToolMenuItem("x") }.exceptionOrNull()?.message
        return "call_refused=${refused?.contains("is editor API") == true}"
    }

    fun api_container_wrong_element(queryId: Long): String {
        val query = godot.scripting.GodotObject.wrap(queryId).asPhysicsRayQueryParameters2D()
        // The property declares List<RID> now, so a text element only reaches the engine through Object.set — the
        // same channel the GDScript control uses.
        query.setPropertyValue(StringName("exclude"), listOf("not-a-rid"))
        return "exclude=${query.exclude.size}"
    }

    // Matrix 1.2/1.3 (P5-136) — classes from the bulk batch (every core class of the dump), created, called and freed
    // from Kotlin through their typed wrappers: a noise generator, A* graph, regular expression and its match, JSON,
    // a text editor control, a 3D spring arm, a decal and a 3D skeleton. The driver runs GDScript's identical calls.
    fun api_bulk_classes(): String {
        val noise = Godot.instantiateRef("FastNoiseLite", this).asFastNoiseLite()
        noise.seed = 7
        val sample = noise.getNoise2d(1.5, 2.5)
        val astar = Godot.instantiateRef("AStar2D", this).asAStar2D()
        astar.addPoint(1, godot.scripting.Vector2(0.0, 0.0))
        astar.addPoint(2, godot.scripting.Vector2(1.0, 0.0))
        astar.addPoint(3, godot.scripting.Vector2(2.0, 0.0))
        astar.connectPoints(1, 2)
        astar.connectPoints(2, 3)
        val path = astar.getIdPath(1, 3)
        val regex = requireNotNull(RegEx.createFromString(this, "(\\d+)-(\\w+)"))
        val match = requireNotNull(regex.search(this, "id 42-answer"))
        val group = match.getString(2L)
        val json = JSON.stringify(mapOf("k" to 1L))
        val edit = Godot.instantiate("TextEdit").asTextEdit()
        edit.text = "a\nb\nc"
        val arm = Godot.instantiate("SpringArm3D").asSpringArm3D()
        arm.springLength = 4.5
        val decal = Godot.instantiate("Decal").asDecal()
        decal.size = godot.scripting.Vector3(1.0, 2.0, 3.0)
        val skeleton = Godot.instantiate("Skeleton3D").asSkeleton3D()
        skeleton.addBone("root")
        skeleton.addBone("tip")
        val answer = "noise=${kotlin.math.round(sample * 1e6).toLong()} path=${path.joinToString("+")} group=$group json=$json lines=${edit.getLineCount()} " +
            "arm=${arm.springLength} decal=${decal.size.z} bones=${skeleton.getBoneCount()}"
        for (node in listOf<godot.scripting.GodotObject>(edit, arm, decal, skeleton)) node.asNode().free()
        for (ref in listOf(noise, astar, regex, match)) ref.release()
        return answer
    }

    // Matrix 1.2/1.3 (P5-128) — classes the P5-128 batch generated, driven through their typed wrappers; the driver runs
    // the identical calls in GDScript and compares the answers.
    fun api_game_classes(): String {
        val image = requireNotNull(Image.create(this, 4, 2, false, Image.Format.RGBA8))
        image.fill(godot.scripting.Color(0.0, 1.0, 0.0, 1.0))
        val pixel = image.getPixel(1, 1)
        val texture = requireNotNull(ImageTexture.createFromImage(this, image))
        val textureWidth = texture.getWidth()
        val curve = Godot.instantiateRef("Curve2D", this).asCurve2D()
        curve.addPoint(godot.scripting.Vector2(0.0, 0.0))
        curve.addPoint(godot.scripting.Vector2(3.0, 4.0))
        val length = curve.getBakedLength()
        val gradient = Godot.instantiateRef("Gradient", this).asGradient()
        val mid = gradient.sample(0.5)
        val style = Godot.instantiateRef("StyleBoxFlat", this).asStyleBoxFlat()
        style.bgColor = godot.scripting.Color(0.25, 0.5, 0.75, 1.0)
        val line = Godot.instantiate("Line2D").asLine2D()
        line.addPoint(godot.scripting.Vector2(0.0, 0.0))
        line.addPoint(godot.scripting.Vector2(8.0, 0.0))
        val ray = Godot.instantiate("RayCast2D").asRayCast2D()
        val rayDefault = ray.targetPosition
        ray.targetPosition = godot.scripting.Vector2(10.0, 20.0)
        val marker = Godot.instantiate("Marker3D").asMarker3D()
        marker.gizmoExtents = 2.5
        val agent = Godot.instantiate("NavigationAgent2D").asNavigationAgent2D()
        agent.radius = 12.0
        val answer = "pixel=${pixel.g} tex=$textureWidth curve=$length gradient=${mid.r} style=${style.bgColor.b} " +
            "line=${line.getPointCount()} ray=${rayDefault.y}/${ray.targetPosition.x} marker=${marker.gizmoExtents} agent=${agent.radius}"
        for (node in listOf<godot.scripting.GodotObject>(line, ray, marker, agent)) node.asNode().queueFree()
        for (ref in listOf(image, texture, curve, gradient, style)) ref.release()
        return answer
    }

    fun api_orphan_ids(printOrphans: Boolean): List<Long> {
        if (printOrphans) Node.printOrphanNodes()
        return Node.getOrphanNodeIds()
    }

    // Matrix 1.14 (P5-117) — WorkerThreadPool with a Kotlin Callable: the task runs on a pool thread (not the main
    // thread), the wait reports OK, the handout is released afterwards. Callable arguments of generated engine methods
    // (add_task, connect, tween callbacks, …) cross as the Variant the wrapper stands for.
    fun api_worker_pool(): String {
        var runs = 0L
        var workerThread = -1L
        val task = Godot.makeCallableArgs(this, "pool") { _ ->
            runs++
            workerThread = OS.getThreadCallerId()
        }
        val id = WorkerThreadPool.addTask(task, false, "kotlin task")
        val waited = WorkerThreadPool.waitForTaskCompletion(id)
        val released = task.release()
        return "runs=$runs waited=${waited == GodotError.OK} off_main=${workerThread != OS.getMainThreadId() && workerThread > 0} released=$released"
    }

    // Matrix 1.14 (P5-104) — the remaining runtime singletons, each read from Kotlin and compared with GDScript's own
    // answer to the identical call sequence.
    fun api_runtime_singletons(): String {
        val square = listOf(
            godot.scripting.Vector2(0.0, 0.0), godot.scripting.Vector2(4.0, 0.0),
            godot.scripting.Vector2(4.0, 4.0), godot.scripting.Vector2(0.0, 4.0),
        )
        val inside = Geometry2D.isPointInPolygon(godot.scripting.Vector2(1.0, 1.0), square)
        val outside = Geometry2D.isPointInPolygon(godot.scripting.Vector2(9.0, 1.0), square)
        val node = ClassDB.classExists(StringName("Node"))
        val bogus = ClassDB.classExists(StringName("NoSuchKotlinClass"))
        val uid = ResourceUID.textToId("uid://not_a_uid")
        val map = NavigationServer3D.mapCreate()
        NavigationServer3D.mapSetCellSize(map, 0.5)
        val cell = NavigationServer3D.mapGetCellSize(map)
        NavigationServer3D.freeRid(map)
        val b64 = Marshalls.utf8ToBase64("kotlin")
        val back = Marshalls.base64ToUtf8(b64)
        return "inside=$inside outside=$outside node=$node bogus=$bogus uid=$uid nav3d=$cell b64=$b64 back=$back " +
            "font=${ThemeDB.fallbackFontSize} scale=${XRServer.worldScale} xr=${XRServer.getInterfaceCount()} " +
            "monitoring=${CameraServer.monitoringFeeds} addresses=${IP.getLocalAddresses().size} debugger=${EngineDebugger.isActive()}"
    }

    // Matrix 1.14 — three more singletons: the locale and an untranslated message, a 3D physics body's mode, and a
    // 2D navigation map's cell size, each created and freed from Kotlin.
    fun api_server_singletons(): String {
        val locale = TranslationServer.getLocale()
        val echo = TranslationServer.translate(godot.scripting.StringName("kotlin-untranslated"), godot.scripting.StringName("")).text
        val body = PhysicsServer3D.bodyCreate()
        PhysicsServer3D.bodySetMode(body, PhysicsServer3D.BodyMode.RIGID)
        val mode = PhysicsServer3D.bodyGetMode(body)
        PhysicsServer3D.freeRid(body)
        val map = NavigationServer2D.mapCreate()
        NavigationServer2D.mapSetCellSize(map, 4.0)
        NavigationServer2D.mapSetActive(map, true)
        val cell = NavigationServer2D.mapGetCellSize(map)
        val active = NavigationServer2D.mapIsActive(map)
        NavigationServer2D.freeRid(map)
        return "locale=$locale echo=$echo body=${body.id != 0L} mode=$mode map=${map.id != 0L} cell=$cell active=$active"
    }

    // Matrix 1.12 — enums of classes outside the generated surface (TextServer's) are typed as well.
    fun api_foreign_enums(labelId: Long): String {
        val label = godot.scripting.GodotObject.wrap(labelId).asLabel()
        label.autowrapMode = TextServerAutowrapMode.WORD_SMART
        label.textOverrunBehavior = TextServerOverrunBehavior.TRIM_ELLIPSIS
        return "autowrap=${label.autowrapMode} typed=${label.autowrapMode == TextServerAutowrapMode.WORD_SMART} " +
            "overrun=${label.textOverrunBehavior}"
    }

    fun api_typed_enums(labelId: Long): String {
        val both = MouseButtonMask.LEFT or MouseButtonMask.RIGHT
        val label = godot.scripting.GodotObject.wrap(labelId).asLabel()
        label.horizontalAlignment = HorizontalAlignment.RIGHT
        return "mask=${both.value} has_left=${MouseButtonMask.LEFT in both} has_middle=${MouseButtonMask.MIDDLE in both} " +
            "and=${(both and MouseButtonMask.RIGHT).value} side=${Side.BOTTOM} equal=${Side.BOTTOM == Side(3L)} " +
            "align_back=${label.horizontalAlignment == HorizontalAlignment.RIGHT}"
    }

    fun api_enum_constants(): String =
        "side_right=" + Side.RIGHT + " key_a=" + Key.A + " key_0=" + Key.KEY_0 + " mouse_left=" + MouseButton.LEFT +
            " focus_all=" + Control.FocusMode.ALL + " preset_full=" + Control.LayoutPreset.FULL_RECT +
            " process_always=" + NodeProcessMode.ALWAYS + " cache_ignore=" + ResourceLoader.CacheMode.IGNORE +
            " error_ok=" + GodotError.OK + " ok_is_zero=" + (GodotError.OK.value == 0L) +
            " kotlin_error=" + (runCatching { throw Error("still kotlin.Error") }.exceptionOrNull()?.message)

    /** P2-15 — an RID from a generated getter, through a Variant (meta) round trip, and as a script parameter/return. */
    fun api_rid(): String {
        val label = Godot.instantiate("Label").asLabel()
        label.name = "ProbeRidLabel"
        addChild(label)
        val rid = label.getCanvasItem()
        label.setMeta(StringName("rid"), rid)
        val back = label.getMeta(StringName("rid")) as? godot.scripting.RID
        return "valid=" + rid.isValid + " id=" + rid.id + " meta_same=" + (back == rid)
    }

    fun api_rid_echo(r: godot.scripting.RID): godot.scripting.RID = r

    fun api_label(text: String, alignment: Long): String {
        val label = Godot.instantiate("Label").asLabel()
        label.name = "ProbeLabel"
        addChild(label)
        label.text = text
        label.uppercase = false
        label.horizontalAlignment = HorizontalAlignment(alignment)
        label.visibleRatio = 0.25
        label.clipText = true
        // Control's property, reached through a Label wrapper: the inheritance the generator emitted as a Kotlin
        // class chain rather than as a second copy of the member.
        label.tooltipText = "hover"
        label.focusMode = Control.FocusMode.ALL
        return "text=" + label.text + " align=" + label.horizontalAlignment +
            " ratio=" + label.visibleRatio + " clip=" + label.clipText +
            " tip=" + label.tooltipText + " focus=" + label.focusMode +
            " upper=" + label.uppercase + " class=" + label.className
    }

    /** `Control` members on a `Panel`, including the theme-override call group. */
    fun api_control(filter: Long, cursor: Long): String {
        val panel = Godot.instantiate("Panel").asControl()
        panel.name = "ProbePanel"
        addChild(panel)
        panel.mouseFilter = Control.MouseFilter(filter)
        panel.mouseDefaultCursorShape = Control.CursorShape(cursor)
        panel.clipContents = true
        panel.tooltipText = "panel"
        panel.addThemeFontSizeOverride(StringName("font_size"), 22L)
        val answer = "filter=" + panel.mouseFilter + " cursor=" + panel.mouseDefaultCursorShape +
            " clip=" + panel.clipContents + " tip=" + panel.tooltipText +
            " rtl=" + panel.isLayoutRtl() + " font_size=" + panel.getThemeDefaultFontSize() +
            " override=" + panel.getThemeFontSize(StringName("font_size"), StringName("")) +
            " has=" + panel.hasThemeFontSizeOverride(StringName("font_size"))
        panel.removeThemeFontSizeOverride(StringName("font_size"))
        return answer + " after_remove=" + panel.hasThemeFontSizeOverride(StringName("font_size"))
    }

    /** The members generated onto the hand-written `Node` wrapper, and the object answer. */
    fun api_tree(pattern: String): String {
        val branch = Godot.instantiate("Node")
        branch.name = "branch"
        addChild(branch)
        val leaf = Godot.instantiate("Node")
        leaf.name = "leaf"
        branch.addChild(leaf)
        // `find_child`'s third engine default is `owned = true`, which skips a child with no owner
        // ([scene/main/node.cpp:2014](file:///Users/brian/projects/MMORPG/godot/scene/main/node.cpp#L2014)), and a
        // node built at runtime has none. Both calls are here because the transcribed default is the thing under
        // test: the one-argument call has to behave like the engine's own one-argument call — which means answering
        // *no object*, and reaching Kotlin as `null` rather than as a dead-object fault (`obj_gone`).
        val byDefault = branch.findChild(pattern)
        val found = branch.findChild(pattern, true, false)
        val parent = leaf.getParent()
        return "found=" + (found != null) + " named=" + found?.name +
            " owned_default_found=" + (byDefault != null) +
            " ancestor=" + isAncestorOf(leaf) + " children=" + branch.getChildCount() +
            " index=" + leaf.getIndex() + " leaf_name=" + leaf.getName().text +
            " parent_same=" + (parent != null && parent.instanceId == branch.instanceId) +
            " path=" + leaf.path
    }

    /**
     * `Resource` properties on a reference this instance owns, and the object goes back to GDScript as a declared
     * `RefCounted` so the driver can read `resource_name` through the engine's own property channel.
     */
    fun api_resource(name: String): RefCounted {
        val settings = Godot.instantiateRef("LabelSettings", this)
        val resource = settings.asResource()
        resource.resourceName = name
        resource.resourceLocalToScene = true
        resource.emitChanged()
        resourceHeld = settings
        return settings
    }

    /** What this side read, and the class the engine says it holds. */
    fun api_resource_read(): String {
        val held = resourceHeld ?: return "none"
        val resource = held.asResource()
        return "name=" + resource.resourceName + " path=" + resource.resourcePath +
            " builtin=" + resource.isBuiltIn() + " local=" + resource.resourceLocalToScene +
            " class=" + resource.className + " refs=" + held.referenceCount
    }

    /**
     * The owned reference goes back while GDScript still holds one. [godot.scripting.RefCounted.release] answers
     * whether *this call* destroyed the object, so `released=false alive=true` is the correct pair here: the script's
     * reference is gone — the ledger's `refcount[ref_release=]` counts that — and the object stays because the
     * driver holds the other one. [api_resource_alone] is the case with no outside holder.
     */
    fun api_resource_release(): String {
        val held = resourceHeld ?: return "released=none"
        resourceHeld = null
        val id = held.instanceId
        return "released=" + held.release() + " alive=" + Godot.isAlive(id)
    }

    /**
     * The same release with no outside holder: this instance's owned reference is the last one, so the object dies
     * on the call. Paired with [api_resource_release] this is what makes "release closed *my* reference" a proven
     * statement instead of a counter the driver has to trust.
     */
    fun api_resource_alone(): String {
        val settings = Godot.instantiateRef("LabelSettings", this)
        val id = settings.instanceId
        val before = "before=" + settings.referenceCount
        return before + " released=" + settings.release() + " alive=" + Godot.isAlive(id)
    }

    /**
     * The `Object` half every wrapper inherits, including the argument the reserved-name rule renamed.
     *
     * `get_method_argument_count` answers the *declared* arity, defaults included — 3 for `add_child(node,
     * force_readable_name = false, internal = false)`, 2 for `get_child`, 1 for `get_child_count`. That is the
     * number the generator's own optional-argument handling has to agree with, because it is why the Variant call
     * path is used instead of `ptrcall`.
     */
    fun api_object(): String {
        val node = Godot.instantiate("Node")
        node.name = "ProbeObject"
        addChild(node)
        val answer = "class=" + node.getClass() + " id_matches=" + (node.getInstanceId() == node.instanceId) +
            " has_free=" + node.hasMethod(StringName("free")) +
            " is_node=" + node.isClass(StringName("Node")) +
            " meta=" + node.hasMeta(StringName("nothing")) +
            " args=" + node.getMethodArgumentCount(StringName("add_child")) +
            " args_child=" + node.getMethodArgumentCount(StringName("get_child")) +
            " args_count=" + node.getMethodArgumentCount(StringName("get_child_count")) +
            " can_revert=" + node.propertyCanRevert(StringName("name"))
        return answer + " is_control=" + node.isClass(StringName("Control"))
    }

    /** A generated `Label` member called on a Timer — the class check every generated call runs first. */
    fun api_wrong_class(): String {
        val timer = Godot.instantiate("Timer")
        timer.name = "ProbeWrongTimer"
        addChild(timer)
        val mistyped = Label.wrap(timer.instanceId)
        val refused = try {
            "UNEXPECTED " + mistyped.text
        } catch (failure: IllegalStateException) {
            "ERROR " + failure.message
        }
        return refused + " nullable=" + timer.asLabelOrNull()
    }

    /** A generated member read through an id whose object is gone. */
    fun api_dead_object(): String {
        val label = Godot.instantiate("Label").asLabel()
        label.text = "gone"
        val id = label.instanceId
        label.free()
        return try {
            "UNEXPECTED " + label.text
        } catch (failure: IllegalStateException) {
            "ERROR " + failure.message + " alive=" + Godot.isAlive(id)
        }
    }

    /** The runtime half of what `verifyEngineApi` checks at build time: a hash with no bind behind it. */
    fun api_stale_triple(): String {
        val label = Godot.instantiate("Label").asLabel()
        label.text = "stale"
        val refused = try {
            "UNEXPECTED " + EngineCall.string(label.instanceId, "Label", "get_text", 12345L, 0)
        } catch (failure: IllegalStateException) {
            "ERROR " + failure.message
        }
        label.free()
        return refused
    }

    /** A reader whose declared type the engine did not answer — the mismatch guard, not a coercion. */
    fun api_type_mismatch(): String {
        val timer = Godot.instantiate("Timer").asTimer()
        timer.waitTime = 1.5
        val refused = try {
            "UNEXPECTED " + EngineCall.string(timer.instanceId, "Timer", "get_wait_time", 1740695150L, 0)
        } catch (failure: IllegalStateException) {
            "ERROR " + failure.message
        }
        timer.free()
        return refused
    }

    /**
     * One generated call and nothing else, with the slot accounting taken *around that call from inside Kotlin* —
     * which is the only place it can be taken. A GDScript `store.call("slot_read", id)` costs on the order of a
     * hundred slots in the dispatch path (the argument read, the string answer, the `Callable` hop) before
     * `callGenerated` carves its one return slot, so a delta bracketed from the driver measures the boundary rather
     * than the thing under test. [measured] therefore appends `slots=carved/released/skipped/repeated` for every
     * slot the wrapped call touched and `ret=carved/unconstructed` for the generated return slot alone, and the
     * driver asserts on those suffixes.
     *
     * What the driver measures, and why these three are the right three:
     *  * [slot_read] on a real `Label` is the positive — `object_method_bind_call` placement-constructs its return
     *    unconditionally (`memnew_placement(r_return, Variant(mb->call(…)))`,
     *    core/extension/gdextension_interface.cpp:1341), so one slot is carved and exactly one release is owed.
     *  * [slot_read] on a `Timer`'s id, on a freed id, and [slot_stale_hash] are the three refusals that answer
     *    *before* the proc runs — `objectOf` and `method` are the guards, and both are now resolved before the slot
     *    exists. The assertion is that no *return* slot is carved at all, not merely that nothing crashed:
     *    `variant_destroy` over 32 bytes nothing constructed reads back as NIL whenever those bytes happen to be
     *    zero, which is what a `memScoped` frame usually leaves, so the old order was invisible rather than merely
     *    survivable — measured, not argued: with the old order restored, `slot_alloc == slot_destroyed`, both
     *    release cells stay 0 and the engine prints nothing
     *    (logs/qoder-parity/p0-1-slot-before.log). `ret=carved/unconstructed` is that assertion, and it has to be
     *    its own pair of counters because the process-wide total cannot carry it: asking the engine for a hash it
     *    does not have makes the engine `ERR_PRINT`, `_err_print_error` asks every registered language for its
     *    backtrace (core/error/error_macros.cpp:126), and this binding's own `debug_*` virtuals then carve nine
     *    slots on the way to the answer. All nine are constructed and released and none is a return slot — pinning
     *    that nine would have made [slot_stale_hash] a measurement of the diagnostic path.
     *  * [slot_engine_refused] separates "the proc ran" from "the call succeeded": `Object.call` naming a method the
     *    receiver does not have is a bind the engine finds, an arity it accepts and a name `Object::callp` answers
     *    with `CALL_ERROR_INVALID_METHOD` (core/object/object.cpp:902-906), so the slot holds the NIL `mb->call`
     *    returned and owes its release like any answer. This used to be `Label.set_text` with no argument, which
     *    only *looks* like the same case: the engine's arity check is inside `#ifdef DEBUG_ENABLED`
     *    (core/variant/binder_common.h:177-183, :188-194), so on a release template that call was not refused at all
     *    and the product died in the engine instead. [slot_arity_refused] keeps the under-arity shape as its own
     *    case, answered by this binding's guard rather than the engine's, identically in both variants.
     */
    fun slot_read(target: Long): String = measured {
        attempt { EngineCall.string(target, "Label", "get_text", 201670096L, 0) }
    }

    /** The same read through a hash the pinned engine has no bind for. */
    fun slot_stale_hash(target: Long): String = measured {
        attempt { EngineCall.string(target, "Label", "get_text", 12345L, 0) }
    }

    /**
     * A bind that resolves, an arity the call site does not match, and a refusal the engine answers in *both*
     * variants: `Object.call` is vararg, its own `_call_bind` checks `p_argcount < 1` outside any debug guard
     * (core/object/object.cpp:696-701), and the name it is handed has no member behind it.
     */
    fun slot_engine_refused(target: Long): String = measured {
        attempt {
            EngineCall.void(target, "Object", "call", 3400424181L, 1, SArg.Name("no_such_method"))
            "VOID_OK"
        }
    }

    /**
     * The shape that killed the release product: `Label.set_text` declares one argument and this call site passes
     * none. The refusal is this binding's own arity guard, which fires before anything is carved, so the driver
     * asserts `ret=0/0` and one `api_call_arity_refused` rather than a crash the stripped template cannot name.
     */
    fun slot_arity_refused(target: Long): String = measured {
        attempt {
            EngineCall.void(target, "Label", "set_text", 83702148L, 1)
            "VOID_OK"
        }
    }

    // Matrix 1.2/1.3 (P5-298) — the properties whose dump accessor the engine never published.
    // `extension_api_dump.cpp:1096` drops every non-virtual method whose name starts with `_`, so `_set_position`,
    // `_get_layout_mode` and friends are named by the property entry and absent from the method list. They are
    // generated through the engine's own property channel (`Object.get`/`Object.set`), which `Object::get_native`
    // and `Object::set_native` (core/object/object.cpp:395, :349) forward to that same accessor with the property's
    // own index — the call C# emits directly (modules/mono/editor/bindings_generator.cpp:2792-2824). Every write
    // below is read back by GDScript on the same object, so a write that never crossed is still caught.
    fun api_property_channel(posId: Long, globalId: Long, anchorId: Long, optionId: Long, rerouteId: Long): String {
        val pos = godot.scripting.GodotObject.wrap(posId).asControl()
        pos.anchorLeft = 0.25
        pos.position = godot.scripting.Vector2(12.5, -3.25)
        pos.size = godot.scripting.Vector2(140.0, 90.0)
        val global = godot.scripting.GodotObject.wrap(globalId).asControl()
        global.globalPosition = godot.scripting.Vector2(7.0, 8.0)
        // `layout_mode` reads UNCONTROLLED without a parent Control (control.cpp:1065), and the anchor preset only
        // operates in ANCHORS or UNCONTROLLED (:1110), so the driver parents this one under `pos`.
        val anchor = godot.scripting.GodotObject.wrap(anchorId).asControl()
        anchor.layoutMode = 1L
        anchor.anchorsPreset = 15L
        val option = godot.scripting.GodotObject.wrap(optionId).asOptionButton()
        option.selected = 2L
        val reroute = godot.scripting.GodotObject.wrap(rerouteId).asVisualShaderNodeReroute()
        reroute.portType = VisualShaderNode.PortType(1L)
        return "anchor_left=" + pos.anchorLeft + " pos=" + pos.position.x + "/" + pos.position.y +
            " size=" + pos.size.x + "/" + pos.size.y + " global=" + global.globalPosition.x + "/" + global.globalPosition.y +
            " layout=" + anchor.layoutMode + " preset=" + anchor.anchorsPreset +
            " selected=" + option.selected + " port=" + reroute.portType.value
    }

    /**
     * The value and container families of the same channel, the one read-only property among the 35, and the
     * Dictionary pair that separates the channel from the binding's key rule: `Image.data` answers String keys and
     * reads back, `Translation.messages` answers the storage form's `[context, msgid]` Array keys
     * (translation.cpp:63) and is refused by the walk that only carries String keys (GodotContainers.kt:1005).
     */
    fun api_property_channel_values(
        modifierId: Long,
        vec4Id: Long,
        translationId: Long,
        mesh2Id: Long,
        mesh3Id: Long,
        customId: Long,
        imageId: Long,
    ): String {
        val modifier = godot.scripting.GodotObject.wrap(modifierId).asLimitAngularVelocityModifier3D()
        val vec4 = godot.scripting.GodotObject.wrap(vec4Id).asVisualShaderNodeVec4Constant()
        vec4.constantV4 = godot.scripting.Vector4(1.0, 2.0, 3.0, 4.0)
        vec4.expandedOutputPorts = listOf(0L)
        val translation = godot.scripting.GodotObject.wrap(translationId).asTranslation()
        translation.messages = mapOf("hello" to "bonjour", "bye" to "adieu")
        // P5-303 — the read now carries the storage form's `[context, msgid]` Array keys (a String-key write is
        // normalised to `["", msgid]` by `_get_messages`, translation.cpp:63). attempt keeps a refused read an
        // assertion failure rather than a crash, so the before-red is the report string, not a SCRIPT ERROR.
        val messages = attempt {
            val messagesMap = translation.messages
            "size=" + messagesMap.size +
                " hello=" + (messagesMap[listOf("", "hello")] as List<*>).joinToString(",") +
                " bye=" + (messagesMap[listOf("", "bye")] as List<*>).joinToString(",")
        }
        val image = godot.scripting.GodotObject.wrap(imageId).asImage()
        val imageData = image.data
        val pixels = imageData["data"] as List<*>
        val mesh2 = godot.scripting.GodotObject.wrap(mesh2Id).asMultiMesh()
        mesh2.transform2dArray = listOf(
            godot.scripting.Vector2(1.0, 0.0), godot.scripting.Vector2(0.0, 1.0), godot.scripting.Vector2(5.0, 6.0),
            godot.scripting.Vector2(1.0, 0.0), godot.scripting.Vector2(0.0, 1.0), godot.scripting.Vector2(-2.0, 3.0),
        )
        mesh2.colorArray = listOf(godot.scripting.Color(1.0, 0.0, 0.0), godot.scripting.Color(0.0, 1.0, 0.0))
        mesh2.customDataArray = listOf(godot.scripting.Color(0.25, 0.5, 0.75, 1.0), godot.scripting.Color(1.0, 0.0, 0.5, 0.25))
        val mesh3 = godot.scripting.GodotObject.wrap(mesh3Id).asMultiMesh()
        mesh3.transformArray = listOf(
            godot.scripting.Vector3(1.0, 0.0, 0.0), godot.scripting.Vector3(0.0, 1.0, 0.0),
            godot.scripting.Vector3(0.0, 0.0, 1.0), godot.scripting.Vector3(4.0, 5.0, 6.0),
        )
        val custom = godot.scripting.GodotObject.wrap(customId).asVisualShaderNodeCustom()
        custom.initialized = true
        custom.properties = "review-channel"
        val v4 = vec4.constantV4
        return "joints=" + modifier.jointCount + " v4=" + v4.x + "," + v4.y + "," + v4.z + "," + v4.w +
            " expanded=" + vec4.expandedOutputPorts + " messages=" + messages +
            " xforms2=" + mesh2.transform2dArray.size + " colors=" + mesh2.colorArray.size +
            " xforms3=" + mesh3.transformArray.size + " initialized=" + custom.initialized +
            " properties=" + custom.properties +
            " image_keys=" + imageData.keys.map { it.toString() }.sorted().joinToString(",") +
            " image_wh=" + imageData["width"] + "/" + imageData["height"] +
            " image_format=" + imageData["format"] + " image_mipmaps=" + imageData["mipmaps"] +
            " image_bytes=" + pixels.size
    }

    /**
     * The refusals the channel has to keep: the receiver class test (the triple names the property's own class, so
     * `Object.get` is looked up through it — class_db.cpp:1103 walks the inherits chain), a RefCounted element inside
     * an `Array` answer, and the same property on an empty preloader, which must *not* refuse.
     */
    fun api_property_channel_refusals(timerId: Long, loadedId: Long, emptyId: Long): String {
        // `Control.wrap` is the unchecked wrapper `api_wrong_class` uses: `asControl()` would refuse at the cast, and
        // the refusal this case has to prove is the channel's own receiver test inside `objectOf`.
        val wrong = Control.wrap(timerId)
        val read = attempt { "UNEXPECTED " + wrong.layoutMode }
        val write = attempt {
            wrong.size = godot.scripting.Vector2(1.0, 2.0)
            "UNEXPECTED"
        }
        val loaded = godot.scripting.GodotObject.wrap(loadedId).asResourcePreloader()
        val element = attempt { "UNEXPECTED " + loaded.resources.size }
        val empty = godot.scripting.GodotObject.wrap(emptyId).asResourcePreloader()
        // `_get_resources` answers the pair `[names, resources]` (resource_preloader.cpp:73), so the outer size is 2
        // even when nothing is held; the inner array is the one that carries no RefCounted here.
        return "read=" + read + " write=" + write + " element=" + element +
            " empty=" + empty.resources.size + "/" + (empty.resources[1] as List<*>).size
    }

    /**
     * X17 (P5-299) — the property type comes from the accessor, never from the dump declaration
     * (`modules/mono/editor/bindings_generator.cpp:2732`). The engine ships declarations that contradict their own
     * accessors: `servers/xr/xr_pose.cpp:47` declares `name` as STRING and `:51` `transform` as STRING, while `:86`
     * answers Transform3D. Every spelling below was refused by the old type-equality rule. GDScript reads and writes
     * the same objects through its own property syntax, and the accessor spelling is asserted to survive beside the
     * new property rather than being covered by it.
     */
    fun api_accessor_names_a(
        controlId: Long,
        windowId: Long,
        sprite2Id: Long,
        sprite3Id: Long,
        boneId: Long,
        springId: Long,
        touchId: Long,
        inputId: Long,
    ): String {
        val control = godot.scripting.GodotObject.wrap(controlId).asControl()
        control.themeTypeVariation = StringName("ProbeVariation")
        val window = godot.scripting.GodotObject.wrap(windowId).asWindow()
        window.themeTypeVariation = StringName("ProbeWindowVariation")
        val sprite2 = godot.scripting.GodotObject.wrap(sprite2Id).asAnimatedSprite2D()
        sprite2.autoplay = "probe_anim"
        val sprite3 = godot.scripting.GodotObject.wrap(sprite3Id).asAnimatedSprite3D()
        sprite3.autoplay = "probe_anim3"
        val bone = godot.scripting.GodotObject.wrap(boneId).asBoneAttachment3D()
        bone.boneName = "ProbeBone"
        val spring = godot.scripting.GodotObject.wrap(springId).asSpringBoneCollision3D()
        spring.boneName = "ProbeSpringBone"
        val touch = godot.scripting.GodotObject.wrap(touchId).asTouchScreenButton()
        touch.action = "probe_action"
        val input = godot.scripting.GodotObject.wrap(inputId).asVisualShaderNodeInput()
        input.inputName = "probe_input"
        return "variation=" + control.themeTypeVariation.text + " window=" + window.themeTypeVariation.text +
            " autoplay2=" + sprite2.autoplay + " autoplay3=" + sprite3.autoplay +
            " bone=" + bone.boneName + " spring=" + spring.boneName +
            " action=" + touch.action + " input=" + input.inputName +
            " accessors=" + (control.getThemeTypeVariation().text == control.themeTypeVariation.text &&
                window.getThemeTypeVariation().text == window.themeTypeVariation.text &&
                sprite2.getAutoplay() == sprite2.autoplay && sprite3.getAutoplay() == sprite3.autoplay &&
                bone.getBoneName() == bone.boneName && spring.getBoneName() == spring.boneName &&
                touch.getAction() == touch.action && input.getInputName() == input.inputName)
    }

    /**
     * The same rule on the XR and navigation names, plus the four XRPose/OpenXR values whose declaration is a
     * different type altogether. `XRTracker.name` is declared on an abstract class and reached here through
     * OpenXRMarkerTracker; `VisualShaderNodeParameter.parameter_name` through VisualShaderNodeFloatParameter and
     * `VisualShaderNodeVarying.varying_name` through VisualShaderNodeVaryingGetter.
     */
    fun api_accessor_names_b(
        floatParamId: Long,
        paramRefId: Long,
        varyingId: Long,
        navMeshId: Long,
        navPolyId: Long,
        markerId: Long,
        xrNodeId: Long,
        poseId: Long,
    ): String {
        val floatParam = godot.scripting.GodotObject.wrap(floatParamId).asVisualShaderNodeFloatParameter()
        floatParam.parameterName = "probe_float"
        val paramRef = godot.scripting.GodotObject.wrap(paramRefId).asVisualShaderNodeParameterRef()
        paramRef.parameterName = "probe_ref"
        val varying = godot.scripting.GodotObject.wrap(varyingId).asVisualShaderNodeVaryingGetter()
        varying.varyingName = "probe_varying"
        val navMesh = godot.scripting.GodotObject.wrap(navMeshId).asNavigationMesh()
        navMesh.geometrySourceGroupName = StringName("probe_source")
        val navPoly = godot.scripting.GodotObject.wrap(navPolyId).asNavigationPolygon()
        navPoly.sourceGeometryGroupName = StringName("probe_geometry")
        val marker = godot.scripting.GodotObject.wrap(markerId).asOpenXRMarkerTracker()
        marker.name = StringName("probe_marker")
        marker.boundsSize = godot.scripting.Vector2(2.5, 3.5)
        val xrNode = godot.scripting.GodotObject.wrap(xrNodeId).asXRNode3D()
        // set_tracker resets pose_name to "default" (xr_nodes.cpp:421), so the tracker has to be written first.
        xrNode.tracker = StringName("probe_tracker")
        xrNode.pose = StringName("probe_pose")
        val pose = godot.scripting.GodotObject.wrap(poseId).asXRPose()
        pose.name = StringName("probe_pose_name")
        pose.transform = godot.scripting.Transform3D(
            godot.scripting.Basis(1.0, 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 0.0, 3.0),
            godot.scripting.Vector3(4.0, 5.0, 6.0),
        )
        pose.linearVelocity = godot.scripting.Vector3(1.0, 2.0, 3.0)
        pose.angularVelocity = godot.scripting.Vector3(4.0, 5.0, 6.0)
        val xform = pose.transform
        return "float=" + floatParam.parameterName + " ref=" + paramRef.parameterName +
            " varying=" + varying.varyingName + " navmesh=" + navMesh.geometrySourceGroupName.text +
            " navpoly=" + navPoly.sourceGeometryGroupName.text + " marker=" + marker.name.text +
            " bounds=" + marker.boundsSize.x + "/" + marker.boundsSize.y +
            " pose=" + xrNode.pose.text + " tracker=" + xrNode.tracker.text +
            " posename=" + pose.name.text +
            " xform=" + xform.origin.x + "," + xform.origin.y + "," + xform.origin.z +
            " diag=" + xform.basis.x.x + "," + xform.basis.y.y + "," + xform.basis.z.z +
            " linear=" + pose.linearVelocity.x + "," + pose.linearVelocity.y + "," + pose.linearVelocity.z +
            " angular=" + pose.angularVelocity.x + "," + pose.angularVelocity.y + "," + pose.angularVelocity.z +
            " accessors=" + (marker.getTrackerName().text == marker.name.text && pose.getName().text == pose.name.text &&
                pose.getTransform() == xform && pose.getLinearVelocity() == pose.linearVelocity &&
                xrNode.getPoseName().text == xrNode.pose.text && xrNode.getTracker().text == xrNode.tracker.text)
    }

    fun api_accessor_names_c(
        cameraId: Long,
        bodyId: Long,
        faceId: Long,
        handId: Long,
        planeId: Long,
    ): String {
        val camera = godot.scripting.GodotObject.wrap(cameraId).asXRCamera3D()
        camera.tracker = StringName("probe_head")
        val body = godot.scripting.GodotObject.wrap(bodyId).asXRBodyModifier3D()
        body.bodyTracker = StringName("probe_body")
        val face = godot.scripting.GodotObject.wrap(faceId).asXRFaceModifier3D()
        face.faceTracker = StringName("probe_face")
        val hand = godot.scripting.GodotObject.wrap(handId).asXRHandModifier3D()
        hand.handTracker = StringName("probe_hand")
        val plane = godot.scripting.GodotObject.wrap(planeId).asOpenXRPlaneTracker()
        plane.boundsSize = godot.scripting.Vector2(6.5, 7.5)
        return "head=" + camera.tracker.text + " body=" + body.bodyTracker.text +
            " face=" + face.faceTracker.text + " hand=" + hand.handTracker.text +
            " plane=" + plane.boundsSize.x + "/" + plane.boundsSize.y +
            " accessors=" + (camera.getTracker().text == camera.tracker.text &&
                body.getBodyTracker().text == body.bodyTracker.text &&
                face.getFaceTracker().text == face.faceTracker.text &&
                hand.getHandTracker().text == hand.handTracker.text &&
                plane.getBoundsSize() == plane.boundsSize)
    }

    /**
     * The scalar and math declarations that disagree with their accessor: `float`/`int`
     * (AudioEffectPitchShift.oversampling), `int`/`float` (WebSocketPeer.heartbeat_interval), `bool`/`float`
     * (RenderSceneBuffersConfiguration, declared BOOL at render_scene_buffers.cpp:67 and :71 while the accessors at
     * render_scene_buffers.h:81-85 are float), `int`/`Vector2` (the two OpenXR bounds_size, declared INT at
     * openxr_spatial_marker_tracking.cpp:401 and openxr_spatial_plane_tracking.cpp:282) and `Vector3`/`Transform3D`
     * (XRServer.world_origin). The singleton's own value is restored before returning.
     */
    fun api_accessor_scalars(pitchId: Long, socketId: Long, configId: Long): String {
        val pitch = godot.scripting.GodotObject.wrap(pitchId).asAudioEffectPitchShift()
        // The declaration says float, the accessor answers int, and set_oversampling refuses anything below 4
        // (audio_effect_pitch_shift.cpp:335). 8 is the smallest write that exercises the int spelling without
        // tripping that guard and adding an engine ERROR line.
        pitch.oversampling = 8L
        val socket = godot.scripting.GodotObject.wrap(socketId).asWebSocketPeer()
        socket.heartbeatInterval = 2.5
        val config = godot.scripting.GodotObject.wrap(configId).asRenderSceneBuffersConfiguration()
        config.fsrSharpness = 0.5
        config.textureMipmapBias = 1.5
        val previous = XRServer.worldOrigin
        XRServer.worldOrigin = godot.scripting.Transform3D(
            godot.scripting.Basis(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
            godot.scripting.Vector3(7.0, 8.0, 9.0),
        )
        val origin = XRServer.worldOrigin
        XRServer.worldOrigin = previous
        return "oversampling=" + pitch.oversampling + " heartbeat=" + socket.heartbeatInterval +
            " sharpness=" + config.fsrSharpness + " bias=" + config.textureMipmapBias +
            " origin=" + origin.origin.x + "," + origin.origin.y + "," + origin.origin.z +
            " restored=" + (XRServer.worldOrigin == previous) +
            " accessors=" + (pitch.getOversampling() == pitch.oversampling &&
                socket.getHeartbeatInterval() == socket.heartbeatInterval &&
                config.getFsrSharpness() == config.fsrSharpness &&
                config.getTextureMipmapBias() == config.textureMipmapBias)
    }

    /**
     * The container declarations that disagree: `PackedStringArray`/`typedarray::String` (the four CodeEdit lists),
     * `PackedInt32Array`/`typedarray::int`, `Array`/`typedarray::PackedByteArray` (GLTFState.buffers),
     * `Array`/`typedarray::String`, `Array`/`typedarray::Transform3D`, `Array`/`typedarray::NodePath`,
     * `PackedStringArray`/`typedarray::PackedStringArray` and `typedarray::PackedByteArray`/`typedarray::Array`.
     * P5-332 — the two refusals write a wrong element type through `Object.set`, the same channel the GDScript
     * control uses: the property now declares `List<String>`/`List<Long>`, so the static type catches the mistake
     * at compile time and the runtime refusal is reached through the untyped spelling instead.
     * The read-back order is the engine's, not the write order: `_add_delimiter` keeps the delimiters sorted by
     * descending start-key length (code_edit.cpp:3708-3723), so `["#", "//"]` answers `["//", "#"]`, while the two
     * prefix lists come out of a `HashSet<char32_t>` (code_edit.h:70 and :254) in its iteration order.
     */
    fun api_accessor_containers_a(
        codeId: Long,
        stateId: Long,
        skeletonId: Long,
        skinId: Long,
        modelId: Long,
        oggId: Long,
    ): String {
        val code = godot.scripting.GodotObject.wrap(codeId).asCodeEdit()
        code.codeCompletionPrefixes = listOf(".", "(")
        code.delimiterComments = listOf("#", "//")
        code.delimiterStrings = listOf("\"", "'")
        code.indentAutomaticPrefixes = listOf(":", "{")
        code.lineLengthGuidelines = listOf(80L, 120L)
        val state = godot.scripting.GodotObject.wrap(stateId).asGLTFState()
        val buffers = listOf(listOf(0L, 127L, 255L), emptyList())
        state.buffers = buffers
        state.uniqueNames = listOf("nodes/0", "meshes/1")
        state.uniqueAnimationNames = listOf("idle", "walk")
        val skeleton = godot.scripting.GodotObject.wrap(skeletonId).asGLTFSkeleton()
        skeleton.uniqueNames = listOf("bone/0")
        val skin = godot.scripting.GodotObject.wrap(skinId).asGLTFSkin()
        val bind = godot.scripting.Transform3D(
            godot.scripting.Basis(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
            godot.scripting.Vector3(1.0, 2.0, 3.0),
        )
        skin.inverseBinds = listOf(bind)
        val model = godot.scripting.GodotObject.wrap(modelId).asGLTFObjectModelProperty()
        val pointers = listOf(listOf("nodes", "0"), listOf("materials", "1"))
        model.jsonPointers = pointers
        model.nodePaths = listOf(godot.scripting.NodePath("nodes/0"))
        val ogg = godot.scripting.GodotObject.wrap(oggId).asOggPacketSequence()
        val bytes = listOf(0L, 127L, 255L)
        ogg.packetData = listOf(listOf(godot.scripting.PackedArray.bytes(bytes)), emptyList())
        // `Any()` has no Variant spelling: containerValue answers null for it, signalArgument gives up on the whole
        // list (SignalArguments.kt:202) and variantSArg names the value it was handed — the ArrayList, not the element
        // (PackedMarshalling.kt:133). The writer refuses before any engine call, so the previous value stays.
        val nameRefused = attempt {
            state.setPropertyValue(StringName("unique_names"), listOf(Any()))
            "UNEXPECTED"
        }
        val guidelineRefused = attempt {
            code.setPropertyValue(StringName("line_length_guidelines"), listOf(Any()))
            "UNEXPECTED"
        }
        return "prefixes=" + (code.codeCompletionPrefixes == listOf(".", "(")) +
            " comments=" + (code.delimiterComments == listOf("//", "#")) +
            " strings=" + (code.delimiterStrings == listOf("'", "\"")) +
            " indent=" + (code.indentAutomaticPrefixes == listOf(":", "{")) +
            " guidelines=" + code.lineLengthGuidelines +
            " buffers=" + (state.buffers == buffers) + " names=" + state.uniqueNames +
            " animations=" + state.uniqueAnimationNames + " skeleton=" + skeleton.uniqueNames +
            " binds=" + (skin.inverseBinds == listOf(bind)) +
            " pointers=" + (model.jsonPointers == pointers) +
            " paths=" + (model.nodePaths == listOf(godot.scripting.NodePath("nodes/0"))) +
            " packets=" + (ogg.packetData == listOf(listOf(bytes), emptyList())) +
            " name_refused=" + nameRefused + " guideline_refused=" + guidelineRefused +
            " kept=" + (state.uniqueNames == listOf("nodes/0", "meshes/1") &&
                code.lineLengthGuidelines == listOf(80L, 120L)) +
            " accessors=" + (state.getBuffers() == state.buffers &&
                code.getCodeCompletionPrefixes() == code.codeCompletionPrefixes &&
                model.getJsonPointers() == model.jsonPointers && ogg.getPacketData() == ogg.packetData)
    }

    /**
     * The remaining containers: `Array`/`typedarray::PackedVector2Array` (both navigation outlines),
     * `PackedVector3Array`/`PackedFloat32Array` (the 3D source vertices), `Array`/`typedarray::int` (both motion
     * exclusions), `Array`/`PackedVector3Array` (the convex points) and the read-only `Array`/`PackedStringArray`
     * (RegExMatch.strings, answered by a real match GDScript ran).
     */
    fun api_accessor_containers_b(
        source2Id: Long,
        source3Id: Long,
        params2Id: Long,
        params3Id: Long,
        matchId: Long,
        convexId: Long,
    ): String {
        val source2 = godot.scripting.GodotObject.wrap(source2Id).asNavigationMeshSourceGeometryData2D()
        val outline = listOf(
            godot.scripting.Vector2(0.0, 0.0), godot.scripting.Vector2(3.0, 0.0), godot.scripting.Vector2(0.0, 4.0),
        )
        source2.traversableOutlines = listOf(outline)
        source2.obstructionOutlines = listOf(outline.reversed())
        val source3 = godot.scripting.GodotObject.wrap(source3Id).asNavigationMeshSourceGeometryData3D()
        source3.vertices = listOf(1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
        val params2 = godot.scripting.GodotObject.wrap(params2Id).asPhysicsTestMotionParameters2D()
        params2.excludeObjects = listOf(11L, 22L)
        val params3 = godot.scripting.GodotObject.wrap(params3Id).asPhysicsTestMotionParameters3D()
        params3.excludeObjects = listOf(33L)
        val match = godot.scripting.GodotObject.wrap(matchId).asRegExMatch()
        val convex = godot.scripting.GodotObject.wrap(convexId).asConvexPolygonShape3D()
        val points = listOf(
            godot.scripting.Vector3(0.0, 0.0, 0.0), godot.scripting.Vector3(2.0, 0.0, 0.0),
            godot.scripting.Vector3(0.0, 3.0, 0.0), godot.scripting.Vector3(0.0, 0.0, 4.0),
        )
        convex.points = points
        return "traversable=" + (source2.traversableOutlines == listOf(outline)) +
            " obstruction=" + (source2.obstructionOutlines == listOf(outline.reversed())) +
            " vertices=" + source3.vertices + " exclude2=" + params2.excludeObjects +
            " exclude3=" + params3.excludeObjects + " strings=" + match.strings +
            " points=" + (convex.points == points) +
            " accessors=" + (source2.getTraversableOutlines() == source2.traversableOutlines &&
                source3.getVertices() == source3.vertices && params2.getExcludeObjects() == params2.excludeObjects &&
                match.getStrings() == match.strings && convex.getPoints() == convex.points)
    }

    /**
     * The object declarations that disagree: `Viewport`/`Node` for both custom_viewport properties and `Node`/`Window`
     * for the read-only SceneTree.root. Because the accessor says `Node`, a plain Node is assignable here — the engine
     * casts it to Viewport and stores null (camera_2d.cpp:821), which is what C#'s `Node CustomViewport` does too.
     * GDScript performs the same assignment as the control.
     *
     * The two `Object` declarations are the same rule read the other way: `Control.shortcut_context` and
     * `OpenXRCompositionLayer.layer_viewport` are declared `Object` (control.cpp:5188, openxr_composition_layer.cpp)
     * while their accessors answer `Node` and `SubViewport`, so the property is narrower than the dump, not wider.
     * The layer is reached through OpenXRCompositionLayerQuad because the declaring class has pure virtuals
     * (openxr_composition_layer.h:148-149).
     */
    fun api_accessor_objects(
        cameraId: Long,
        layerId: Long,
        viewportId: Long,
        plainId: Long,
        treeId: Long,
        controlId: Long,
        quadId: Long,
    ): String {
        val camera = godot.scripting.GodotObject.wrap(cameraId).asCamera2D()
        val layer = godot.scripting.GodotObject.wrap(layerId).asCanvasLayer()
        val viewport = godot.scripting.GodotObject.wrap(viewportId).asSubViewport()
        val plain = godot.scripting.GodotObject.wrap(plainId).asNode()
        val widened: godot.scripting.Node? = viewport
        camera.customViewport = widened
        layer.customViewport = widened
        val cameraId2 = camera.customViewport?.instanceId
        val layerHit = layer.customViewport?.instanceId == viewportId
        camera.customViewport = plain
        val tree = godot.scripting.GodotObject.wrap(treeId).asSceneTree()
        val root = tree.root
        val control = godot.scripting.GodotObject.wrap(controlId).asControl()
        control.shortcutContext = plain
        val contextHit = control.shortcutContext?.instanceId == plainId
        control.shortcutContext = null
        val quad = godot.scripting.GodotObject.wrap(quadId).asOpenXRCompositionLayerQuad()
        quad.layerViewport = viewport
        val quadHit = quad.layerViewport?.instanceId == viewportId
        quad.layerViewport = null
        return "camera=" + (cameraId2 == viewportId) + " layer=" + layerHit +
            " plain=" + (camera.customViewport == null) +
            " root=" + (root != null && root.instanceId == tree.getRoot()?.instanceId) +
            " root_title=" + (root?.title != null) +
            " context=" + contextHit + " context_cleared=" + (control.shortcutContext == null) +
            " quad=" + quadHit + " quad_cleared=" + (quad.layerViewport == null) +
            " accessors=" + (camera.getCustomViewport()?.instanceId == camera.customViewport?.instanceId &&
                layer.getCustomViewport()?.instanceId == layer.customViewport?.instanceId &&
                control.getShortcutContext() == null && quad.getLayerViewport() == null)
    }

    /**
     * P5-300 — the accessor *method* spellings the property used to swallow. Every pair below writes through one
     * spelling and reads through the other, so a method that reached a different store than the property cannot pass.
     * Scalars and the two enum families: String, Double, Boolean, Long, `HorizontalAlignment`, `NodeProcessMode`.
     */
    fun api_accessor_methods_scalars(labelId: Long, timerId: Long, nodeId: Long): String {
        val label = godot.scripting.GodotObject.wrap(labelId).asLabel()
        label.setText("method")
        val textProperty = label.text
        label.text = "property"
        val textMethod = label.getText()
        label.setHorizontalAlignment(HorizontalAlignment.RIGHT)
        val alignProperty = label.horizontalAlignment
        label.horizontalAlignment = HorizontalAlignment.CENTER
        val alignMethod = label.getHorizontalAlignment()
        val timer = godot.scripting.GodotObject.wrap(timerId).asTimer()
        timer.setWaitTime(2.5)
        val waitProperty = timer.waitTime
        timer.waitTime = 3.5
        val waitMethod = timer.getWaitTime()
        timer.setOneShot(true)
        val oneProperty = timer.oneShot
        timer.oneShot = false
        val oneMethod = timer.isOneShot()
        val node = godot.scripting.GodotObject.wrap(nodeId).asNode()
        node.setProcessPriority(7L)
        val priorityProperty = node.processPriority
        node.processPriority = 9L
        val priorityMethod = node.getProcessPriority()
        node.setProcessMode(NodeProcessMode.WHEN_PAUSED)
        val modeProperty = node.processMode
        node.processMode = NodeProcessMode.ALWAYS
        val modeMethod = node.getProcessMode()
        return "text=" + (textProperty == "method" && textMethod == "property") +
            " align=" + (alignProperty == HorizontalAlignment.RIGHT && alignMethod == HorizontalAlignment.CENTER) +
            " wait=" + (waitProperty == 2.5 && waitMethod == 3.5) +
            " one=" + (oneProperty && !oneMethod) +
            " priority=" + (priorityProperty == 7L && priorityMethod == 9L) +
            " mode=" + (modeProperty == NodeProcessMode.WHEN_PAUSED && modeMethod == NodeProcessMode.ALWAYS)
    }

    /**
     * The math families, each a data class so `==` is a real component comparison: Vector2, Vector3, Transform3D,
     * Color, Rect2, Vector2i and Transform2D. `modulate` is CanvasItem's and is reached through a Control: the
     * hand-written `godot.scripting.Node2D` extends `Node`, not `CanvasItem` (Node.kt:167), so Sprite2D cannot see it.
     */
    fun api_accessor_methods_math(
        node2Id: Long,
        node3Id: Long,
        spriteId: Long,
        layerId: Long,
        controlId: Long,
    ): String {
        val node2 = godot.scripting.GodotObject.wrap(node2Id).asNode2D()
        node2.setGlobalScale(godot.scripting.Vector2(2.0, 3.0))
        val scaleProperty = node2.globalScale
        node2.globalScale = godot.scripting.Vector2(4.0, 5.0)
        val scaleMethod = node2.getGlobalScale()
        val node3 = godot.scripting.GodotObject.wrap(node3Id).asNode3D()
        node3.setPosition(godot.scripting.Vector3(1.0, 2.0, 3.0))
        val positionProperty = node3.position
        node3.position = godot.scripting.Vector3(4.0, 5.0, 6.0)
        val positionMethod = node3.getPosition()
        val moved = godot.scripting.Transform3D(
            godot.scripting.Basis(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
            godot.scripting.Vector3(7.0, 8.0, 9.0),
        )
        node3.setTransform(moved)
        val transformProperty = node3.transform
        val identity = godot.scripting.Transform3D(
            godot.scripting.Basis(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
            godot.scripting.Vector3(0.0, 0.0, 0.0),
        )
        node3.transform = identity
        val transformMethod = node3.getTransform()
        val canvas = godot.scripting.GodotObject.wrap(controlId).asControl()
        canvas.setModulate(godot.scripting.Color(0.25, 0.5, 0.75, 1.0))
        val modulateProperty = canvas.modulate
        canvas.modulate = godot.scripting.Color(1.0, 0.0, 0.0, 0.5)
        val modulateMethod = canvas.getModulate()
        val sprite = godot.scripting.GodotObject.wrap(spriteId).asSprite2D()
        sprite.setRegionRect(godot.scripting.Rect2(godot.scripting.Vector2(1.0, 2.0), godot.scripting.Vector2(3.0, 4.0)))
        val rectProperty = sprite.regionRect
        sprite.regionRect = godot.scripting.Rect2(godot.scripting.Vector2(5.0, 6.0), godot.scripting.Vector2(7.0, 8.0))
        val rectMethod = sprite.getRegionRect()
        sprite.setFrameCoords(godot.scripting.Vector2i(2, 3))
        val coordsProperty = sprite.frameCoords
        sprite.frameCoords = godot.scripting.Vector2i(4, 5)
        val coordsMethod = sprite.getFrameCoords()
        val layer = godot.scripting.GodotObject.wrap(layerId).asCanvasLayer()
        val shifted = godot.scripting.Transform2D(
            godot.scripting.Vector2(1.0, 0.0), godot.scripting.Vector2(0.0, 1.0), godot.scripting.Vector2(9.0, 10.0),
        )
        layer.setTransform(shifted)
        val layerProperty = layer.transform
        val plain = godot.scripting.Transform2D(
            godot.scripting.Vector2(1.0, 0.0), godot.scripting.Vector2(0.0, 1.0), godot.scripting.Vector2(0.0, 0.0),
        )
        layer.transform = plain
        val layerMethod = layer.getTransform()
        return "scale=" + (scaleProperty == godot.scripting.Vector2(2.0, 3.0) &&
            scaleMethod == godot.scripting.Vector2(4.0, 5.0)) +
            " position=" + (positionProperty == godot.scripting.Vector3(1.0, 2.0, 3.0) &&
                positionMethod == godot.scripting.Vector3(4.0, 5.0, 6.0)) +
            " transform=" + (transformProperty == moved && transformMethod == identity) +
            " modulate=" + (modulateProperty == godot.scripting.Color(0.25, 0.5, 0.75, 1.0) &&
                modulateMethod == godot.scripting.Color(1.0, 0.0, 0.0, 0.5)) +
            " rect=" + (rectProperty == godot.scripting.Rect2(
                godot.scripting.Vector2(1.0, 2.0), godot.scripting.Vector2(3.0, 4.0)) &&
                rectMethod == godot.scripting.Rect2(
                    godot.scripting.Vector2(5.0, 6.0), godot.scripting.Vector2(7.0, 8.0))) +
            " coords=" + (coordsProperty == godot.scripting.Vector2i(2, 3) &&
                coordsMethod == godot.scripting.Vector2i(4, 5)) +
            " layer=" + (layerProperty == shifted && layerMethod == plain)
    }

    /**
     * The name-shaped families and the read-only one. `Resource.resource_name` is the pair whose accessors are named
     * `get_name`/`set_name`, so the method spelling is `getName()`/`setName()` while the property is `resourceName` —
     * the two spellings do not even share a stem. `World2D.canvas` has no setter at all
     * (world_2d.cpp:85 binds `""`), so both spellings are reads against the id GDScript observed.
     */
    fun api_accessor_methods_names(
        controlId: Long,
        playerId: Long,
        worldId: Long,
        canvasId: Long,
        resourceId: Long,
    ): String {
        val control = godot.scripting.GodotObject.wrap(controlId).asControl()
        control.setFocusNext(godot.scripting.NodePath("../sibling"))
        val pathProperty = control.focusNext
        control.focusNext = godot.scripting.NodePath("../other")
        val pathMethod = control.getFocusNext()
        val player = godot.scripting.GodotObject.wrap(playerId).asAudioStreamPlayer()
        player.setBus(godot.scripting.StringName("Master"))
        val busProperty = player.bus
        player.bus = godot.scripting.StringName("Music")
        val busMethod = player.getBus()
        val world = godot.scripting.GodotObject.wrap(worldId).asWorld2D()
        val canvasProperty = world.canvas
        val canvasMethod = world.getCanvas()
        val resource = godot.scripting.GodotObject.wrap(resourceId).asResource()
        resource.setName("method")
        val nameProperty = resource.resourceName
        resource.resourceName = "property"
        val nameMethod = resource.getName()
        return "path=" + (pathProperty == godot.scripting.NodePath("../sibling") &&
            pathMethod == godot.scripting.NodePath("../other")) +
            " bus=" + (busProperty == godot.scripting.StringName("Master") &&
                busMethod == godot.scripting.StringName("Music")) +
            " canvas=" + (canvasProperty.id == canvasId && canvasMethod.id == canvasId) +
            " name=" + (nameProperty == "method" && nameMethod == "property")
    }

    /**
     * Containers, row containers and the nullable object. `points`/`root_nodes`/`tags`/`owner` are written both ways;
     * `exclude` (typedarray::RID) and `polygons` (Array of PackedInt32Array) are read both ways against what GDScript
     * wrote, because their element writers are not part of this slice. The two refusals go through the *method*
     * spelling: `Any()` has no Variant spelling, so the whole call must fail before the engine is reached and the
     * previous value must survive.
     */
    fun api_accessor_methods_containers(
        lineId: Long,
        stateId: Long,
        wavId: Long,
        paramsId: Long,
        polygonId: Long,
        ownedId: Long,
        ownerId: Long,
    ): String {
        val line = godot.scripting.GodotObject.wrap(lineId).asLine2D()
        val first = listOf(godot.scripting.Vector2(0.0, 0.0), godot.scripting.Vector2(3.0, 4.0))
        val second = listOf(godot.scripting.Vector2(5.0, 6.0))
        line.setPoints(first)
        val pointsProperty = line.points
        line.points = second
        val pointsMethod = line.getPoints()
        val state = godot.scripting.GodotObject.wrap(stateId).asGLTFState()
        state.setRootNodes(listOf(1L, 2L))
        val rootsProperty = state.rootNodes
        state.rootNodes = listOf(3L)
        val rootsMethod = state.getRootNodes()
        val wav = godot.scripting.GodotObject.wrap(wavId).asAudioStreamWAV()
        wav.setTags(mapOf("title" to "method"))
        val tagsProperty = wav.tags
        wav.tags = mapOf("title" to "property")
        val tagsMethod = wav.getTags()
        val params = godot.scripting.GodotObject.wrap(paramsId).asPhysicsRayQueryParameters2D()
        val excludeProperty = params.exclude
        val excludeMethod = params.getExclude()
        val polygon = godot.scripting.GodotObject.wrap(polygonId).asPolygon2D()
        val polygonsProperty = polygon.polygons
        val polygonsMethod = polygon.getPolygons()
        val owned = godot.scripting.GodotObject.wrap(ownedId).asNode()
        val owner = godot.scripting.GodotObject.wrap(ownerId).asNode()
        owned.setOwner(owner)
        val ownerProperty = owned.owner?.instanceId
        owned.owner = null
        val ownerMethod = owned.getOwner()
        owned.owner = owner
        val tagsRefused = attempt {
            wav.setTags(mapOf("title" to Any()))
            "UNEXPECTED"
        }
        val polygonsRefused = attempt {
            polygon.setPolygons(listOf(Any()))
            "UNEXPECTED"
        }
        return "points=" + (pointsProperty == first && pointsMethod == second) +
            " roots=" + (rootsProperty == listOf(1L, 2L) && rootsMethod == listOf(3L)) +
            " tags=" + (tagsProperty == mapOf<Any?, Any?>("title" to "method") &&
                tagsMethod == mapOf<Any?, Any?>("title" to "property")) +
            " exclude=" + (excludeProperty == excludeMethod && excludeProperty.size == 2) +
            " polygons=" + (polygonsProperty == polygonsMethod && polygonsProperty.size == 2) +
            " owner=" + (ownerProperty == ownerId && ownerMethod == null && owned.getOwner()?.instanceId == ownerId) +
            " tags_refused=" + tagsRefused + " polygons_refused=" + polygonsRefused +
            " kept=" + (wav.tags == mapOf<Any?, Any?>("title" to "property") && polygon.polygons == polygonsProperty)
    }

    /**
     * X19 (P5-312) — CanvasItem's own members reached through a `Marker2D`: a Node2D descendant that adds no
     * behaviour of its own, so every spelling below is CanvasItem's and nothing else's. While the hand-written
     * `godot.scripting.Node2D` extended `Node` rather than `godot.api.CanvasItem`, all 108 of them were
     * `Unresolved reference` here. Each pair writes through one spelling and reads through the other; the driver
     * then reads the same object through GDScript, so a write that never reached the engine cannot pass.
     */
    fun api_canvas_item_flags(markerId: Long): String {
        val marker = godot.scripting.GodotObject.wrap(markerId).asMarker2D()
        marker.setVisible(false)
        val visibleProperty = marker.visible
        marker.visible = true
        val visibleMethod = marker.isVisible()
        marker.setDrawBehindParent(true)
        val behindProperty = marker.showBehindParent
        marker.showBehindParent = false
        val behindMethod = marker.isDrawBehindParentEnabled()
        marker.setAsTopLevel(true)
        val topProperty = marker.topLevel
        marker.topLevel = false
        val topMethod = marker.isSetAsTopLevel()
        marker.setUseParentMaterial(true)
        val parentProperty = marker.useParentMaterial
        marker.useParentMaterial = false
        val parentMethod = marker.getUseParentMaterial()
        marker.setYSortEnabled(true)
        val sortProperty = marker.ySortEnabled
        marker.ySortEnabled = false
        val sortMethod = marker.isYSortEnabled()
        marker.setZAsRelative(false)
        val relativeProperty = marker.zAsRelative
        marker.zAsRelative = true
        val relativeMethod = marker.isZRelative()
        marker.setZIndex(7L)
        val zProperty = marker.zIndex
        marker.zIndex = 9L
        val zMethod = marker.getZIndex()
        marker.setLightMask(5L)
        val maskProperty = marker.lightMask
        marker.lightMask = 10L
        val maskMethod = marker.getLightMask()
        marker.setVisibilityLayer(3L)
        val layerProperty = marker.visibilityLayer
        marker.visibilityLayer = 8L
        val layerMethod = marker.getVisibilityLayer()
        marker.setVisibilityLayerBit(2L, true)
        return "visible=" + (!visibleProperty && visibleMethod) +
            " behind=" + (behindProperty && !behindMethod) +
            " top=" + (topProperty && !topMethod) +
            " parent_material=" + (parentProperty && !parentMethod) +
            " ysort=" + (sortProperty && !sortMethod) +
            " z_relative=" + (!relativeProperty && relativeMethod) +
            " z=" + (zProperty == 7L && zMethod == 9L) +
            " mask=" + (maskProperty == 5L && maskMethod == 10L) +
            " layer=" + (layerProperty == 3L && layerMethod == 8L) +
            " bits=" + (marker.getVisibilityLayerBit(2L) && marker.getVisibilityLayerBit(3L) &&
                !marker.getVisibilityLayerBit(0L) && marker.visibilityLayer == 12L)
    }

    /**
     * The two Color pairs, the four enum pairs, and the members that answer something other than a scalar: two RIDs,
     * the World2D, the viewport rect, the instance shader parameter, and the material pair whose *property* spelling
     * is still refused for reference-counted ownership (P5-301) while both accessors are generated and run.
     * `set_instance_shader_parameter`/`get_instance_shader_parameter` have no guard at all
     * ([scene/main/canvas_item.cpp:1313-1332](file:///Users/brian/projects/MMORPG/godot/scene/main/canvas_item.cpp#L1313)),
     * so they reach the RenderingServer directly. Headless swaps only the rasterizer: canvas items still go to
     * `RendererCanvasCull`, which keeps instance uniforms in a CPU-side map
     * ([servers/rendering/renderer_canvas_cull.cpp:1993-2005](file:///Users/brian/projects/MMORPG/godot/servers/rendering/renderer_canvas_cull.cpp#L1993)),
     * so the written value really is stored and read back — the driver asserts 0.5, then NIL after clearing.
     */
    fun api_canvas_item_paint(markerId: Long): String {
        val marker = godot.scripting.GodotObject.wrap(markerId).asMarker2D()
        marker.setModulate(godot.scripting.Color(0.25, 0.5, 0.75, 1.0))
        val modulateProperty = marker.modulate
        marker.modulate = godot.scripting.Color(1.0, 0.0, 0.0, 0.5)
        val modulateMethod = marker.getModulate()
        // `real_t` is float, so a Color component survives the round trip only at float width: 0.1 comes back as
        // 0.10000000149011612. The pairs below use exactly representable components, and the quantisation itself is
        // asserted rather than avoided, so the channel's width is a checked fact.
        marker.setSelfModulate(godot.scripting.Color(0.125, 0.25, 0.375, 0.5))
        val selfProperty = marker.selfModulate
        marker.selfModulate = godot.scripting.Color(0.5, 0.625, 0.75, 0.875)
        val selfMethod = marker.getSelfModulate()
        marker.setSelfModulate(godot.scripting.Color(0.1, 0.2, 0.3, 0.4))
        val quantized = marker.getSelfModulate()
        val quantizedAsFloat = quantized.r == 0.1.toFloat().toDouble() && quantized.g == 0.2.toFloat().toDouble() &&
            quantized.b == 0.3.toFloat().toDouble() && quantized.a == 0.4.toFloat().toDouble()
        marker.selfModulate = godot.scripting.Color(0.5, 0.625, 0.75, 0.875)
        marker.setTextureFilter(CanvasItem.TextureFilter.NEAREST)
        val filterProperty = marker.textureFilter
        marker.textureFilter = CanvasItem.TextureFilter.LINEAR
        val filterMethod = marker.getTextureFilter()
        marker.setTextureRepeat(CanvasItem.TextureRepeat.DISABLED)
        val repeatProperty = marker.textureRepeat
        marker.textureRepeat = CanvasItem.TextureRepeat.ENABLED
        val repeatMethod = marker.getTextureRepeat()
        marker.setClipChildrenMode(CanvasItem.ClipChildrenMode.DISABLED)
        val clipProperty = marker.clipChildren
        marker.clipChildren = CanvasItem.ClipChildrenMode.ONLY
        val clipMethod = marker.getClipChildrenMode()
        marker.setOversamplingWithScale(CanvasItem.OversamplingWithScale.DISABLED)
        val oversamplingProperty = marker.oversamplingWithScale
        marker.oversamplingWithScale = CanvasItem.OversamplingWithScale.ENABLED
        val oversamplingMethod = marker.getOversamplingWithScale()
        val world = marker.getWorld2d(this)
        val canvasRid = marker.getCanvas()
        val itemRid = marker.getCanvasItem()
        val rect = marker.getViewportRect()
        val shaderName = StringName("probe_amount")
        marker.setInstanceShaderParameter(shaderName, 0.5)
        val shaderRead = marker.getInstanceShaderParameter(shaderName)
        marker.setInstanceShaderParameter(shaderName, null)
        val shaderCleared = marker.getInstanceShaderParameter(shaderName) == null
        val shaderRefused = attempt {
            marker.setInstanceShaderParameter(shaderName, Any())
            "UNEXPECTED"
        }
        val material = Godot.instantiateRef("CanvasItemMaterial", this)
        marker.setMaterial(material.asCanvasItemMaterial())
        val materialSet = marker.getMaterial(this)?.let { held ->
            (held.instanceId == material.instanceId).also { held.release() }
        }
        marker.setMaterial(null)
        val materialCleared = marker.getMaterial(this) == null
        material.release()
        return "modulate=" + (modulateProperty == godot.scripting.Color(0.25, 0.5, 0.75, 1.0) &&
            modulateMethod == godot.scripting.Color(1.0, 0.0, 0.0, 0.5)) +
            " self=" + (selfProperty == godot.scripting.Color(0.125, 0.25, 0.375, 0.5) &&
                selfMethod == godot.scripting.Color(0.5, 0.625, 0.75, 0.875) && quantizedAsFloat) +
            " filter=" + (filterProperty == CanvasItem.TextureFilter.NEAREST &&
                filterMethod == CanvasItem.TextureFilter.LINEAR) +
            " repeat=" + (repeatProperty == CanvasItem.TextureRepeat.DISABLED &&
                repeatMethod == CanvasItem.TextureRepeat.ENABLED) +
            " clip=" + (clipProperty == CanvasItem.ClipChildrenMode.DISABLED &&
                clipMethod == CanvasItem.ClipChildrenMode.ONLY) +
            " oversampling=" + (oversamplingProperty == CanvasItem.OversamplingWithScale.DISABLED &&
                oversamplingMethod == CanvasItem.OversamplingWithScale.ENABLED) +
            " world=" + (world != null) +
            " canvas=" + (world != null && canvasRid == world.canvas) +
            " item=" + (itemRid.id != 0L) +
            " viewport_rect=" + (marker.getViewport()?.let { rect == it.getVisibleRect() } ?: false) +
            " shader=" + (shaderRead == 0.5) +
            " shader_cleared=" + shaderCleared +
            " material=" + (materialSet == true && materialCleared) +
            " shader_refused=" + shaderRefused +
            " shader_read=" + shaderRead +
            " canvas_id=" + canvasRid.id + " item_id=" + itemRid.id + " world_id=" + (world?.instanceId ?: 0L)
    }

    /**
     * The six transform reads, compared component-for-component with the six GDScript read on the same object in the
     * same frame — [expected] is those 36 doubles in dump order, so no float ever crosses as text. The marker sits
     * under a pivot at (100, 200), which makes the local and global origins differ and gives `get_canvas_transform`
     * a CanvasItem parent to delegate to ([scene/main/canvas_item.cpp:1637-1648](file:///Users/brian/projects/MMORPG/godot/scene/main/canvas_item.cpp#L1637)).
     */
    fun api_canvas_item_transforms(markerId: Long, pivotId: Long, expected: List<Double>): String {
        val marker = godot.scripting.GodotObject.wrap(markerId).asMarker2D()
        val pivot = godot.scripting.GodotObject.wrap(pivotId).asNode2D()
        marker.position = godot.scripting.Vector2(11.0, 13.0)
        marker.setNotifyTransform(true)
        marker.setNotifyLocalTransform(true)
        marker.forceUpdateTransform()
        val read = listOf(
            marker.getTransform(), marker.getGlobalTransform(), marker.getCanvasTransform(),
            marker.getViewportTransform(), marker.getScreenTransform(), marker.getGlobalTransformWithCanvas(),
        )
        val cells = ArrayList<Double>(36)
        for (transform in read) {
            cells.add(transform.x.x); cells.add(transform.x.y)
            cells.add(transform.y.x); cells.add(transform.y.y)
            cells.add(transform.origin.x); cells.add(transform.origin.y)
        }
        val same = expected.size == 36 && cells.indices.all { cells[it] == expected[it] }
        return "expected=" + expected.size + " same=" + same +
            " local=" + (read[0].origin == godot.scripting.Vector2(11.0, 13.0)) +
            " global=" + (read[1].origin == godot.scripting.Vector2(111.0, 213.0)) +
            " parent_canvas=" + (read[2] == pivot.getCanvasTransform()) +
            " notify=" + (marker.isTransformNotificationEnabled() && marker.isLocalTransformNotificationEnabled())
    }

    /**
     * The visibility-tree and input calls. [expected] carries, in order, the two components of
     * `make_canvas_position_local(Vector2(17, 23))`, of `get_global_mouse_position()`, of `get_local_mouse_position()`
     * and of `make_input_local(event).position`, each computed by GDScript on the same object. The second marker sits
     * under a CanvasLayer so `get_canvas_layer_node` has a real answer to give, and the first has none.
     */
    fun api_canvas_item_calls(
        markerId: Long,
        layerMarkerId: Long,
        layerId: Long,
        eventId: Long,
        expected: List<Double>,
    ): String {
        val marker = godot.scripting.GodotObject.wrap(markerId).asMarker2D()
        val layered = godot.scripting.GodotObject.wrap(layerMarkerId).asMarker2D()
        marker.hide()
        val hidden = !marker.isVisible() && !marker.isVisibleInTree()
        marker.show()
        val shown = marker.isVisible() && marker.isVisibleInTree()
        marker.moveToFront()
        marker.queueRedraw()
        val local = marker.makeCanvasPositionLocal(godot.scripting.Vector2(17.0, 23.0))
        val globalMouse = marker.getGlobalMousePosition()
        val localMouse = marker.getLocalMousePosition()
        val event = godot.scripting.GodotObject.wrap(eventId).asInputEvent()
        val xformed = marker.makeInputLocal(this, event)?.asInputEventMouseButtonOrNull()?.position
        val points = listOf(local, globalMouse, localMouse, xformed ?: godot.scripting.Vector2(0.0, 0.0))
        val cells = ArrayList<Double>(8)
        for (point in points) { cells.add(point.x); cells.add(point.y) }
        val same = expected.size == 8 && cells.indices.all { cells[it] == expected[it] }
        return "hidden=" + hidden + " shown=" + shown + " expected=" + expected.size + " same=" + same +
            " xformed=" + (xformed != null) +
            " layer=" + (layered.getCanvasLayerNode()?.instanceId == layerId) +
            " no_layer=" + (marker.getCanvasLayerNode() == null)
    }

    /**
     * X20 (P5-301) — reference counted properties through *property syntax*, which the generator refused outright
     * until an ambient owner existed: a property read is a return value, and the getter's Variant is the only
     * reference the engine hands this side, so `collider.shape` had nowhere to put the lease and every one of the
     * 372 spellings below was `Unresolved reference`. Each pair writes through one channel and reads through the
     * other, and the GDScript driver reads the same object a third time, so a write that never reached the engine
     * cannot pass. Every lease taken here is given back before the call returns — [api_pin_shape_after_clear] is
     * the one that deliberately keeps it.
     */
    fun api_refcounted_shape(colliderId: Long, rectangleId: Long, circleId: Long): String {
        val collider = godot.scripting.GodotObject.wrap(colliderId).asCollisionShape2D()
        val circle = godot.scripting.GodotObject.wrap(circleId).asCircleShape2D()
        // GDScript put the rectangle here through its own property channel before this call, so reading it back
        // through property syntax is the third channel: neither Kotlin write below can account for it.
        val preexisting = collider.shape
        val gdscriptSame = preexisting?.instanceId == rectangleId
        preexisting?.release()
        collider.shape = circle
        val viaAccessor = collider.getShape(this)
        val writeSame = viaAccessor?.instanceId == circleId
        viaAccessor?.release()
        // The ownership read has to happen while the slot is still filled: a cleared slot answers null, which
        // carries no reference to own.
        val viaProperty = collider.shape
        val readSame = viaProperty?.instanceId == circleId
        val readOwns = viaProperty?.ownsReference == true
        viaProperty?.release()
        collider.setShape(null)
        val accessorCleared = collider.shape == null
        collider.shape = circle
        collider.shape = null
        val clearedProperty = collider.shape
        val clearedAccessor = collider.getShape(this)
        val cleared = clearedProperty == null && clearedAccessor == null
        clearedProperty?.release()
        clearedAccessor?.release()
        return "gdscript=" + gdscriptSame + " write=" + writeSame + " read=" + readSame + " owns=" + readOwns +
            " accessor_clear=" + accessorCleared + " cleared=" + cleared
    }

    /**
     * The three paint properties, one of them inherited: `Sprite2D.texture` and `Label.label_settings` are the
     * class's own, while `material` is `CanvasItem`'s reached through a `Sprite2D` — the chain P5-312 restored, so
     * this also says the inherited property spelling resolves and not just the inherited method spelling.
     */
    fun api_refcounted_paint(
        spriteId: Long,
        labelId: Long,
        textureId: Long,
        settingsId: Long,
        materialId: Long,
    ): String {
        val sprite = godot.scripting.GodotObject.wrap(spriteId).asSprite2D()
        val label = godot.scripting.GodotObject.wrap(labelId).asLabel()
        sprite.texture = godot.scripting.GodotObject.wrap(textureId).asTexture2D()
        val textureRead = sprite.getTexture(this)
        val textureSame = textureRead?.instanceId == textureId
        textureRead?.release()
        label.labelSettings = godot.scripting.GodotObject.wrap(settingsId).asLabelSettings()
        val settingsRead = label.labelSettings
        val settingsSame = settingsRead?.instanceId == settingsId
        settingsRead?.release()
        sprite.material = godot.scripting.GodotObject.wrap(materialId).asShaderMaterial()
        val materialRead = sprite.material
        val materialSame = materialRead?.instanceId == materialId
        materialRead?.release()
        sprite.texture = null
        label.labelSettings = null
        sprite.material = null
        val cleared = sprite.texture == null && label.labelSettings == null && sprite.material == null
        return "texture=" + textureSame + " settings=" + settingsSame + " material=" + materialSame +
            " cleared=" + cleared
    }

    /**
     * The 3D and curve properties, plus the one read-only pair in the 372: `Node.multiplayer` has no setter in the
     * dump, so it is a `val` and the engine's own `SceneTree.multiplayer` is what GDScript compares it against.
     * `mesh` is written through property syntax and read through the accessor, `curve` the other way round, so
     * neither direction can pass on the strength of the other.
     */
    fun api_refcounted_scene(
        meshInstanceId: Long,
        pathId: Long,
        lineId: Long,
        markerId: Long,
        meshId: Long,
        curveId: Long,
        gradientId: Long,
    ): String {
        val holder = godot.scripting.GodotObject.wrap(meshInstanceId).asMeshInstance3D()
        val path = godot.scripting.GodotObject.wrap(pathId).asPath2D()
        val line = godot.scripting.GodotObject.wrap(lineId).asLine2D()
        val marker = godot.scripting.GodotObject.wrap(markerId).asMarker2D()
        holder.mesh = godot.scripting.GodotObject.wrap(meshId).asBoxMesh()
        val meshRead = holder.getMesh(this)
        val meshSame = meshRead?.instanceId == meshId
        meshRead?.release()
        path.curve = godot.scripting.GodotObject.wrap(curveId).asCurve2D()
        val curveRead = path.curve
        val curveSame = curveRead?.instanceId == curveId
        curveRead?.release()
        line.gradient = godot.scripting.GodotObject.wrap(gradientId).asGradient()
        val gradientRead = line.getGradient(this)
        val gradientSame = gradientRead?.instanceId == gradientId
        gradientRead?.release()
        val multiplayer = marker.multiplayer
        val multiplayerId = multiplayer?.instanceId ?: 0L
        val multiplayerOwns = multiplayer?.ownsReference == true
        multiplayer?.release()
        holder.mesh = null
        path.curve = null
        line.gradient = null
        val cleared = holder.mesh == null && path.curve == null && line.gradient == null
        return "mesh=" + meshSame + " curve=" + curveSame + " gradient=" + gradientSame +
            " multiplayer=" + multiplayerId + " multiplayer_owns=" + multiplayerOwns + " cleared=" + cleared
    }

    /**
     * The typedarray element shape, which is 22 of the 372 and refuses for a different reason: the *elements* are
     * reference counted, so the read takes one lease per element and all of them or none
     * (`EngineCall.ownedRefList`). `Shortcut.events` is written through the accessor and read through property
     * syntax, then written through property syntax and read through the accessor, so both directions of the
     * element list are exercised. The declared type is `List<InputEvent?>`, not `List<Any?>`.
     */
    fun api_refcounted_events(shortcutId: Long, firstId: Long, secondId: Long): String {
        val shortcut = godot.scripting.GodotObject.wrap(shortcutId).asShortcut()
        val first = godot.scripting.GodotObject.wrap(firstId).asInputEvent()
        val second = godot.scripting.GodotObject.wrap(secondId).asInputEvent()
        shortcut.setEvents(listOf(first, second))
        val read = shortcut.events
        val readSame = read.size == 2 && read[0]?.instanceId == firstId && read[1]?.instanceId == secondId
        val readOwns = read.size == 2 && read.all { it?.ownsReference == true }
        for (event in read) event?.release()
        shortcut.events = listOf(first, second)
        val viaAccessor = shortcut.getEvents(this)
        val writeSame = viaAccessor.size == 2 && viaAccessor[0]?.instanceId == firstId &&
            viaAccessor[1]?.instanceId == secondId
        for (event in viaAccessor) event?.release()
        shortcut.events = emptyList()
        val cleared = shortcut.events
        val clearedSize = cleared.size
        for (event in cleared) event?.release()
        return "read=" + readSame + " owns=" + readOwns + " write=" + writeSame + " cleared=" + (clearedSize == 0)
    }

    /**
     * X25 (P5-301R) — the OpenXR reference-counted list accessors on the engine's own classes. P5-301 turned six
     * zero-arg `List<Any?>` getters into `getX(owner): List<Wrapper?>` and narrowed six setters from `List<Any?>` to
     * `List<Wrapper>`; the property spelling keeps the ambient-owner path, so `set.actions` is the compatible call.
     * This reads `OpenXRActionSet.actions` both ways, writes through the typed setter, and refuses a foreign owner by
     * name — the same `EngineCall.ownedRefList` channel [api_refcounted_events] proves on `Shortcut.events`. The
     * foreign owner is a fresh wrapper for the set's own id: not the mounted script user, so `OwnedRefs.requireOwner`
     * refuses before any lease is taken. Every read lease is released, so the owned ledger returns to baseline.
     */
    fun api_openxr_accessors(setId: Long, actionId: Long): String {
        val set = godot.scripting.GodotObject.wrap(setId).asOpenXRActionSet()
        val action = godot.scripting.GodotObject.wrap(actionId).asOpenXRAction()
        val emptyOk = set.actions.isEmpty()
        set.setActions(listOf(action))
        val viaProperty = set.actions
        val propOk = viaProperty.size == 1 && viaProperty[0]?.instanceId == actionId
        val propOwns = viaProperty.size == 1 && viaProperty.all { it?.ownsReference == true }
        for (element in viaProperty) element?.release()
        val viaMethod = set.getActions(this)
        val methodOk = viaMethod.size == 1 && viaMethod[0]?.instanceId == actionId
        for (element in viaMethod) element?.release()
        val refused = attempt {
            set.getActions(godot.scripting.GodotObject.wrap(setId))
            "read"
        }
        val refusedOk = refused.startsWith("ERROR Reference owner ") &&
            refused.contains("not the current mounted Kotlin script instance")
        set.setActions(emptyList())
        val cleared = set.actions
        val clearedOk = cleared.isEmpty()
        for (element in cleared) element?.release()
        return "empty=$emptyOk prop=$propOk owns=$propOwns method=$methodOk cleared=$clearedOk refused=$refusedOk"
    }

    /**
     * The lease outliving the engine's own property: the read takes a reference for this script instance, the
     * property is then cleared, and the id is handed back so GDScript can show with a weakref that the shape is
     * still alive. Freeing the owner is what releases it — the same shape `api_pin_mesh_after_clear` proves
     * through the accessor, here through property syntax.
     */
    fun api_pin_shape_after_clear(colliderId: Long): Long {
        val collider = godot.scripting.GodotObject.wrap(colliderId).asCollisionShape2D()
        val owned = collider.shape ?: return 0L
        if (!owned.ownsReference) return 0L
        collider.shape = null
        return owned.instanceId
    }

    /**
     * The whole-call refusal on a property write. The wrapper is cast while its object is still alive and only then
     * loses its last reference, so what refuses is the write itself — `NodeAccess.callGenerated`'s argument guard
     * (`NodeAccess.kt:528-531`, counted as `api_call_refused`) — and not an earlier class test. A negative that died
     * at the cast would say nothing about the property channel.
     */
    fun api_refcounted_dead_write(colliderId: Long): String {
        val collider = godot.scripting.GodotObject.wrap(colliderId).asCollisionShape2D()
        val doomed = Godot.instantiateRef("CircleShape2D", this)
        val dead = doomed.asShape2D()
        doomed.release()
        return attempt {
            collider.shape = dead
            "written"
        }
    }

    /** Writes a circle through property syntax so the engine's own serializer has something to save. */
    fun api_refcounted_write_shape(colliderId: Long, radius: Double): String {
        val collider = godot.scripting.GodotObject.wrap(colliderId).asCollisionShape2D()
        val circle = Godot.instantiateRef("CircleShape2D", this)
        circle.asCircleShape2D().radius = radius
        collider.shape = circle.asShape2D()
        circle.release()
        val read = collider.shape
        val written = read != null
        read?.release()
        return "written=$written"
    }

    /** Reads the reloaded instance back through property syntax: a different object than the one written. */
    fun api_refcounted_read_shape(colliderId: Long): String {
        val collider = godot.scripting.GodotObject.wrap(colliderId).asCollisionShape2D()
        val shape = collider.shape ?: return "class=none"
        val circle = shape.asCircleShape2DOrNull()
        val isCircle = circle != null
        val radius = circle?.radius ?: -1.0
        val owns = shape.ownsReference
        shape.release()
        return "circle=$isCircle radius=$radius owns=$owns"
    }

    // X22 (P5-302) — the two answers whose class is unknown until read, through *property syntax*. X12 (P5-155)
    // proved the accessor spelling; the property spelling P5-302 generates takes the same owned channel: a Callable
    // read is copied into a hold for the ambient owner (EngineCall.heldCallable), an Object read is decided while the
    // Variant is alive (EngineCall.ownedObject) — a physics body is a node, answered id-only. Each is compared with
    // GDScript on the same object. The held copies live in fields so they survive the call boundary, exactly as X12's.
    private var heldSpawnProp: godot.scripting.Callable? = null
    private var heldAuthProp: godot.scripting.Callable? = null

    fun api_callable_property_read(spawnerId: Long, multiplayerId: Long, phase: Long): String {
        val spawner = godot.scripting.GodotObject.wrap(spawnerId).asMultiplayerSpawner()
        val multiplayer = godot.scripting.GodotObject.wrap(multiplayerId).asSceneMultiplayer()
        return when (phase) {
            0L -> "empty=${spawner.spawnFunction == null && multiplayer.authCallback == null}"
            1L -> {
                heldSpawnProp = spawner.spawnFunction
                heldAuthProp = multiplayer.authCallback
                "spawn_held=${heldSpawnProp?.isRetained} auth_held=${heldAuthProp?.isRetained} " +
                    "spawn_ran=${heldSpawnProp?.callWith(21L)} auth_ran=${heldAuthProp?.callWith(1L, 21L)} " +
                    "valid=${heldSpawnProp?.isValid() == true && heldAuthProp?.isValid() == true}"
            }
            2L -> {
                val freshSpawn = spawner.spawnFunction
                val freshAuth = multiplayer.authCallback
                val answer = "old_spawn=${heldSpawnProp?.callWith(5L)} new_spawn=${freshSpawn?.callWith(5L)} " +
                    "old_auth=${heldAuthProp?.callWith(1L, 5L)} new_auth=${freshAuth?.callWith(1L, 5L)} " +
                    "fresh_released=${freshSpawn?.release() == true && freshAuth?.release() == true}"
                answer
            }
            3L -> {
                val expiringSpawn = spawner.spawnFunction
                val expiringAuth = multiplayer.authCallback
                heldSpawnProp?.release()
                heldAuthProp?.release()
                heldSpawnProp = expiringSpawn
                heldAuthProp = expiringAuth
                "kept=${expiringSpawn?.isValid() == true && expiringAuth?.isValid() == true}"
            }
            else -> "expired_valid=${heldSpawnProp?.isValid() == true || heldAuthProp?.isValid() == true} " +
                "released=${heldSpawnProp?.release() == true && heldAuthProp?.release() == true} " +
                "again=${heldSpawnProp?.release() == true || heldAuthProp?.release() == true}"
        }
    }

    // The write side through property syntax: clear (SArg.EmptyCallable) then restore (SArg.CallableArg) the same
    // retained copy the read took — the identical marshalling api_optional_callables proves through the accessor.
    // Every read here takes a hold, so every one is released: the four copies balance to zero.
    fun api_callable_property_write(spawnerId: Long, multiplayerId: Long): String {
        val spawner = godot.scripting.GodotObject.wrap(spawnerId).asMultiplayerSpawner()
        val multiplayer = godot.scripting.GodotObject.wrap(multiplayerId).asSceneMultiplayer()
        val spawnCopy = spawner.spawnFunction
        val authCopy = multiplayer.authCallback
        spawner.spawnFunction = null
        multiplayer.authCallback = null
        val cleared = spawner.spawnFunction == null && multiplayer.authCallback == null
        spawner.spawnFunction = spawnCopy
        multiplayer.authCallback = authCopy
        val restoredSpawn = spawner.spawnFunction
        val restoredAuth = multiplayer.authCallback
        val restored = restoredSpawn != null && restoredAuth != null
        spawnCopy?.release()
        authCopy?.release()
        restoredSpawn?.release()
        restoredAuth?.release()
        return "cleared=$cleared restored=$restored"
    }

    // A real physics ray query through property syntax: intersect_ray_into fills the result, then `.collider` (the
    // Object answer whose class is unknown until read) is decided while the Variant is alive — a body is a node, so
    // it comes back id-only, not a reference. The no-hit query answers NIL. 2D and 3D are the same generated shape.
    fun api_collider_property(spaceId: Long, paramsId: Long, resultId: Long, bodyId: Long): String {
        val space = godot.scripting.GodotObject.wrap(spaceId).asPhysicsDirectSpaceState2D()
        val params = godot.scripting.GodotObject.wrap(paramsId).asPhysicsRayQueryParameters2D()
        val result = godot.api.PhysicsIntersectRayResult2D.wrap(resultId)
        val hit = space.intersectRayInto(params, result)
        val collider = result.collider
        val rightClass = collider?.instanceId == bodyId && collider !is godot.scripting.RefCounted
        return "hit=$hit collider=$rightClass"
    }

    fun api_collider_property_miss(spaceId: Long, paramsId: Long, resultId: Long): String {
        val space = godot.scripting.GodotObject.wrap(spaceId).asPhysicsDirectSpaceState2D()
        val params = godot.scripting.GodotObject.wrap(paramsId).asPhysicsRayQueryParameters2D()
        val result = godot.api.PhysicsIntersectRayResult2D.wrap(resultId)
        val hit = space.intersectRayInto(params, result)
        val nil = result.collider == null
        return "hit=$hit nil=$nil"
    }

    fun api_collider_property3d(spaceId: Long, paramsId: Long, resultId: Long, bodyId: Long): String {
        val space = godot.scripting.GodotObject.wrap(spaceId).asPhysicsDirectSpaceState3D()
        val params = godot.scripting.GodotObject.wrap(paramsId).asPhysicsRayQueryParameters3D()
        val result = godot.api.PhysicsIntersectRayResult3D.wrap(resultId)
        val hit = space.intersectRayInto(params, result)
        val collider = result.collider
        val rightClass = collider?.instanceId == bodyId && collider !is godot.scripting.RefCounted
        return "hit=$hit collider=$rightClass"
    }

    fun api_collider_property3d_miss(spaceId: Long, paramsId: Long, resultId: Long): String {
        val space = godot.scripting.GodotObject.wrap(spaceId).asPhysicsDirectSpaceState3D()
        val params = godot.scripting.GodotObject.wrap(paramsId).asPhysicsRayQueryParameters3D()
        val result = godot.api.PhysicsIntersectRayResult3D.wrap(resultId)
        val hit = space.intersectRayInto(params, result)
        val nil = result.collider == null
        return "hit=$hit nil=$nil"
    }

    // The whole-call refusal on the property read: a wrapper pointed at an ordinary node is refused by name at the
    // receiver cast (NodeAccess.objectOf, "is not a PhysicsIntersectRayResult2D") before anything is sent to the
    // engine. runCatching, not attempt, so a non-IllegalStateException cannot escape and abort the driver (X20's
    // lesson); the refusal is caught inside the function, so boundary stays 0 and no slot is carved.
    fun api_collider_property_wrong(nodeId: Long): String {
        val wrong = godot.api.PhysicsIntersectRayResult2D.wrap(nodeId)
        val failure = runCatching { wrong.collider }.exceptionOrNull()
        return "refused=${failure != null} named=${failure?.message?.contains("is not a PhysicsIntersectRayResult2D") == true}"
    }

    // X23 (P5-303) — the one Dictionary property whose engine answer keys are Arrays: `Translation.messages`
    // builds `[msgctxt, msgid]` keys (translation.cpp:63) and an Array of translated strings as each value. The
    // named opt-in read (EngineCall.arrayKeyDictionary) carries those Array keys as Kotlin Lists; every other
    // Dictionary path keeps its text/value-key rule. GDScript writes the multi-context Array keys, this reads them
    // back, and GDScript independently reads the same object. attempt keeps a refused read an assertion failure.
    fun api_array_key_dictionary(translationId: Long): String {
        val translation = godot.scripting.GodotObject.wrap(translationId).asTranslation()
        return attempt {
            val messages = translation.messages
            val rows = messages.entries.map { (key, value) ->
                (key as List<*>).joinToString("|") + "=>" + (value as List<*>).joinToString(",")
            }.sorted()
            "size=" + messages.size + " rows=" + rows.joinToString(";") +
                " ctx1=" + (messages[listOf("ctx1", "shared")] as List<*>).joinToString(",") +
                " key_is_list=" + (messages.keys.first() is List<*>)
        }
    }

    // X23 edges — the empty dictionary round-trips, and a wrong-type key write is refused *whole* by the unchanged
    // write path (signalArgument's Map rule still requires String keys, SignalArguments.kt:210), leaving the prior
    // value intact. This proves the read-only opt-in did not widen writes. The read back is the Array-key form.
    fun api_array_key_dictionary_edges(translationId: Long): String {
        val translation = godot.scripting.GodotObject.wrap(translationId).asTranslation()
        val empty = attempt { translation.messages = emptyMap(); "size=" + translation.messages.size }
        val setup = attempt { translation.messages = mapOf("keep" to "kept"); "ok" }
        val wrong = attempt { translation.messages = mapOf(123L to "x"); "UNEXPECTED" }
        val kept = attempt { (translation.messages[listOf("", "keep")] as List<*>).joinToString(",") }
        return "empty=$empty setup=$setup wrong=$wrong kept=$kept"
    }

    /**
     * X25 (P5-332) — a typed-array answer carries its element type. C# emits `Godot.Collections.Array<T>` for every
     * `typedarray::T` the dump declares (bindings_generator.cpp:5012-5020, appended to the property type at :2785);
     * this binding erased all 166 of them to `List<Any?>`, so every caller had to cast each element by hand.
     *
     * Each declaration below names the element type and casts nothing, which is the compile-time half of the claim:
     * against the erased surface every one of them is a type mismatch. The values are the runtime half, and the
     * driver reads the same objects through GDScript. `Projection` and `Rect2` answer empty here — no XR interface
     * is initialized and the headless DisplayServer keeps the base's empty cutout list (display_server.h:309) — so
     * the driver compares its own count rather than a non-empty one.
     */
    fun api_typed_array_elements(codeId: Long, controlId: Long, gridId: Long, cameraId: Long): String {
        val code = godot.scripting.GodotObject.wrap(codeId).asCodeEdit()
        val control = godot.scripting.GodotObject.wrap(controlId).asControl()
        val grid = godot.scripting.GodotObject.wrap(gridId).asGridMap()
        val camera = godot.scripting.GodotObject.wrap(cameraId).asCamera3D()
        val prefixes: List<String> = code.codeCompletionPrefixes
        val prefixesMethod: List<String> = code.getCodeCompletionPrefixes()
        val guidelines: List<Long> = code.lineLengthGuidelines
        val guidelinesMethod: List<Long> = code.getLineLengthGuidelines()
        val nodes: List<godot.scripting.NodePath> = control.accessibilityControlsNodes
        val nodesMethod: List<godot.scripting.NodePath> = control.getAccessibilityControlsNodes()
        val properties: List<Map<String, Any?>> = control.getPropertyList()
        val cells: List<godot.scripting.Vector3i> = grid.getUsedCells()
        val cellsByItem: List<godot.scripting.Vector3i> = grid.getUsedCellsByItem(0L)
        val frustum: List<godot.scripting.Plane> = camera.getFrustum()
        val line: List<godot.scripting.Vector2i> =
            Geometry2D.bresenhamLine(godot.scripting.Vector2i(0, 0), godot.scripting.Vector2i(3, 1))
        val projections: List<godot.scripting.Projection> =
            XRServer.getCameraProjections(StringName(""), 1.0, 0.1, 100.0)
        val cutouts: List<godot.scripting.Rect2> = DisplayServer.getDisplayCutouts()
        return "prefixes=" + (prefixes == listOf(".", "(") && prefixesMethod == prefixes) +
            " guidelines=" + (guidelines == listOf(80L, 120L) && guidelinesMethod == guidelines) +
            " nodes=" + (nodes.map { it.path } == listOf("../Peer", "Child") && nodesMethod == nodes) +
            " dict=" + (properties.isNotEmpty() && properties.all { it["name"] is String } &&
                properties.any { it["name"] == "tooltip_text" }) +
            " cells=" + cells.joinToString(",") { "${it.x}:${it.y}:${it.z}" } +
            " cells_by_item=" + (cellsByItem == cells) +
            " frustum=" + frustum.size +
            " line=" + line.joinToString(",") { "${it.x}:${it.y}" } +
            " projections=" + projections.size + " cutouts=" + cutouts.size
    }

    /**
     * X25 containers — the same element rule where the element is itself a container. A `Dictionary` element is
     * `Map<String, Any?>` because the container walk keeps only text keys (GodotContainers.kt:1005); a packed-array
     * or untyped `Array` element is a row, and the walk answers each row as `List<Any?>` (GodotContainers.kt:1002),
     * so the generated read checks every row element rather than trusting the outer list.
     */
    fun api_typed_array_containers(queryId: Long, skinId: Long, modelId: Long, stateId: Long, oggId: Long): String {
        val query = godot.scripting.GodotObject.wrap(queryId).asPhysicsRayQueryParameters2D()
        val skin = godot.scripting.GodotObject.wrap(skinId).asGLTFSkin()
        val model = godot.scripting.GodotObject.wrap(modelId).asGLTFObjectModelProperty()
        val state = godot.scripting.GodotObject.wrap(stateId).asGLTFState()
        val ogg = godot.scripting.GodotObject.wrap(oggId).asOggPacketSequence()
        val excluded: List<godot.scripting.RID> = query.exclude
        val excludedMethod: List<godot.scripting.RID> = query.getExclude()
        val binds: List<godot.scripting.Transform3D> = skin.inverseBinds
        val bindsMethod: List<godot.scripting.Transform3D> = skin.getInverseBinds()
        val pointers: List<List<String>> = model.getJsonPointers()
        val buffers: List<List<Long>> = state.getBuffers()
        val packets: List<List<Any?>> = ogg.getPacketData()
        val square = listOf(
            godot.scripting.Vector2(0.0, 0.0), godot.scripting.Vector2(4.0, 0.0),
            godot.scripting.Vector2(4.0, 4.0), godot.scripting.Vector2(0.0, 4.0),
        )
        val shifted = square.map { godot.scripting.Vector2(it.x + 2.0, it.y + 2.0) }
        val clipped: List<List<godot.scripting.Vector2>> = Geometry2D.intersectPolygons(square, shifted)
        val bind = godot.scripting.Transform3D(
            godot.scripting.Basis(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
            godot.scripting.Vector3(1.0, 2.0, 3.0),
        )
        return "exclude=" + (excluded.size == 1 && excludedMethod == excluded &&
            excluded.first().id != 0L) +
            " binds=" + (binds == listOf(bind) && bindsMethod == binds) +
            " pointers=" + (pointers == listOf(listOf("nodes", "0"), listOf("materials", "1"))) +
            " buffers=" + (buffers == listOf(listOf(0L, 127L, 255L), emptyList())) +
            " packets=" + (packets == listOf(listOf(listOf(0L, 127L, 255L)), emptyList())) +
            " clipped=" + clipped.size + "/" + (clipped.firstOrNull()?.size ?: -1)
    }

    /** X25 contacts — `collide_shape` answers the contact points themselves, a `Vector2`/`Vector3` per element. */
    fun api_typed_array_shape(space2Id: Long, params2Id: Long, space3Id: Long, params3Id: Long): String {
        val space2 = godot.scripting.GodotObject.wrap(space2Id).asPhysicsDirectSpaceState2D()
        val params2 = godot.scripting.GodotObject.wrap(params2Id).asPhysicsShapeQueryParameters2D()
        val space3 = godot.scripting.GodotObject.wrap(space3Id).asPhysicsDirectSpaceState3D()
        val params3 = godot.scripting.GodotObject.wrap(params3Id).asPhysicsShapeQueryParameters3D()
        val contacts2: List<godot.scripting.Vector2> = space2.collideShape(params2)
        val contacts3: List<godot.scripting.Vector3> = space3.collideShape(params3)
        return "contacts2=" + contacts2.size + " contacts3=" + contacts3.size +
            " finite2=" + contacts2.all { it.x.isFinite() && it.y.isFinite() } +
            " finite3=" + contacts3.all { it.x.isFinite() && it.y.isFinite() && it.z.isFinite() }
    }

    fun api_debug_color_key_preview(): Boolean {
        val nativeDistinct = linkedMapOf<Any, Long>(
            godot.scripting.Color(0.5, 0.25, 0.75, 1.0) to 11L,
            godot.scripting.Color(0.5, 0.25, 0.75, 0.5) to 12L,
            "color" to 13L,
        )
        val roundedAlias = linkedMapOf(
            godot.scripting.Color(0.5, 0.0, 0.0) to 1L,
            godot.scripting.Color(0.5000000000000001, 0.0, 0.0) to 2L,
        )
        val zeroAlias = linkedMapOf(
            godot.scripting.Color(0.0, 0.0, 0.0) to 1L,
            godot.scripting.Color(-0.0, 0.0, 0.0) to 2L,
        )
        val nanKey = mapOf(godot.scripting.Color(Double.NaN, 0.0, 0.0) to 3L)
        val overflowKey = mapOf(godot.scripting.Color(1.0e100, 0.0, 0.0) to 4L)
        return nativeDistinct.size == 3 && roundedAlias.size == 2 && zeroAlias.size == 2 &&
            nanKey.size == 1 && overflowKey.size == 1
    }

    fun api_debug_array_key_preview(): Boolean {
        val exact = linkedMapOf<Any, Long>(emptyList<String>() to 1L, listOf("📖", "Open") to 2L, "not an array" to 3L)
        val exactlyFull = mapOf(List(63) { "x" } to 7L)
        val overItems = mapOf(List(64) { "x" } to 8L)
        val overText = mapOf(listOf("x".repeat(4097)) to 9L)
        val changing = mutableListOf("before")
        val aliased = linkedMapOf(listOf("same") to 1L, changing to 2L)
        changing[0] = "same"
        val nestedKey = mapOf(listOf(listOf("nested")) to 3L)
        val invalidText = mapOf(listOf("\uD800") to 4L)
        return exact.size == 3 && exactlyFull.size == 1 && overItems.size == 1 && overText.size == 1 &&
            aliased.size == 2 && nestedKey.size == 1 && invalidText.size == 1
    }

    private fun measured(block: () -> String): String {
        val before = SlotLedger.reading()
        val answer = block()
        val after = SlotLedger.reading()
        return answer + " slots=" + delta(before, after, 0, 3) + " ret=" + delta(before, after, 4, 5)
    }

    private fun delta(before: LongArray, after: LongArray, first: Int, last: Int): String {
        val cells = ArrayList<String>(last - first + 1)
        for (index in first..last) cells.add((after[index] - before[index]).toString())
        return cells.joinToString("/")
    }

    private fun attempt(block: () -> String): String {
        return try {
            block()
        } catch (failure: IllegalStateException) {
            "ERROR " + failure.message
        }
    }
}
