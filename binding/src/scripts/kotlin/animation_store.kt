// P5-334 — matrix 1.5 动画: the Animation resource, the mixer/player/tree playback chain, the state machine and
// blend graphs, the authoring nodes, SpriteFrames and the two animated sprites, driven from Kotlin through the
// generated engine API. scene/animation_probe.gd is the GDScript twin: it builds the same rig independently and
// hands its engine-computed floats IN, so no cell embeds a float spelling.
//
// The C# baseline column said "全 ClassDB 面", a document inference. The measured census
// (logs/qoder-parity/p5334-inventory.log) is 33 classes / 580 members / 570 generated / 10 skipped, and the ten
// skipped members are ALL authoring virtuals: C# emits them `public virtual` with a `return default` body
// (modules/mono/editor/bindings_generator.cpp:3080-3113), Kotlin emits nothing. They are not callable engine
// methods on either side — GDVIRTUAL_BIND (core/object/object.h:142) goes through ClassDB::add_virtual_method
// (core/object/class_db.cpp:1667-1696), which sets METHOD_FLAG_VIRTUAL and pushes into classes[].virtual_methods,
// NEVER the MethodBind table, so Object::has_method (object.cpp:738-758) and Object::callp (:902-906) both miss
// them and get_method_list lists them only under DEBUG_ENABLED (class_db.cpp:926-949). kotlin_virtual therefore
// compares the REGISTRATION predicates, which ARE bound Object methods on both sides; the declaration gap stays
// a named gap of this row.
//
// Six answers are `typedarray::StringName` — C# Array<StringName>, Kotlin List<Any?> with the element type erased
// (the P5-332(b) gap, witnessed six times here). Four are PACKED arrays: C# string[] / float[], Kotlin
// List<String> / List<Double>. Scalar widths come from the dump's `meta` slot, not the declared type
// (bindings_generator.cpp:3697-3757): 241 of the 320 two-language slots differ, and kotlin_width measures the
// eight named ones with 0.1, which is NOT float32-exact. 147 constants across 27 reachable enum types are spelled
// differently in the two languages (10 `Enum` suffixes, 4 cross-class collisions, Kotlin's Error -> GodotError),
// so kotlin_enum prints the ENGINE integer under the ENGINE name. 41 methods carry a compat hash, giving C# 15
// extra overloads and 4 same-arity type pairs; kotlin_compat calls the CURRENT signature explicitly.
//
// Headless facts the cells depend on, all measured rather than guessed:
//   * track_move_up swaps with idx+1 and track_move_down with idx-1 (animation.cpp:4020-4034), the opposite of the
//     intuitive reading, and each is a silent no-op at its own boundary.
//   * every readback is captured BEFORE the destructive tail: remove_track/clear leave the index out of bounds and
//     the engine would answer false instead of the value the cell means to witness. Animation.clear() also resets
//     length to 1.0 and loop_mode to 0.
//   * get_section_start_time/get_section_end_time/has_section ERR_FAIL with "AnimationPlayer has no current
//     animation." when nothing is playing (animation_player.cpp:758/771/776), so every section read follows a play.
//   * setting autoplay on a player already in the scene WARNs "Setting autoplay after the node has been added to
//     the scene has no effect", so the autoplay round-trip runs on a player that was never added.
//   * AnimationNodeBlendSpace2D WARNs on an unnamed blend point (animation_blend_space_2d.cpp:75) and add_triangle
//     ERR_FAILs on a duplicate when auto_triangles already built it (:290), so auto_triangles is turned OFF first.
//   * AnimationNodeExtension.is_looping/get_remaining_time ERR_FAIL unless the array has EXACTLY six floats
//     (animation_node_extension.cpp:48-77): [length, position, delta, loop_mode, will_end, is_infinity].
//   * a method track resolves against the mixer's root_node (animation_mixer.cpp:730-733, :901-912), so path "."
//     with root_node ".." targets THIS store, and the call is synchronous under METHOD_IMMEDIATE (:1721-1730).
//   * each cell frees its own rig: Godot auto-renames a second "Target"/"Player"/"Tree", which would break the
//     NodePath resolution the later cells depend on.
//
// Out of scope, named rather than silently dropped: audio tracks (headless has no audio driver), real device
// playback timing (the criterion uses manual advance()), root motion on a moving skeleton, AnimationNodeExtension
// authoring, movie-maker mode, and the Tween family's own members. METHOD_DEFERRED is exercised as a property
// round-trip only: delivering a deferred call would need a frame boundary inside a synchronous cell, and the
// queued callable would outlive the freed rig.
package test.project

import godot.api.*
import godot.scripting.Color
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.NodePath
import godot.scripting.Quaternion
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.Vector2
import godot.scripting.Vector3

class AnimationStore : Node() {
    private val held = mutableListOf<RefCounted>()
    private val kids = mutableListOf<Node>()
    private var methodHits = 0L
    private var methodArg = 0L

    private fun ref(className: String): RefCounted = Godot.instantiateRef(className, this).also { held.add(it) }

    /** Every owner-taking getter hands back an OWNING wrapper; keeping it here is what makes teardown complete. */
    private fun <T : RefCounted> own(value: T?): T? {
        if (value != null) held.add(value)
        return value
    }

    private fun kid(className: String): Node = Godot.instantiate(className).also { kids.add(it); addChild(it) }

    private fun teardown() {
        for (node in kids.asReversed()) {
            val tree = node.asAnimationTreeOrNull()
            if (tree != null) tree.active = false
            node.free()
        }
        kids.clear()
        for (lease in held.asReversed()) lease.release()
        held.clear()
    }

    /** typedarray::StringName elements arrive as StringName, plain Array elements as String — one join for both. */
    private fun names(list: List<Any?>): String =
        list.joinToString(",") { (it as? StringName)?.text ?: it.toString() }

    private fun order(a: Animation): String =
        (0L until a.getTrackCount()).joinToString(",") { a.trackGetPath(it).toString() }

    fun kotlin_reset(): String {
        methodHits = 0L
        methodArg = 0L
        return "reset"
    }

    // phase1l.gd mounts every res://scripts/*.kt and calls kotlin_state(); a store that built nodes here would
    // leave them behind in every other probe.
    fun kotlin_state(): String = "script=AnimationStore hits=$methodHits arg=$methodArg"

    /** The engine calls this from the method track; the name is the store's own, never handed in. */
    fun kotlin_anim_target(v: Long) {
        methodHits += 1L
        methodArg = v
    }

    // --- the shared rig ---------------------------------------------------------------------------------------
    private fun rig(withTree: Boolean): Rig {
        val target = kid("Node2D").asNode2D()
        target.name = "Target"
        val anim = ref("Animation").asAnimation()
        anim.length = 2.0
        val vt = anim.addTrack(Animation.TrackType.VALUE)
        anim.trackSetPath(vt, NodePath("Target:position"))
        anim.trackInsertKey(vt, 0.0, Vector2(0.0, 0.0))
        anim.trackInsertKey(vt, 2.0, Vector2(20.0, 40.0))
        val lib = ref("AnimationLibrary").asAnimationLibrary()
        lib.addAnimation(StringName("run"), anim)
        val player = kid("AnimationPlayer").asAnimationPlayer()
        player.name = "Player"
        player.addAnimationLibrary(StringName(""), lib)
        player.rootNode = NodePath("..")
        player.deterministic = true
        player.callbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.MANUAL
        var tree: AnimationTree? = null
        var sm: AnimationNodeStateMachine? = null
        if (withTree) {
            sm = ref("AnimationNodeStateMachine").asAnimationNodeStateMachine()
            val na = ref("AnimationNodeAnimation").asAnimationNodeAnimation()
            na.animation = StringName("run")
            sm.addNode(StringName("walk"), na, Vector2(10.0, 20.0))
            val nb = ref("AnimationNodeAnimation").asAnimationNodeAnimation()
            nb.animation = StringName("run")
            sm.addNode(StringName("idle"), nb, Vector2(30.0, 40.0))
            val tr = ref("AnimationNodeStateMachineTransition").asAnimationNodeStateMachineTransition()
            tr.xfadeTime = 0.25
            tr.switchMode = AnimationNodeStateMachineTransition.SwitchMode.AT_END
            tr.advanceMode = AnimationNodeStateMachineTransition.AdvanceMode.ENABLED
            sm.addTransition(StringName("walk"), StringName("idle"), tr)
            tree = kid("AnimationTree").asAnimationTree()
            tree.name = "Tree"
            tree.treeRoot = sm
            tree.animPlayer = NodePath("../Player")
            tree.active = true
            tree.deterministic = true
            tree.callbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.MANUAL
        }
        return Rig(target, anim, player, tree, sm, vt)
    }

    private inline fun <R> withPlayback(tree: AnimationTree, use: (AnimationNodeStateMachinePlayback) -> R): R {
        val lease = tree.getRef("parameters/playback", this) ?: error("the tree has no playback parameter")
        held.add(lease)
        return use(lease.asAnimationNodeStateMachinePlayback())
    }

    // --- 1.5 Animation: the resource surface, track surgery, keys and markers ----------------------------------
    fun kotlin_resource(): String {
        val a = ref("Animation").asAnimation()
        a.length = 2.0
        a.step = 0.25
        a.loopMode = Animation.LoopMode.LINEAR
        val t = a.addTrack(Animation.TrackType.VALUE)
        a.trackSetPath(t, NodePath("Target:position"))
        a.trackInsertKey(t, 0.0, Vector2(0.0, 0.0))
        a.trackInsertKey(t, 2.0, Vector2(20.0, 40.0))
        val t2 = a.addTrack(Animation.TrackType.VALUE, 0L)
        a.trackSetPath(t2, NodePath("Target:rotation"))
        val o1 = order(a)
        a.trackMoveDown(1L)
        val o2 = order(a)
        a.trackMoveUp(0L)
        val o3 = order(a)
        a.trackMoveTo(1L, 0L)
        val o4 = order(a)
        a.trackSwap(0L, 1L)
        val o5 = order(a)
        a.trackSetEnabled(1L, false)
        a.trackSetImported(1L, true)
        a.trackSetKeyValue(1L, 1L, Vector2(15.0, 30.0))
        a.trackSetKeyTime(1L, 1L, 1.5)
        a.trackSetKeyTransition(1L, 1L, 2.0)
        val found = a.trackFindKey(1L, 1.5, Animation.FindMode.EXACT)
        a.trackSetInterpolationType(1L, Animation.InterpolationType.LINEAR)
        a.trackSetInterpolationLoopWrap(1L, true)
        a.valueTrackSetUpdateMode(1L, Animation.UpdateMode.DISCRETE)
        val lengthOk = a.length == 2.0
        val stepOk = a.step == 0.25
        val loop = a.loopMode.value
        val type = a.trackGetType(1L).value
        val path = a.trackGetPath(1L).toString()
        val find = a.findTrack(NodePath("Target:position"), Animation.TrackType.VALUE)
        val enabled = a.trackIsEnabled(1L)
        val imported = a.trackIsImported(1L)
        val keys = a.trackGetKeyCount(1L)
        val keyval = a.trackGetKeyValue(1L, 1L) == Vector2(15.0, 30.0)
        val keytime = a.trackGetKeyTime(1L, 1L) == 1.5
        val trans = a.trackGetKeyTransition(1L, 1L) == 2.0
        val interp = a.trackGetInterpolationType(1L).value
        val wrap = a.trackGetInterpolationLoopWrap(1L)
        val update = a.valueTrackGetUpdateMode(1L).value
        a.trackRemoveKeyAtTime(1L, 1.5)
        val afterTime = a.trackGetKeyCount(1L)
        a.trackRemoveKey(1L, 0L)
        val afterKey = a.trackGetKeyCount(1L)
        a.addMarker(StringName("start"), 0.5)
        a.addMarker(StringName("mid"), 1.0)
        a.setMarkerColor(StringName("mid"), Color(1.0, 0.0, 0.0, 1.0))
        val marker = a.hasMarker(StringName("mid"))
        val at = a.getMarkerAtTime(1.0).text
        val next = a.getNextMarker(0.5).text
        val prev = a.getPrevMarker(1.0).text
        val mtime = a.getMarkerTime(StringName("mid")) == 1.0
        val names1 = a.getMarkerNames().joinToString(",")
        val color = a.getMarkerColor(StringName("mid")) == Color(1.0, 0.0, 0.0, 1.0)
        a.removeMarker(StringName("start"))
        val names2 = a.getMarkerNames().joinToString(",")
        val tracks = a.getTrackCount()
        a.removeTrack(0L)
        val removed = a.getTrackCount()
        a.clear()
        val cleared = a.getTrackCount()
        teardown()
        return "len=$lengthOk step=$stepOk loop=$loop tracks=$tracks type=$type path=$path find=$find" +
            " o1=$o1 o2=$o2 o3=$o3 o4=$o4 o5=$o5" +
            " enabled=$enabled imported=$imported keys=$keys keyval=$keyval keytime=$keytime trans=$trans findkey=$found" +
            " interp=$interp wrap=$wrap update=$update aftertime=$afterTime afterkey=$afterKey" +
            " marker=$marker at=$at next=$next prev=$prev mtime=$mtime names=$names1 color=$color names2=$names2" +
            " removed=$removed cleared=$cleared"
    }

    // --- 1.5 the engine's own interpolation, read not guessed --------------------------------------------------
    fun kotlin_interpolate(
        posX: Double, posY: Double, posZ: Double,
        rotX: Double, rotY: Double, rotZ: Double, rotW: Double,
        sclX: Double, sclY: Double, sclZ: Double,
        shape: Double, valueX: Double, valueY: Double, bez: Double,
        inhX: Double, inhY: Double, outhX: Double, outhY: Double,
    ): String {
        val a = ref("Animation").asAnimation()
        a.length = 2.0
        val pt = a.addTrack(Animation.TrackType.POSITION_3D)
        a.trackSetPath(pt, NodePath("Target:position"))
        a.positionTrackInsertKey(pt, 0.0, Vector3(0.0, 0.0, 0.0))
        a.positionTrackInsertKey(pt, 2.0, Vector3(10.0, 20.0, 30.0))
        val rt = a.addTrack(Animation.TrackType.ROTATION_3D)
        a.trackSetPath(rt, NodePath("Target:rotation"))
        a.rotationTrackInsertKey(rt, 0.0, Quaternion(0.0, 0.0, 0.0, 1.0))
        a.rotationTrackInsertKey(rt, 2.0, Quaternion(0.0, 0.0, 1.0, 0.0))
        val st = a.addTrack(Animation.TrackType.SCALE_3D)
        a.trackSetPath(st, NodePath("Target:scale"))
        a.scaleTrackInsertKey(st, 0.0, Vector3(1.0, 1.0, 1.0))
        a.scaleTrackInsertKey(st, 2.0, Vector3(3.0, 3.0, 3.0))
        val bt = a.addTrack(Animation.TrackType.BLEND_SHAPE)
        a.trackSetPath(bt, NodePath("Target:shape"))
        a.blendShapeTrackInsertKey(bt, 0.0, 0.0)
        a.blendShapeTrackInsertKey(bt, 2.0, 1.0)
        val vt = a.addTrack(Animation.TrackType.VALUE)
        a.trackSetPath(vt, NodePath("Target:position"))
        a.trackInsertKey(vt, 0.0, Vector2(0.0, 0.0))
        a.trackInsertKey(vt, 2.0, Vector2(20.0, 40.0))
        val bz = a.addTrack(Animation.TrackType.BEZIER)
        a.trackSetPath(bz, NodePath("Target:custom"))
        a.bezierTrackInsertKey(bz, 0.0, 0.0)
        a.bezierTrackInsertKey(bz, 2.0, 10.0, Vector2(-0.25, 0.0), Vector2(0.25, 0.0))
        val pos = a.positionTrackInterpolate(pt, 1.0)
        val rot = a.rotationTrackInterpolate(rt, 1.0)
        val scl = a.scaleTrackInterpolate(st, 1.0)
        val blendShape = a.blendShapeTrackInterpolate(bt, 1.0)
        val value = a.valueTrackInterpolate(vt, 1.0, false) as Vector2
        val bezier = a.bezierTrackInterpolate(bz, 1.0)
        val inh = a.bezierTrackGetKeyInHandle(bz, 1L)
        val outh = a.bezierTrackGetKeyOutHandle(bz, 1L)
        teardown()
        return "pos=" + (pos.x == posX && pos.y == posY && pos.z == posZ) +
            " rot=" + (rot.x == rotX && rot.y == rotY && rot.z == rotZ && rot.w == rotW) +
            " scale=" + (scl.x == sclX && scl.y == sclY && scl.z == sclZ) +
            " shape=" + (blendShape == shape) +
            " value=" + (value.x == valueX && value.y == valueY) +
            " bezier=" + (bezier == bez) +
            " handles=" + (inh.x == inhX && inh.y == inhY && outh.x == outhX && outh.y == outhY)
    }

    // --- 1.5 AnimationLibrary and the mixer's library table ----------------------------------------------------
    fun kotlin_library(): String {
        val a = ref("Animation").asAnimation()
        a.length = 2.0
        val lib = ref("AnimationLibrary").asAnimationLibrary()
        val err = lib.addAnimation(StringName("run"), a).value
        val got = own(lib.getAnimation(this, StringName("run")))
        val list1 = names(lib.getAnimationList())
        lib.renameAnimation(StringName("run"), StringName("dash"))
        val list2 = names(lib.getAnimationList())
        lib.addAnimation(StringName("rest"), a)
        val list3 = names(lib.getAnimationList())
        lib.removeAnimation(StringName("rest"))
        val list4 = names(lib.getAnimationList())
        val lib2 = ref("AnimationLibrary").asAnimationLibrary()
        lib2.addAnimation(StringName("walk"), a)
        val player = kid("AnimationPlayer").asAnimationPlayer()
        player.name = "Player"
        val adderr = player.addAnimationLibrary(StringName(""), lib).value
        player.addAnimationLibrary(StringName("extra"), lib2)
        val liblist1 = names(player.getAnimationLibraryList())
        player.renameAnimationLibrary(StringName("extra"), StringName("extra2"))
        val liblist2 = names(player.getAnimationLibraryList())
        val animlist = player.getAnimationList().joinToString(",")
        val find = player.findAnimation(a).text
        val findlib = player.findAnimationLibrary(a).text
        val haslib = player.hasAnimationLibrary(StringName(""))
        val gotlib = own(player.getAnimationLibrary(this, StringName(""))) != null
        val hasanim = player.hasAnimation(StringName("dash"))
        val gotanim = own(player.getAnimation(this, StringName("dash"))) != null
        player.removeAnimationLibrary(StringName("extra2"))
        val removedlib = player.hasAnimationLibrary(StringName("extra2"))
        val libcount = player.getAnimationLibraryList().size
        val has = lib.hasAnimation(StringName("dash"))
        val gotOk = got != null
        val lenOk = got?.length == 2.0
        val size = lib.getAnimationListSize()
        teardown()
        return "err=$err adderr=$adderr has=$has got=$gotOk len=$lenOk list=$list1 size=$size renamed=$list2" +
            " added=$list3 removed=$list4 haslib=$haslib gotlib=$gotlib liblist=$liblist1 librenamed=$liblist2" +
            " hasanim=$hasanim gotanim=$gotanim animlist=$animlist find=$find findlib=$findlib" +
            " removedlib=$removedlib libcount=$libcount"
    }

    // --- 1.5 AnimationPlayer playback, queue, sections and capture ---------------------------------------------
    fun kotlin_player(
        length: Double, playspeed: Double, seekpos: Double, seekx: Double, seeky: Double,
        sectionpos: Double, backpos: Double, capturepos: Double,
    ): String {
        val r = rig(false)
        val p = r.player
        p.play(StringName("run"))
        val ownLength = p.currentAnimationLength
        p.queue(StringName("run"))
        val queue = names(p.getQueue())
        p.clearQueue()
        val cleared = p.getQueue().size
        p.animationSetNext(StringName("run"), StringName("run"))
        val next = p.animationGetNext(StringName("run")).text
        p.setBlendTime(StringName("run"), StringName("run"), 0.25)
        p.setDefaultBlendTime(0.5)
        p.speedScale = 2.0
        val ownPlayspeed = p.getPlayingSpeed()
        p.speedScale = 1.0
        p.seek(0.5, true)
        val ownSeekpos = p.currentAnimationPosition
        val ownSeekx = r.target.position.x
        val ownSeeky = r.target.position.y
        p.pause()
        val paused = p.isPlaying()
        val pausedActive = p.isAnimationActive()
        p.stop()
        val stopped = p.isPlaying()
        val stoppedCur = p.currentAnimation.text
        p.play(StringName("run"))
        p.setSection(0.25, 1.5)
        val hasSection = p.hasSection()
        val sectionStart = p.getSectionStartTime()
        val sectionEnd = p.getSectionEndTime()
        p.playSection(StringName("run"), 0.25, 1.5)
        val ownSectionpos = p.currentAnimationPosition
        p.resetSection()
        val resetSection = p.hasSection()
        p.playBackwards(StringName("run"))
        val ownBackpos = p.currentAnimationPosition
        p.play(StringName("run"))
        p.seek(1.0, true)
        p.playWithCapture(StringName("run"), 0.5)
        val ownCapturepos = p.currentAnimationPosition
        p.playbackAutoCapture = true
        p.playbackAutoCaptureDuration = -1.0
        val autocap = p.playbackAutoCapture
        val autocapDur = p.playbackAutoCaptureDuration
        p.playbackAutoCapture = false
        val ap = Godot.instantiate("AnimationPlayer").asAnimationPlayer()
        ap.autoplay = StringName("run")
        val autoplay = ap.autoplay.text
        ap.autoplay = StringName("")
        ap.free()
        p.currentAnimation = StringName("run")
        p.setProcessCallback(AnimationPlayer.AnimationProcessCallback.MANUAL)
        p.setMethodCallMode(AnimationPlayer.AnimationMethodCallMode.IMMEDIATE)
        p.clearCacheOnStop = true
        val playing = p.isPlaying()
        val active = p.isAnimationActive()
        val current = p.currentAnimation.text
        val assigned = p.assignedAnimation.text
        val blend = p.getBlendTime(StringName("run"), StringName("run")) == 0.25
        val default = p.getDefaultBlendTime() == 0.5
        val typed = p.currentAnimation.text
        val callback = p.getProcessCallback().value
        val methodmode = p.getMethodCallMode().value
        val cache = p.clearCacheOnStop
        teardown()
        return "playing=$playing active=$active current=$current assigned=$assigned length=" + (ownLength == length) +
            " queue=$queue cleared=$cleared next=$next blend=$blend default=$default" +
            " playspeed=" + (ownPlayspeed == playspeed) + " seekpos=" + (ownSeekpos == seekpos) +
            " seekx=" + (ownSeekx == seekx) + " seeky=" + (ownSeeky == seeky) +
            " paused=$paused pausedactive=$pausedActive stopped=$stopped stoppedcur=$stoppedCur" +
            " section=$hasSection start=" + (sectionStart == 0.25) + " end=" + (sectionEnd == 1.5) +
            " sectionpos=" + (ownSectionpos == sectionpos) + " reset=$resetSection" +
            " backpos=" + (ownBackpos == backpos) + " capturepos=" + (ownCapturepos == capturepos) +
            " autocap=$autocap autocapdur=" + (autocapDur == -1.0) + " autoplay=$autoplay typed=$typed" +
            " callback=$callback methodmode=$methodmode cache=$cache"
    }

    // --- 1.5 deterministic manual advance ----------------------------------------------------------------------
    fun kotlin_advance(x1: Double, y1: Double, pos1: Double, x2: Double, y2: Double, pos2: Double): String {
        val r = rig(false)
        val p = r.player
        p.play(StringName("run"))
        p.advance(1.0)
        val ownX1 = r.target.position.x
        val ownY1 = r.target.position.y
        val ownPos1 = p.currentAnimationPosition
        p.advance(0.5)
        val ownX2 = r.target.position.x
        val ownY2 = r.target.position.y
        val ownPos2 = p.currentAnimationPosition
        p.audioMaxPolyphony = 32L
        p.callbackModeDiscrete = AnimationMixer.AnimationCallbackModeDiscrete.RECESSIVE
        p.callbackModeMethod = AnimationMixer.AnimationCallbackModeMethod.DEFERRED
        p.resetOnSave = true
        p.rootMotionLocal = false
        val active = p.active
        val det = p.deterministic
        val reset = p.resetOnSave
        val local = p.rootMotionLocal
        val poly = p.audioMaxPolyphony
        val discrete = p.callbackModeDiscrete.value
        val method = p.callbackModeMethod.value
        val roottrack = p.rootMotionTrack.toString()
        val root = p.rootNode.toString()
        teardown()
        return "pos=" + (ownX1 == x1 && ownY1 == y1) + " pos2=" + (ownX2 == x2 && ownY2 == y2) +
            " cur=" + (ownPos1 == pos1 && ownPos2 == pos2) +
            " active=$active det=$det reset=$reset local=$local poly=$poly discrete=$discrete method=$method" +
            " roottrack=$roottrack root=$root"
    }

    // --- 1.5 a method track calling back into the script instance ----------------------------------------------
    fun kotlin_method(): String {
        val r = rig(false)
        val a = r.anim
        val p = r.player
        val mt = a.addTrack(Animation.TrackType.METHOD)
        a.trackSetPath(mt, NodePath("."))
        a.trackInsertKey(mt, 0.5, mapOf("method" to "kotlin_anim_target", "args" to listOf(42L)))
        p.callbackModeMethod = AnimationMixer.AnimationCallbackModeMethod.IMMEDIATE
        methodHits = 0L
        methodArg = 0L
        p.play(StringName("run"))
        p.advance(1.0)
        val params = a.methodTrackGetParams(mt, 0L)
        val name = a.methodTrackGetName(mt, 0L).text == "kotlin_anim_target"
        val mode = p.callbackModeMethod.value
        teardown()
        return "hits=$methodHits arg=$methodArg name=$name params=${params.size} param=" + (params[0] == 42L) +
            " mode=$mode"
    }

    // --- 1.5 AnimationTree -------------------------------------------------------------------------------------
    fun kotlin_tree(x: Double, y: Double): String {
        val r = rig(true)
        val tree = r.tree!!
        val root = own(tree.getTreeRoot(this))
        tree.advanceExpressionBaseNode = NodePath(".")
        tree.setProcessCallback(AnimationTree.AnimationProcessCallback.MANUAL)
        tree.advance(0.5)
        val ownX = r.target.position.x
        val ownY = r.target.position.y
        val rootOk = root != null
        val rootClass = root?.className ?: "?"
        val player = tree.animPlayer.toString()
        val exprbase = tree.advanceExpressionBaseNode.toString()
        val callback = tree.getProcessCallback().value
        val active = tree.active
        val det = tree.deterministic
        teardown()
        return "root=$rootOk class=$rootClass player=$player exprbase=$exprbase callback=$callback" +
            " active=$active det=$det moved=" + (ownX == x && ownY == y)
    }

    // --- 1.5 the state machine graph and its playback ----------------------------------------------------------
    fun kotlin_state_machine(
        pos1: Double, len1: Double, pos2: Double, fadelen: Double, fadepos: Double, pos3: Double,
    ): String {
        val r = rig(true)
        val tree = r.tree!!
        val sm = r.sm!!
        val answer = withPlayback(tree) { pb ->
            pb.start(StringName("walk"))
            tree.advance(0.5)
            val ownPos1 = pb.getCurrentPlayPosition()
            val ownLen1 = pb.getCurrentLength()
            val travel1 = names(pb.getTravelPath())
            val node1 = pb.getCurrentNode().text
            val playing1 = pb.isPlaying()
            pb.travel(StringName("idle"))
            tree.advance(0.5)
            val travel2 = names(pb.getTravelPath())
            val ownPos2 = pb.getCurrentPlayPosition()
            val ownFadelen = pb.getFadingLength()
            val ownFadepos = pb.getFadingPosition()
            val fadenode = pb.getFadingFromNode().text
            pb.stop()
            val stopped = pb.isPlaying()
            pb.start(StringName("walk"), false)
            tree.advance(0.25)
            val ownPos3 = pb.getCurrentPlayPosition()
            pb.next()
            val list1 = names(sm.getNodeList())
            val walk = own(sm.getNode(this, StringName("walk")))!!
            val name1 = sm.getNodeName(walk).text
            val has1 = sm.hasNode(StringName("walk"))
            sm.renameNode(StringName("idle"), StringName("rest"))
            val list2 = names(sm.getNodeList())
            sm.setNodePosition(StringName("walk"), Vector2(50.0, 60.0))
            val moved = sm.getNodePosition(StringName("walk")) == Vector2(50.0, 60.0)
            val replacement = ref("AnimationNodeAnimation").asAnimationNodeAnimation()
            replacement.animation = StringName("run")
            sm.replaceNode(StringName("rest"), replacement)
            val replaced = sm.hasNode(StringName("rest"))
            val trcount = sm.getTransitionCount()
            val trfrom = sm.getTransitionFrom(0L).text
            val trto = sm.getTransitionTo(0L).text
            val tr = own(sm.getTransition(this, 0L))!!
            tr.xfadeTime = 0.25
            tr.priority = 2L
            tr.switchMode = AnimationNodeStateMachineTransition.SwitchMode.AT_END
            tr.advanceMode = AnimationNodeStateMachineTransition.AdvanceMode.AUTO
            tr.advanceCondition = StringName("go")
            tr.advanceExpression = "x > 1"
            tr.breakLoopAtEnd = true
            tr.reset = false
            val trprops = "xfade=" + (tr.xfadeTime == 0.25) + " prio=${tr.priority}" +
                " switch=${tr.switchMode.value} advance=${tr.advanceMode.value} cond=${tr.advanceCondition.text}" +
                " expr=${tr.advanceExpression} break=${tr.breakLoopAtEnd} reset=${tr.reset}"
            sm.removeTransition(StringName("walk"), StringName("rest"))
            val trremoved = sm.getTransitionCount()
            sm.removeNode(StringName("rest"))
            val list3 = names(sm.getNodeList())
            sm.stateMachineType = AnimationNodeStateMachine.StateMachineType.NESTED
            sm.allowTransitionToSelf = true
            sm.resetEnds = true
            // the dump lists set_graph_offset/get_graph_offset as METHODS with no property entry, so the
            // generator emits the accessors but no `graphOffset` sugar here — C# likewise has GraphOffset only
            // on AnimationNodeBlendTree, and the twin reaches it through GDScript's method fallback.
            sm.setGraphOffset(Vector2(5.0, 5.0))
            val type = sm.stateMachineType.value
            val self = sm.allowTransitionToSelf
            val ends = sm.resetEnds
            val offset = sm.getGraphOffset() == Vector2(5.0, 5.0)
            "node=$node1 playing=$playing1 pos1=" + (ownPos1 == pos1) + " len1=" + (ownLen1 == 2.0) +
                " travel1=$travel1 travel2=$travel2 pos2=" + (ownPos2 == pos2) +
                " fadelen=" + (ownFadelen == 0.0) + " fadepos=" + (ownFadepos == 0.0) + " fadenode=$fadenode" +
                " stopped=$stopped pos3=" + (ownPos3 == pos3) + " list1=$list1 has=$has1 name=$name1 list2=$list2" +
                " moved=$moved replaced=$replaced trcount=$trcount from=$trfrom to=$trto $trprops" +
                " trremoved=$trremoved list3=$list3 type=$type self=$self ends=$ends offset=$offset"
        }
        teardown()
        return answer
    }

    // --- 1.5 the blend graph, the authoring nodes and the extension statics ------------------------------------
    fun kotlin_blend(b1snap: Double, b2snapX: Double, b2snapY: Double, remainBreak: Double, remainLoop: Double): String {
        val bt = ref("AnimationNodeBlendTree").asAnimationNodeBlendTree()
        val na = ref("AnimationNodeAnimation").asAnimationNodeAnimation()
        na.animation = StringName("run")
        bt.addNode(StringName("anim"), na, Vector2(10.0, 20.0))
        bt.connectNode(StringName("output"), 0L, StringName("anim"))
        val btlist1 = names(bt.getNodeList())
        val downcast = own(bt.getNode(this, StringName("anim")))!!.className
        bt.disconnectNode(StringName("output"), 0L)
        bt.renameNode(StringName("anim"), StringName("clip"))
        bt.setNodePosition(StringName("clip"), Vector2(50.0, 60.0))
        val btclippos = bt.getNodePosition(StringName("clip")) == Vector2(50.0, 60.0)
        val btlist2 = names(bt.getNodeList())
        bt.graphOffset = Vector2(1.0, 2.0)
        bt.removeNode(StringName("clip"))
        val bthas = bt.hasNode(StringName("output"))
        val btremoved = bt.hasNode(StringName("clip"))
        val btoffset = bt.graphOffset == Vector2(1.0, 2.0)
        na.playMode = AnimationNodeAnimation.PlayMode.BACKWARD
        na.advanceOnStart = true
        na.useCustomTimeline = true
        na.timelineLength = 3.0
        na.stretchTimeScale = true
        na.startOffset = 0.5
        na.loopMode = Animation.LoopMode.PINGPONG
        val os = ref("AnimationNodeOneShot").asAnimationNodeOneShot()
        os.mixMode = AnimationNodeOneShot.MixMode.ADD
        os.fadeinTime = 0.25
        os.fadeoutTime = 0.5
        os.breakLoopAtEnd = true
        os.abortOnReset = true
        os.autorestart = true
        os.autorestartDelay = 1.0
        os.autorestartRandomDelay = 0.5
        val tr = ref("AnimationNodeTransition").asAnimationNodeTransition()
        tr.inputCount = 2L
        tr.xfadeTime = 0.25
        tr.allowTransitionToSelf = false
        tr.setInputReset(0L, true)
        tr.setInputBreakLoopAtEnd(0L, true)
        tr.setInputAsAutoAdvance(0L, true)
        val b1 = ref("AnimationNodeBlendSpace1D").asAnimationNodeBlendSpace1D()
        b1.minSpace = -1.0
        b1.maxSpace = 1.0
        b1.snap = 0.1
        b1.valueLabel = "value"
        b1.blendMode = AnimationNodeBlendSpace1D.BlendMode.DISCRETE
        b1.sync = true
        b1.syncMode = AnimationNodeBlendSpace1D.SyncMode.INDEPENDENT
        b1.cyclicLength = 2.0
        val nb = ref("AnimationNodeAnimation").asAnimationNodeAnimation()
        nb.animation = StringName("run")
        b1.addBlendPoint(na, 0.0, -1L, StringName("p0"))
        b1.addBlendPoint(nb, 1.0, -1L, StringName("p1"))
        val b1count = b1.getBlendPointCount()
        val b1pos = b1.getBlendPointPosition(0L) == 0.0
        val b1name = b1.getBlendPointName(0L).text
        val b1find = b1.findBlendPointByName(StringName("p1"))
        b1.reorderBlendPoint(0L, 1L)
        val b1reordered = b1.getBlendPointName(0L).text
        b1.setBlendPointPosition(0L, 0.5)
        b1.setBlendPointName(0L, StringName("q"))
        b1.setBlendPointNode(0L, na)
        b1.removeBlendPoint(1L)
        val b1after = b1.getBlendPointCount()
        val ownB1snap = b1.snap
        val b1min = b1.minSpace == -1.0
        val b1max = b1.maxSpace == 1.0
        val b1label = b1.valueLabel
        val b1blend = b1.blendMode.value
        val b1sync = b1.sync
        val b1syncmode = b1.syncMode.value
        val b1cyclic = b1.cyclicLength == 2.0
        val b2 = ref("AnimationNodeBlendSpace2D").asAnimationNodeBlendSpace2D()
        b2.autoTriangles = false
        b2.minSpace = Vector2(-1.0, -1.0)
        b2.maxSpace = Vector2(1.0, 1.0)
        b2.snap = Vector2(0.1, 0.1)
        b2.xLabel = "x"
        b2.yLabel = "y"
        val nc = ref("AnimationNodeAnimation").asAnimationNodeAnimation()
        nc.animation = StringName("run")
        b2.addBlendPoint(na, Vector2(0.0, 0.0), -1L, StringName("a"))
        b2.addBlendPoint(nb, Vector2(1.0, 0.0), -1L, StringName("b"))
        b2.addBlendPoint(nc, Vector2(0.0, 1.0), -1L, StringName("c"))
        val b2count = b2.getBlendPointCount()
        b2.addTriangle(0L, 1L, 2L)
        val b2tri = b2.getTriangleCount()
        val b2point = b2.getTrianglePoint(0L, 1L)
        b2.removeTriangle(0L)
        val b2aftertri = b2.getTriangleCount()
        b2.removeBlendPoint(2L)
        val b2after = b2.getBlendPointCount()
        val ownB2snap = b2.snap
        val b2auto = b2.autoTriangles
        val b2min = b2.minSpace == Vector2(-1.0, -1.0)
        val b2max = b2.maxSpace == Vector2(1.0, 1.0)
        val b2x = b2.xLabel
        val b2y = b2.yLabel
        val ts = ref("AnimationNodeTimeScale").asAnimationNodeTimeScale()
        val added = ts.addInput("in")
        val tscount = ts.getInputCount()
        val renamed = ts.setInputName(0L, "renamed")
        val tsname = ts.getInputName(0L)
        val tsfind = ts.findInput("renamed")
        ts.removeInput(0L)
        val tsafter = ts.getInputCount()
        ts.setFilterPath(NodePath("Target:position"), true)
        val tsfiltered = ts.isPathFiltered(NodePath("Target:position"))
        val tsfilters = names(ts.filters)
        val seek = ref("AnimationNodeTimeSeek").asAnimationNodeTimeSeek()
        seek.explicitElapse = true
        val add2 = ref("AnimationNodeAdd2").asAnimationNodeAdd2().getInputCount()
        val blend2 = ref("AnimationNodeBlend2").asAnimationNodeBlend2().getInputCount()
        val sub2 = ref("AnimationNodeSub2").asAnimationNodeSub2().getInputCount()
        val info = listOf(2.0, 0.5, 0.0, 1.0, 0.0, 0.0)
        val looping = AnimationNodeExtension.isLooping(info)
        val ownRemainBreak = AnimationNodeExtension.getRemainingTime(info, true)
        val ownRemainLoop = AnimationNodeExtension.getRemainingTime(info, false)
        val anim = na.animation.text
        val playmode = na.playMode.value
        val advance = na.advanceOnStart
        val custom = na.useCustomTimeline
        val timeline = na.timelineLength == 3.0
        val stretch = na.stretchTimeScale
        val offset = na.startOffset == 0.5
        val loop = na.loopMode.value
        val mix = os.mixMode.value
        val fadein = os.fadeinTime == 0.25
        val fadeout = os.fadeoutTime == 0.5
        val breakLoop = os.breakLoopAtEnd
        val abort = os.abortOnReset
        val auto = os.autorestart
        val delay = os.autorestartDelay == 1.0
        val rand = os.autorestartRandomDelay == 0.5
        val inputs = tr.inputCount
        val xfade = tr.xfadeTime == 0.25
        val self = tr.allowTransitionToSelf
        val reset = tr.isInputReset(0L)
        val loopbreak = tr.isInputLoopBrokenAtEnd(0L)
        val autoadv = tr.isInputSetAsAutoAdvance(0L)
        val seekOk = seek.explicitElapse
        val seekclass = seek.className
        teardown()
        return "btlist1=$btlist1 downcast=$downcast btlist2=$btlist2 bthas=$bthas btremoved=$btremoved" +
            " btpos=$btclippos btoffset=$btoffset" +
            " anim=$anim playmode=$playmode advance=$advance custom=$custom timeline=$timeline stretch=$stretch" +
            " offset=$offset loop=$loop" +
            " mix=$mix fadein=$fadein fadeout=$fadeout break=$breakLoop abort=$abort auto=$auto delay=$delay rand=$rand" +
            " inputs=$inputs xfade=$xfade self=$self reset=$reset loopbreak=$loopbreak autoadv=$autoadv" +
            " b1count=$b1count b1pos=$b1pos b1name=$b1name b1find=$b1find b1reordered=$b1reordered b1after=$b1after" +
            " b1snap=" + (ownB1snap == b1snap) +
            " b1min=$b1min b1max=$b1max b1label=$b1label b1blend=$b1blend b1sync=$b1sync b1syncmode=$b1syncmode" +
            " b1cyclic=$b1cyclic" +
            " b2count=$b2count b2tri=$b2tri b2point=$b2point b2aftertri=$b2aftertri b2after=$b2after" +
            " b2snap=" + (ownB2snap.x == b2snapX && ownB2snap.y == b2snapY) + " b2auto=$b2auto" +
            " b2min=$b2min b2max=$b2max b2x=$b2x b2y=$b2y" +
            " tsadd=$added tscount=$tscount tsrename=$renamed tsname=$tsname tsfind=$tsfind tsafter=$tsafter" +
            " tsfiltered=$tsfiltered tsfilters=$tsfilters" +
            " seek=$seekOk seekclass=$seekclass add2=$add2 blend2=$blend2 sub2=$sub2" +
            " looping=$looping remainbreak=" + (ownRemainBreak == remainBreak) +
            " remainloop=" + (ownRemainLoop == remainLoop)
    }

    // --- 1.5 SpriteFrames and the animated sprites -------------------------------------------------------------
    fun kotlin_sprite(
        speed: Double, dur1: Double, playspeed2: Double, progress2: Double, playspeed3: Double, dur2: Double,
    ): String {
        val sf = ref("SpriteFrames").asSpriteFrames()
        sf.addAnimation(StringName("run"))
        sf.setAnimationSpeed(StringName("run"), 8.0)
        sf.setAnimationLoop(StringName("run"), true)
        sf.setAnimationLoopMode(StringName("run"), SpriteFrames.LoopMode.LINEAR)
        val image = own(Image.create(this, 4L, 4L, false, Image.Format.RGBA8))!!
        val tex = own(ImageTexture.createFromImage(this, image))!!
        sf.addFrame(StringName("run"), tex, 0.5)
        val ownSpeed = sf.getAnimationSpeed(StringName("run"))
        val ownDur1 = sf.getFrameDuration(StringName("run"), 0L)
        val names1 = sf.getAnimationNames().joinToString(",")
        val loop = sf.getAnimationLoop(StringName("run"))
        val mode = sf.getAnimationLoopMode(StringName("run")).value
        val frames = sf.getFrameCount(StringName("run"))
        val texOk = own(sf.getFrameTexture(this, StringName("run"), 0L)) != null
        val sp2 = Godot.instantiate("AnimatedSprite2D").asAnimatedSprite2D()
        sp2.spriteFrames = sf
        sp2.animation = StringName("run")
        sp2.centered = false
        sp2.offset = Vector2(1.0, 2.0)
        sp2.flipH = true
        sp2.flipV = true
        sp2.speedScale = 2.0
        sp2.play(StringName("run"))
        val ownPlayspeed2 = sp2.getPlayingSpeed()
        val playing2 = sp2.isPlaying()
        val frame2 = sp2.frame
        sp2.setFrameAndProgress(0L, 0.5)
        val ownProgress2 = sp2.frameProgress
        sp2.pause()
        val paused2 = sp2.isPlaying()
        sp2.stop()
        val stopped2 = sp2.isPlaying()
        sp2.playBackwards(StringName("run"))
        val back2 = sp2.isPlaying()
        val centered2 = sp2.centered
        val offset2 = sp2.offset == Vector2(1.0, 2.0)
        val fliph2 = sp2.flipH
        val flipv2 = sp2.flipV
        val autoplay2 = sp2.autoplay
        val sp3 = Godot.instantiate("AnimatedSprite3D").asAnimatedSprite3D()
        sp3.spriteFrames = sf
        sp3.animation = StringName("run")
        sp3.play(StringName("run"))
        val ownPlayspeed3 = sp3.getPlayingSpeed()
        val sp3class = sp3.className
        val playing3 = sp3.isPlaying()
        val frame3 = sp3.frame
        sp3.free()
        sp2.free()
        sf.setFrame(StringName("run"), 0L, tex, 0.25)
        val ownDur2 = sf.getFrameDuration(StringName("run"), 0L)
        sf.duplicateAnimation(StringName("run"), StringName("copy"))
        val names2 = sf.getAnimationNames().joinToString(",")
        sf.removeAnimation(StringName("copy"))
        val names3 = sf.getAnimationNames().joinToString(",")
        sf.renameAnimation(StringName("run"), StringName("dash"))
        val names4 = sf.getAnimationNames().joinToString(",")
        sf.removeFrame(StringName("dash"), 0L)
        val afterremove = sf.getFrameCount(StringName("dash"))
        sf.clear(StringName("dash"))
        val afterclear = sf.getFrameCount(StringName("dash"))
        sf.clearAll()
        val names5 = sf.getAnimationNames().joinToString(",")
        teardown()
        return "names=$names1 speed=" + (ownSpeed == speed) + " loop=$loop mode=$mode frames=$frames" +
            " dur=" + (ownDur1 == dur1) + " tex=$texOk" +
            " sp2playing=$playing2 sp2frame=$frame2 sp2speed=" + (ownPlayspeed2 == playspeed2) +
            " sp2progress=" + (ownProgress2 == progress2) + " sp2centered=$centered2 sp2offset=$offset2" +
            " sp2fliph=$fliph2 sp2flipv=$flipv2 sp2autoplay=$autoplay2" +
            " sp2paused=$paused2 sp2stopped=$stopped2 sp2back=$back2 sp3class=$sp3class sp3playing=$playing3" +
            " sp3frame=$frame3 sp3speed=" + (ownPlayspeed3 == playspeed3) +
            " dur2=" + (ownDur2 == dur2) + " dup=$names2 removed=$names3 renamed=$names4" +
            " afterremove=$afterremove afterclear=$afterclear clearall=$names5"
    }

    // --- 1.5 every reachable enum's ENGINE integers ------------------------------------------------------------
    private fun ints(values: List<Long>): String = values.joinToString(",")

    fun kotlin_enum(): String =
        "Animation.TrackType=" + ints(listOf(
            Animation.TrackType.VALUE.value, Animation.TrackType.POSITION_3D.value,
            Animation.TrackType.ROTATION_3D.value, Animation.TrackType.SCALE_3D.value,
            Animation.TrackType.BLEND_SHAPE.value, Animation.TrackType.METHOD.value,
            Animation.TrackType.BEZIER.value, Animation.TrackType.AUDIO.value, Animation.TrackType.ANIMATION.value)) +
        "|Animation.InterpolationType=" + ints(listOf(
            Animation.InterpolationType.NEAREST.value, Animation.InterpolationType.LINEAR.value,
            Animation.InterpolationType.CUBIC.value, Animation.InterpolationType.LINEAR_ANGLE.value,
            Animation.InterpolationType.CUBIC_ANGLE.value, Animation.InterpolationType.MAKIMA.value,
            Animation.InterpolationType.MAKIMA_ANGLE.value)) +
        "|Animation.UpdateMode=" + ints(listOf(
            Animation.UpdateMode.CONTINUOUS.value, Animation.UpdateMode.DISCRETE.value,
            Animation.UpdateMode.CAPTURE.value)) +
        "|Animation.LoopMode=" + ints(listOf(
            Animation.LoopMode.NONE.value, Animation.LoopMode.LINEAR.value, Animation.LoopMode.PINGPONG.value)) +
        "|Animation.LoopedFlag=" + ints(listOf(
            Animation.LoopedFlag.NONE.value, Animation.LoopedFlag.END.value, Animation.LoopedFlag.START.value)) +
        "|Animation.FindMode=" + ints(listOf(
            Animation.FindMode.NEAREST.value, Animation.FindMode.APPROX.value, Animation.FindMode.EXACT.value)) +
        "|AnimationMixer.AnimationCallbackModeProcess=" + ints(listOf(
            AnimationMixer.AnimationCallbackModeProcess.PHYSICS.value,
            AnimationMixer.AnimationCallbackModeProcess.IDLE.value,
            AnimationMixer.AnimationCallbackModeProcess.MANUAL.value)) +
        "|AnimationMixer.AnimationCallbackModeMethod=" + ints(listOf(
            AnimationMixer.AnimationCallbackModeMethod.DEFERRED.value,
            AnimationMixer.AnimationCallbackModeMethod.IMMEDIATE.value)) +
        "|AnimationMixer.AnimationCallbackModeDiscrete=" + ints(listOf(
            AnimationMixer.AnimationCallbackModeDiscrete.DOMINANT.value,
            AnimationMixer.AnimationCallbackModeDiscrete.RECESSIVE.value,
            AnimationMixer.AnimationCallbackModeDiscrete.FORCE_CONTINUOUS.value)) +
        "|AnimationNode.FilterAction=" + ints(listOf(
            AnimationNode.FilterAction.IGNORE.value, AnimationNode.FilterAction.PASS.value,
            AnimationNode.FilterAction.STOP.value, AnimationNode.FilterAction.BLEND.value)) +
        "|AnimationNodeAnimation.PlayMode=" + ints(listOf(
            AnimationNodeAnimation.PlayMode.FORWARD.value, AnimationNodeAnimation.PlayMode.BACKWARD.value)) +
        "|AnimationNodeBlendSpace1D.BlendMode=" + ints(listOf(
            AnimationNodeBlendSpace1D.BlendMode.INTERPOLATED.value,
            AnimationNodeBlendSpace1D.BlendMode.DISCRETE.value,
            AnimationNodeBlendSpace1D.BlendMode.DISCRETE_CARRY.value)) +
        "|AnimationNodeBlendSpace1D.SyncMode=" + ints(listOf(
            AnimationNodeBlendSpace1D.SyncMode.NONE.value, AnimationNodeBlendSpace1D.SyncMode.INDEPENDENT.value,
            AnimationNodeBlendSpace1D.SyncMode.CYCLIC_MUTABLE.value,
            AnimationNodeBlendSpace1D.SyncMode.CYCLIC_CONSTANT.value)) +
        "|AnimationNodeBlendSpace2D.BlendMode=" + ints(listOf(
            AnimationNodeBlendSpace2D.BlendMode.INTERPOLATED.value,
            AnimationNodeBlendSpace2D.BlendMode.DISCRETE.value,
            AnimationNodeBlendSpace2D.BlendMode.DISCRETE_CARRY.value)) +
        "|AnimationNodeBlendSpace2D.SyncMode=" + ints(listOf(
            AnimationNodeBlendSpace2D.SyncMode.NONE.value, AnimationNodeBlendSpace2D.SyncMode.INDEPENDENT.value,
            AnimationNodeBlendSpace2D.SyncMode.CYCLIC_MUTABLE.value,
            AnimationNodeBlendSpace2D.SyncMode.CYCLIC_CONSTANT.value)) +
        "|AnimationNodeOneShot.OneShotRequest=" + ints(listOf(
            AnimationNodeOneShot.OneShotRequest.NONE.value, AnimationNodeOneShot.OneShotRequest.FIRE.value,
            AnimationNodeOneShot.OneShotRequest.ABORT.value, AnimationNodeOneShot.OneShotRequest.FADE_OUT.value)) +
        "|AnimationNodeOneShot.MixMode=" + ints(listOf(
            AnimationNodeOneShot.MixMode.BLEND.value, AnimationNodeOneShot.MixMode.ADD.value)) +
        "|AnimationNodeStateMachine.StateMachineType=" + ints(listOf(
            AnimationNodeStateMachine.StateMachineType.ROOT.value,
            AnimationNodeStateMachine.StateMachineType.NESTED.value,
            AnimationNodeStateMachine.StateMachineType.GROUPED.value)) +
        "|AnimationNodeStateMachineTransition.SwitchMode=" + ints(listOf(
            AnimationNodeStateMachineTransition.SwitchMode.IMMEDIATE.value,
            AnimationNodeStateMachineTransition.SwitchMode.SYNC.value,
            AnimationNodeStateMachineTransition.SwitchMode.AT_END.value)) +
        "|AnimationNodeStateMachineTransition.AdvanceMode=" + ints(listOf(
            AnimationNodeStateMachineTransition.AdvanceMode.DISABLED.value,
            AnimationNodeStateMachineTransition.AdvanceMode.ENABLED.value,
            AnimationNodeStateMachineTransition.AdvanceMode.AUTO.value)) +
        "|AnimationPlayer.AnimationProcessCallback=" + ints(listOf(
            AnimationPlayer.AnimationProcessCallback.PHYSICS.value,
            AnimationPlayer.AnimationProcessCallback.IDLE.value,
            AnimationPlayer.AnimationProcessCallback.MANUAL.value)) +
        "|AnimationPlayer.AnimationMethodCallMode=" + ints(listOf(
            AnimationPlayer.AnimationMethodCallMode.DEFERRED.value,
            AnimationPlayer.AnimationMethodCallMode.IMMEDIATE.value)) +
        "|AnimationTree.AnimationProcessCallback=" + ints(listOf(
            AnimationTree.AnimationProcessCallback.PHYSICS.value,
            AnimationTree.AnimationProcessCallback.IDLE.value,
            AnimationTree.AnimationProcessCallback.MANUAL.value)) +
        "|SpriteFrames.LoopMode=" + ints(listOf(
            SpriteFrames.LoopMode.NONE.value, SpriteFrames.LoopMode.LINEAR.value,
            SpriteFrames.LoopMode.PINGPONG.value)) +
        "|Error=" + ints(listOf(GodotError.OK.value, GodotError.ERR_UNAVAILABLE.value)) +
        "|Tween.TransitionType=" + ints(listOf(Tween.TransitionType.LINEAR.value)) +
        "|Tween.EaseType=" + ints(listOf(Tween.EaseType.IN_OUT.value))

    // --- 1.5 the meta-driven scalar widths, measured with a value that is NOT float32-exact --------------------
    fun kotlin_width(
        length: Double, step: Double, keytime: Double, keytrans: Double,
        speedscale: Double, playspeed: Double, position: Double, framespeed: Double,
    ): String {
        val r = rig(false)
        val a = r.anim
        val p = r.player
        a.length = 0.1
        a.step = 0.1
        val t = a.addTrack(Animation.TrackType.VALUE)
        a.trackSetPath(t, NodePath("Target:scale"))
        a.trackInsertKey(t, 0.1, Vector2(0.0, 0.0))
        a.trackSetKeyTransition(t, 0L, 0.1)
        val ownLength = a.length
        val ownStep = a.step
        val ownKeytime = a.trackGetKeyTime(t, 0L)
        val ownKeytrans = a.trackGetKeyTransition(t, 0L)
        p.play(StringName("run"))
        p.speedScale = 0.1
        p.seek(0.1, true)
        val ownSpeedscale = p.speedScale
        val ownPlayspeed = p.getPlayingSpeed()
        val ownPosition = p.currentAnimationPosition
        val sf = ref("SpriteFrames").asSpriteFrames()
        sf.addAnimation(StringName("run"))
        sf.setAnimationSpeed(StringName("run"), 0.1)
        val ownFramespeed = sf.getAnimationSpeed(StringName("run"))
        val narrowed = ownStep != 0.1 && ownKeytrans != 0.1 && ownSpeedscale != 0.1 && ownPlayspeed != 0.1
        val wide = ownLength == 0.1 && ownKeytime == 0.1 && ownPosition == 0.1 && ownFramespeed == 0.1
        val idx = a.trackFindKey(t, 0.1, Animation.FindMode.NEAREST)
        val count = a.trackGetKeyCount(t)
        teardown()
        return "length=" + (ownLength == length) + " step=" + (ownStep == step) +
            " keytime=" + (ownKeytime == keytime) + " keytrans=" + (ownKeytrans == keytrans) +
            " speedscale=" + (ownSpeedscale == speedscale) + " playspeed=" + (ownPlayspeed == playspeed) +
            " position=" + (ownPosition == position) + " framespeed=" + (ownFramespeed == framespeed) +
            " narrowed=$narrowed wide=$wide idx=$idx count=$count"
    }

    // --- 1.5 the CURRENT signatures, called explicitly so both languages bind the same engine hash --------------
    fun kotlin_compat(seekpos: Double, valueX: Double, valueY: Double): String {
        val r = rig(true)
        val a = r.anim
        val p = r.player
        val tree = r.tree!!
        val sm = r.sm!!
        val vt = r.vt
        p.play(StringName("run"))
        p.seek(0.5, true, false)
        val ownSeekpos = p.currentAnimationPosition
        p.currentAnimation = StringName("run")
        p.assignedAnimation = StringName("run")
        val ap = Godot.instantiate("AnimationPlayer").asAnimationPlayer()
        ap.autoplay = StringName("run")
        val autoplay = ap.autoplay.text
        ap.autoplay = StringName("")
        ap.free()
        val value = a.valueTrackInterpolate(vt, 1.0, false) as Vector2
        val bz = a.addTrack(Animation.TrackType.BEZIER)
        a.trackSetPath(bz, NodePath("Target:custom"))
        a.bezierTrackInsertKey(bz, 0.0, 0.0)
        val key = a.bezierTrackInsertKey(bz, 2.0, 10.0, Vector2(-0.25, 0.0), Vector2(0.25, 0.0))
        val inh = a.bezierTrackGetKeyInHandle(bz, key)
        val found = a.trackFindKey(vt, 2.0, Animation.FindMode.EXACT, false, false)
        val na = ref("AnimationNodeAnimation").asAnimationNodeAnimation()
        na.animation = StringName("run")
        val b1 = ref("AnimationNodeBlendSpace1D").asAnimationNodeBlendSpace1D()
        b1.addBlendPoint(na, 0.0, -1L, StringName("p0"))
        val b2 = ref("AnimationNodeBlendSpace2D").asAnimationNodeBlendSpace2D()
        b2.autoTriangles = false
        b2.addBlendPoint(na, Vector2(0.0, 0.0), -1L, StringName("a"))
        val bt = ref("AnimationNodeBlendTree").asAnimationNodeBlendTree()
        bt.addNode(StringName("anim"), na, Vector2(10.0, 20.0))
        sm.addNode(StringName("extra"), na, Vector2(10.0, 20.0))
        tree.treeRoot = sm
        val travel = withPlayback(tree) { pb ->
            pb.start(StringName("walk"))
            pb.travel(StringName("idle"), true)
            names(pb.getTravelPath())
        }
        val typed = p.currentAnimation.text
        val assigned = p.assignedAnimation.text
        val b1count = b1.getBlendPointCount()
        val b1name = b1.getBlendPointName(0L).text
        val b2count = b2.getBlendPointCount()
        val bthas = bt.hasNode(StringName("anim"))
        val smhas = sm.hasNode(StringName("extra"))
        val rootclass = own(tree.getTreeRoot(this))!!.className
        teardown()
        return "seekpos=" + (ownSeekpos == seekpos) + " typed=$typed assigned=$assigned autoplay=$autoplay" +
            " value=" + (value == Vector2(valueX, valueY)) + " bezierkey=$key" +
            " handle=" + (inh == Vector2(-0.25, 0.0)) + " find=$found" +
            " b1count=$b1count b1name=$b1name b2count=$b2count bthas=$bthas smhas=$smhas" +
            " rootclass=$rootclass travel=$travel"
    }

    // --- 1.5 the engine's REGISTRATION of the authoring virtuals -----------------------------------------------
    private fun registration(obj: GodotObject, method: String): String {
        var listed = 0
        var flags = -1L
        for (entry in obj.getMethodList()) {
            if (entry["name"].toString() == method) {
                listed += 1
                flags = (entry["flags"] as Number).toLong()
            }
        }
        return "$method:${obj.hasMethod(StringName(method))}:$listed:$flags"
    }

    fun kotlin_virtual(): String {
        val node = ref("AnimationNodeTimeScale").asAnimationNodeTimeScale()
        val ext = ref("AnimationNodeExtension").asAnimationNodeExtension()
        val player = Godot.instantiate("AnimationPlayer").asAnimationPlayer()
        val virtuals = listOf(
            "_get_caption", "_get_child_by_name", "_get_child_nodes", "_get_parameter_default_value",
            "_get_parameter_list", "_has_filter", "_is_parameter_read_only", "_process",
        )
        val parts = virtuals.map { registration(node, it) }.toMutableList()
        parts.add("ext:" + registration(ext, "_process_animation_node"))
        parts.add("mixer:" + registration(player, "_post_process_key_value"))
        player.free()
        teardown()
        return parts.joinToString("|")
    }
}
private class Rig(
    val target: Node2D,
    val anim: Animation,
    val player: AnimationPlayer,
    val tree: AnimationTree?,
    val sm: AnimationNodeStateMachine?,
    val vt: Long,
)
