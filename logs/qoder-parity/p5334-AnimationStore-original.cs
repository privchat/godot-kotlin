// C# counterpart of binding/src/scripts/kotlin/animation_store.kt (P5-334, matrix 1.5 动画).
//
// The measured C# mechanism, pinned to the locked 4.8-beta2 checkout (modules/mono/editor/bindings_generator.cpp)
// and to the shipped GodotSharp.dll read offline with System.Reflection.Metadata
// (logs/qoder-parity/p5334-csharp-face.json, GodotSharp sha a1b43d53b1fe...):
//   * the census is 33 classes / 580 members / 570 generated / 10 skipped (logs/qoder-parity/p5334-inventory.log),
//     and the ten skipped members are ALL authoring virtuals: C# emits them `public virtual` with a
//     `return default` body (bindings_generator.cpp:3080-3113), Kotlin emits nothing. They are not callable
//     engine methods on either side — GDVIRTUAL_BIND (core/object/object.h:142) routes through
//     ClassDB::add_virtual_method (core/object/class_db.cpp:1667-1696), which never enters the MethodBind table,
//     so Object::has_method (object.cpp:738-758) and Object::callp (:902-906) both miss them. kotlin_virtual
//     below compares the REGISTRATION predicates, which ARE bound Object methods on both sides; the declaration
//     gap stays a named gap of this row.
//   * six answers are `typedarray::StringName` — C# Array<StringName> (:4095-4097, INSERT_INT_TYPE :4794),
//     Kotlin List<Any?> with the element type erased (the P5-332(b) gap, witnessed six times here). Four are
//     PACKED arrays: C# string[] / float[] (INSERT_ARRAY :4979), Kotlin List<String> / List<Double>.
//   * scalar widths come from the dump's `meta` slot, not the declared type (:3697-3757): float -> float,
//     double -> double. Measured narrow here: Animation.Step, TrackGetKeyTransition, SpeedScale, GetPlayingSpeed,
//     GetCurrentPlayPosition/Length, GetFadingLength/Position, FrameProgress, GetFrameDuration,
//     BlendSpace1D.MinSpace/MaxSpace/Snap, StateMachineTransition.XfadeTime, BezierTrackInterpolate.
//     AnimationNodeBlendSpace1D.MinSpace/MaxSpace/Snap are SCALARS (float), while BlendSpace2D's are Vector2 —
//     the dump's declared types, honored on both sides.
//   * the enum-suffix rule (:4351-4357) renames ten enums that collide with a property of the same name
//     (LoopModeEnum, PlayModeEnum, BlendModeEnum, SyncModeEnum, MixModeEnum, StateMachineTypeEnum,
//     SwitchModeEnum, AdvanceModeEnum); SpriteFrames.LoopMode stays bare, and the global Error/Tween enums are
//     Godot.Error and Godot.Tween.TransitionType. kotlin_enum prints the ENGINE integer under the ENGINE name,
//     so no cell embeds a language-specific spelling.
//   * AnimationNodeExtension.IsLooping/GetRemainingTime are static and the generator ALSO emits a
//     ReadOnlySpan<float> overload beside the float[] one (measured in the face); both call the same engine
//     static that ERR_FAILs unless the array has EXACTLY six floats (animation_node_extension.cpp:48-77):
//     [length, position, delta, loop_mode, will_end, is_infinity].
//   * 41 methods carry a compat hash, giving C# 15 extra overloads and 4 same-arity type pairs
//     (StringName vs string on AddInput/SetInputName/GetInputName/FindInput, AnimationRootNode vs AnimationNode
//     on SetTreeRoot); every cell calls the CURRENT signature explicitly so the same engine hash is exercised.
//   * measured dump asymmetry: AnimationNodeStateMachine lists set_graph_offset/get_graph_offset as METHODS with
//     NO property entry (properties are state_machine_type/allow_transition_to_self/reset_ends), so C# emits
//     SetGraphOffset/GetGraphOffset methods and no GraphOffset sugar — Kotlin identical. AnimationNodeBlendTree
//     DOES list graph_offset, so both sides have the property there.
//   * C# disposal semantics mirror the Kotlin ledger: nodes are Free()d, resources Dispose()d, both in reverse
//     creation order, per cell. The playback lease is disposed before the tree it rides on.
//
// Headless facts the cells depend on, all measured rather than guessed (p5334-mechanics-scratch{2,3,4}.log):
//   * track_move_up swaps with idx+1 and track_move_down with idx-1 (animation.cpp:4020-4034), the opposite of
//     the intuitive reading, and each is a silent no-op at its own boundary.
//   * every readback is captured BEFORE the destructive tail: remove_track invalidates the other index
//     (ERR_FAIL_UNSIGNED_INDEX_V, animation.cpp:1042) and clear() resets length to 1.0 and loop_mode to 0, so
//     the cell reads counts only after them.
//   * get_section_start_time/get_section_end_time/has_section ERR_FAIL with "AnimationPlayer has no current
//     animation." when nothing is playing (animation_player.cpp:758/771/776), so every section read follows a play.
//   * setting autoplay on a player already in the scene WARNs "Setting autoplay after the node has been added to
//     the scene has no effect" (animation_player.cpp:784-789), so the autoplay round-trip runs on a detached player.
//   * AnimationNodeBlendSpace2D WARNs on an unnamed blend point (animation_blend_space_2d.cpp:75) and
//     add_triangle ERR_FAILs on a duplicate when auto_triangles already built it (:290), so auto_triangles is
//     turned OFF first and every point is named.
//   * a method track resolves against the mixer's root_node (animation_mixer.cpp:730-733, :901-912), so path "."
//     with root_node ".." targets THIS store, synchronous under METHOD_IMMEDIATE (:1721-1730).
//   * each cell frees its own rig: Godot auto-renames a second "Target"/"Player"/"Tree", which would break the
//     NodePath resolution the later cells depend on.
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Godot.Collections;

public partial class AnimationStore : Node
{
    private readonly List<Node> nodes = new();
    private readonly List<GodotObject> resources = new();
    private long methodHits, methodArg;

    private T Own<T>(T value) where T : GodotObject
    {
        if (value == null) return value;
        resources.Add(value);
        return value;
    }

    private Node Kid(Node node)
    {
        nodes.Add(node);
        AddChild(node);
        return node;
    }

    private void Teardown()
    {
        for (int i = nodes.Count - 1; i >= 0; i--)
        {
            if (nodes[i] is AnimationTree tree) tree.Active = false;
            nodes[i].Free();
        }
        nodes.Clear();
        for (int i = resources.Count - 1; i >= 0; i--) resources[i].Dispose();
        resources.Clear();
    }

    private static string Names(Array<StringName> list) => string.Join(",", list.Select(x => (string)x));

    private static string Names(string[] items) => string.Join(",", items);

    private static string Names(Godot.Collections.Array list) => string.Join(",", list.Select(x => (string)x));

    private static string Order(Animation a)
    {
        var parts = new List<string>();
        for (int i = 0; i < a.GetTrackCount(); i++) parts.Add(a.TrackGetPath(i).ToString());
        return string.Join(",", parts);
    }

    private static string Ints(IEnumerable<long> values) => string.Join(",", values);

    public string kotlin_reset()
    {
        methodHits = 0;
        methodArg = 0;
        return "reset";
    }

    public string kotlin_state() => $"script=AnimationStore hits={methodHits} arg={methodArg}";

    public void kotlin_anim_target(long v)
    {
        methodHits += 1;
        methodArg = v;
    }

    private Rig Rig(bool withTree)
    {
        var target = (Node2D)Kid(new Node2D());
        target.Name = "Target";
        var anim = Own(new Animation());
        anim.Length = 2.0;
        int vt = anim.AddTrack(Animation.TrackType.Value);
        anim.TrackSetPath(vt, "Target:position");
        anim.TrackInsertKey(vt, 0.0, new Vector2(0f, 0f));
        anim.TrackInsertKey(vt, 2.0, new Vector2(20f, 40f));
        var lib = Own(new AnimationLibrary());
        lib.AddAnimation("run", anim);
        var player = (AnimationPlayer)Kid(new AnimationPlayer());
        player.Name = "Player";
        player.AddAnimationLibrary("", lib);
        player.RootNode = "..";
        player.Deterministic = true;
        player.CallbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.Manual;
        AnimationTree tree = null;
        AnimationNodeStateMachine sm = null;
        if (withTree)
        {
            sm = Own(new AnimationNodeStateMachine());
            var na = Own(new AnimationNodeAnimation());
            na.Animation = "run";
            sm.AddNode("walk", na, new Vector2(10f, 20f));
            var nb = Own(new AnimationNodeAnimation());
            nb.Animation = "run";
            sm.AddNode("idle", nb, new Vector2(30f, 40f));
            var tr = Own(new AnimationNodeStateMachineTransition());
            tr.XfadeTime = 0.25f;
            tr.SwitchMode = AnimationNodeStateMachineTransition.SwitchModeEnum.AtEnd;
            tr.AdvanceMode = AnimationNodeStateMachineTransition.AdvanceModeEnum.Enabled;
            sm.AddTransition("walk", "idle", tr);
            tree = (AnimationTree)Kid(new AnimationTree());
            tree.Name = "Tree";
            tree.TreeRoot = sm;
            tree.AnimPlayer = "../Player";
            tree.Active = true;
            tree.Deterministic = true;
            tree.CallbackModeProcess = AnimationMixer.AnimationCallbackModeProcess.Manual;
        }
        return new Rig(target, anim, player, tree, sm, vt);
    }

    // --- 1.5 Animation: the resource surface, track surgery, keys and markers ----------------------------------
    public string kotlin_resource()
    {
        var a = Own(new Animation());
        a.Length = 2.0;
        a.Step = 0.25f;
        a.LoopMode = Animation.LoopModeEnum.Linear;
        int t = a.AddTrack(Animation.TrackType.Value);
        a.TrackSetPath(t, "Target:position");
        a.TrackInsertKey(t, 0.0, new Vector2(0f, 0f));
        a.TrackInsertKey(t, 2.0, new Vector2(20f, 40f));
        int t2 = a.AddTrack(Animation.TrackType.Value, 0);
        a.TrackSetPath(t2, "Target:rotation");
        string o1 = Order(a);
        a.TrackMoveDown(1);
        string o2 = Order(a);
        a.TrackMoveUp(0);
        string o3 = Order(a);
        a.TrackMoveTo(1, 0);
        string o4 = Order(a);
        a.TrackSwap(0, 1);
        string o5 = Order(a);
        a.TrackSetEnabled(1, false);
        a.TrackSetImported(1, true);
        a.TrackSetKeyValue(1, 1, new Vector2(15f, 30f));
        a.TrackSetKeyTime(1, 1, 1.5);
        a.TrackSetKeyTransition(1, 1, 2.0f);
        int found = a.TrackFindKey(1, 1.5, Animation.FindMode.Exact);
        a.TrackSetInterpolationType(1, Animation.InterpolationType.Linear);
        a.TrackSetInterpolationLoopWrap(1, true);
        a.ValueTrackSetUpdateMode(1, Animation.UpdateMode.Discrete);
        bool lengthOk = a.Length == 2.0;
        bool stepOk = a.Step == 0.25f;
        long loop = (long)a.LoopMode;
        long type = (long)a.TrackGetType(1);
        string path = a.TrackGetPath(1).ToString();
        int find = a.FindTrack("Target:position", Animation.TrackType.Value);
        bool enabled = a.TrackIsEnabled(1);
        bool imported = a.TrackIsImported(1);
        long keys = a.TrackGetKeyCount(1);
        bool keyval = a.TrackGetKeyValue(1, 1).AsVector2() == new Vector2(15f, 30f);
        bool keytime = a.TrackGetKeyTime(1, 1) == 1.5;
        bool trans = a.TrackGetKeyTransition(1, 1) == 2.0f;
        long interp = (long)a.TrackGetInterpolationType(1);
        bool wrap = a.TrackGetInterpolationLoopWrap(1);
        long update = (long)a.ValueTrackGetUpdateMode(1);
        a.TrackRemoveKeyAtTime(1, 1.5);
        long afterTime = a.TrackGetKeyCount(1);
        a.TrackRemoveKey(1, 0);
        long afterKey = a.TrackGetKeyCount(1);
        a.AddMarker("start", 0.5);
        a.AddMarker("mid", 1.0);
        a.SetMarkerColor("mid", new Color(1f, 0f, 0f, 1f));
        bool marker = a.HasMarker("mid");
        string at = a.GetMarkerAtTime(1.0).ToString();
        string next = a.GetNextMarker(0.5).ToString();
        string prev = a.GetPrevMarker(1.0).ToString();
        bool mtime = a.GetMarkerTime("mid") == 1.0;
        string names1 = string.Join(",", a.GetMarkerNames());
        bool color = a.GetMarkerColor("mid") == new Color(1f, 0f, 0f, 1f);
        a.RemoveMarker("start");
        string names2 = string.Join(",", a.GetMarkerNames());
        long tracks = a.GetTrackCount();
        a.RemoveTrack(0);
        long removed = a.GetTrackCount();
        a.Clear();
        long cleared = a.GetTrackCount();
        Teardown();
        return "len=" + KFormat.B(lengthOk) + " step=" + KFormat.B(stepOk) + " loop=" + loop + " tracks=" + tracks +
            " type=" + type + " path=" + path + " find=" + find +
            " o1=" + o1 + " o2=" + o2 + " o3=" + o3 + " o4=" + o4 + " o5=" + o5 +
            " enabled=" + KFormat.B(enabled) + " imported=" + KFormat.B(imported) + " keys=" + keys +
            " keyval=" + KFormat.B(keyval) + " keytime=" + KFormat.B(keytime) + " trans=" + KFormat.B(trans) +
            " findkey=" + found +
            " interp=" + interp + " wrap=" + KFormat.B(wrap) + " update=" + update +
            " aftertime=" + afterTime + " afterkey=" + afterKey +
            " marker=" + KFormat.B(marker) + " at=" + at + " next=" + next + " prev=" + prev +
            " mtime=" + KFormat.B(mtime) + " names=" + names1 + " color=" + KFormat.B(color) + " names2=" + names2 +
            " removed=" + removed + " cleared=" + cleared;
    }

    // --- 1.5 the engine's own interpolation, read not guessed --------------------------------------------------
    public string kotlin_interpolate(
        double posX, double posY, double posZ,
        double rotX, double rotY, double rotZ, double rotW,
        double sclX, double sclY, double sclZ,
        double shape, double valueX, double valueY, double bez,
        double inhX, double inhY, double outhX, double outhY)
    {
        var a = Own(new Animation());
        a.Length = 2.0;
        int pt = a.AddTrack(Animation.TrackType.Position3D);
        a.TrackSetPath(pt, "Target:position");
        a.PositionTrackInsertKey(pt, 0.0, new Vector3(0f, 0f, 0f));
        a.PositionTrackInsertKey(pt, 2.0, new Vector3(10f, 20f, 30f));
        int rt = a.AddTrack(Animation.TrackType.Rotation3D);
        a.TrackSetPath(rt, "Target:rotation");
        a.RotationTrackInsertKey(rt, 0.0, new Quaternion(0f, 0f, 0f, 1f));
        a.RotationTrackInsertKey(rt, 2.0, new Quaternion(0f, 0f, 1f, 0f));
        int st = a.AddTrack(Animation.TrackType.Scale3D);
        a.TrackSetPath(st, "Target:scale");
        a.ScaleTrackInsertKey(st, 0.0, new Vector3(1f, 1f, 1f));
        a.ScaleTrackInsertKey(st, 2.0, new Vector3(3f, 3f, 3f));
        int bt = a.AddTrack(Animation.TrackType.BlendShape);
        a.TrackSetPath(bt, "Target:shape");
        a.BlendShapeTrackInsertKey(bt, 0.0, 0.0f);
        a.BlendShapeTrackInsertKey(bt, 2.0, 1.0f);
        int vt = a.AddTrack(Animation.TrackType.Value);
        a.TrackSetPath(vt, "Target:position");
        a.TrackInsertKey(vt, 0.0, new Vector2(0f, 0f));
        a.TrackInsertKey(vt, 2.0, new Vector2(20f, 40f));
        int bz = a.AddTrack(Animation.TrackType.Bezier);
        a.TrackSetPath(bz, "Target:custom");
        a.BezierTrackInsertKey(bz, 0.0, 0.0f);
        a.BezierTrackInsertKey(bz, 2.0, 10.0f, new Vector2(-0.25f, 0f), new Vector2(0.25f, 0f));
        Vector3 pos = a.PositionTrackInterpolate(pt, 1.0);
        Quaternion rot = a.RotationTrackInterpolate(rt, 1.0);
        Vector3 scl = a.ScaleTrackInterpolate(st, 1.0);
        double blendShape = a.BlendShapeTrackInterpolate(bt, 1.0);
        Vector2 value = a.ValueTrackInterpolate(vt, 1.0, false).AsVector2();
        double bezier = a.BezierTrackInterpolate(bz, 1.0);
        Vector2 inh = a.BezierTrackGetKeyInHandle(bz, 1);
        Vector2 outh = a.BezierTrackGetKeyOutHandle(bz, 1);
        Teardown();
        return "pos=" + KFormat.B(pos.X == posX && pos.Y == posY && pos.Z == posZ) +
            " rot=" + KFormat.B(rot.X == rotX && rot.Y == rotY && rot.Z == rotZ && rot.W == rotW) +
            " scale=" + KFormat.B(scl.X == sclX && scl.Y == sclY && scl.Z == sclZ) +
            " shape=" + KFormat.B(blendShape == shape) +
            " value=" + KFormat.B(value.X == valueX && value.Y == valueY) +
            " bezier=" + KFormat.B(bezier == bez) +
            " handles=" + KFormat.B(inh.X == inhX && inh.Y == inhY && outh.X == outhX && outh.Y == outhY);
    }

    // --- 1.5 AnimationLibrary and the mixer's library table ----------------------------------------------------
    public string kotlin_library()
    {
        var a = Own(new Animation());
        a.Length = 2.0;
        var lib = Own(new AnimationLibrary());
        long err = (long)lib.AddAnimation("run", a);
        Animation got = Own(lib.GetAnimation("run"));
        string list1 = Names(lib.GetAnimationList());
        lib.RenameAnimation("run", "dash");
        string list2 = Names(lib.GetAnimationList());
        lib.AddAnimation("rest", a);
        string list3 = Names(lib.GetAnimationList());
        lib.RemoveAnimation("rest");
        string list4 = Names(lib.GetAnimationList());
        var lib2 = Own(new AnimationLibrary());
        lib2.AddAnimation("walk", a);
        var player = (AnimationPlayer)Kid(new AnimationPlayer());
        player.Name = "Player";
        long adderr = (long)player.AddAnimationLibrary("", lib);
        player.AddAnimationLibrary("extra", lib2);
        string liblist1 = Names(player.GetAnimationLibraryList());
        player.RenameAnimationLibrary("extra", "extra2");
        string liblist2 = Names(player.GetAnimationLibraryList());
        string animlist = string.Join(",", player.GetAnimationList());
        string find = player.FindAnimation(a).ToString();
        string findlib = player.FindAnimationLibrary(a).ToString();
        bool haslib = player.HasAnimationLibrary("");
        bool gotlib = Own(player.GetAnimationLibrary("")) != null;
        bool hasanim = player.HasAnimation("dash");
        bool gotanim = Own(player.GetAnimation("dash")) != null;
        player.RemoveAnimationLibrary("extra2");
        bool removedlib = player.HasAnimationLibrary("extra2");
        long libcount = player.GetAnimationLibraryList().Count;
        bool has = lib.HasAnimation("dash");
        bool gotOk = got != null;
        bool lenOk = got != null && got.Length == 2.0;
        long size = lib.GetAnimationListSize();
        Teardown();
        return "err=" + err + " adderr=" + adderr + " has=" + KFormat.B(has) + " got=" + KFormat.B(gotOk) +
            " len=" + KFormat.B(lenOk) + " list=" + list1 + " size=" + size + " renamed=" + list2 +
            " added=" + list3 + " removed=" + list4 + " haslib=" + KFormat.B(haslib) + " gotlib=" + KFormat.B(gotlib) +
            " liblist=" + liblist1 + " librenamed=" + liblist2 +
            " hasanim=" + KFormat.B(hasanim) + " gotanim=" + KFormat.B(gotanim) + " animlist=" + animlist +
            " find=" + find + " findlib=" + findlib +
            " removedlib=" + KFormat.B(removedlib) + " libcount=" + libcount;
    }

    // --- 1.5 AnimationPlayer playback, queue, sections and capture ---------------------------------------------
    public string kotlin_player(
        double length, double playspeed, double seekpos, double seekx, double seeky,
        double sectionpos, double backpos, double capturepos)
    {
        Rig r = Rig(false);
        AnimationPlayer p = r.Player;
        p.Play("run");
        double ownLength = p.CurrentAnimationLength;
        p.Queue("run");
        string queue = Names(p.GetQueue());
        p.ClearQueue();
        long cleared = p.GetQueue().Count;
        p.AnimationSetNext("run", "run");
        string next = p.AnimationGetNext("run").ToString();
        p.SetBlendTime("run", "run", 0.25);
        p.SetDefaultBlendTime(0.5);
        p.SpeedScale = 2f;
        double ownPlayspeed = p.GetPlayingSpeed();
        p.SpeedScale = 1f;
        p.Seek(0.5, true);
        double ownSeekpos = p.CurrentAnimationPosition;
        double ownSeekx = r.Target.Position.X;
        double ownSeeky = r.Target.Position.Y;
        p.Pause();
        bool paused = p.IsPlaying();
        bool pausedActive = p.IsAnimationActive();
        p.Stop();
        bool stopped = p.IsPlaying();
        string stoppedCur = p.CurrentAnimation.ToString();
        p.Play("run");
        p.SetSection(0.25, 1.5);
        bool hasSection = p.HasSection();
        double sectionStart = p.GetSectionStartTime();
        double sectionEnd = p.GetSectionEndTime();
        p.PlaySection("run", 0.25, 1.5);
        double ownSectionpos = p.CurrentAnimationPosition;
        p.ResetSection();
        bool resetSection = p.HasSection();
        p.PlayBackwards("run");
        double ownBackpos = p.CurrentAnimationPosition;
        p.Play("run");
        p.Seek(1.0, true);
        p.PlayWithCapture("run", 0.5);
        double ownCapturepos = p.CurrentAnimationPosition;
        p.PlaybackAutoCapture = true;
        p.PlaybackAutoCaptureDuration = -1.0;
        bool autocap = p.PlaybackAutoCapture;
        double autocapDur = p.PlaybackAutoCaptureDuration;
        p.PlaybackAutoCapture = false;
        var ap = new AnimationPlayer();
        ap.Autoplay = "run";
        string autoplay = ap.Autoplay.ToString();
        ap.Autoplay = "";
        ap.Free();
        p.CurrentAnimation = "run";
        p.SetProcessCallback(AnimationPlayer.AnimationProcessCallback.Manual);
        p.SetMethodCallMode(AnimationPlayer.AnimationMethodCallMode.Immediate);
        p.ClearCacheOnStop = true;
        bool playing = p.IsPlaying();
        bool active = p.IsAnimationActive();
        string current = p.CurrentAnimation.ToString();
        string assigned = p.AssignedAnimation.ToString();
        bool blend = p.GetBlendTime("run", "run") == 0.25;
        bool def = p.GetDefaultBlendTime() == 0.5;
        string typed = p.CurrentAnimation.ToString();
        long callback = (long)p.GetProcessCallback();
        long methodmode = (long)p.GetMethodCallMode();
        bool cache = p.ClearCacheOnStop;
        Teardown();
        return "playing=" + KFormat.B(playing) + " active=" + KFormat.B(active) + " current=" + current +
            " assigned=" + assigned + " length=" + KFormat.B(ownLength == length) +
            " queue=" + queue + " cleared=" + cleared + " next=" + next + " blend=" + KFormat.B(blend) +
            " default=" + KFormat.B(def) +
            " playspeed=" + KFormat.B(ownPlayspeed == playspeed) + " seekpos=" + KFormat.B(ownSeekpos == seekpos) +
            " seekx=" + KFormat.B(ownSeekx == seekx) + " seeky=" + KFormat.B(ownSeeky == seeky) +
            " paused=" + KFormat.B(paused) + " pausedactive=" + KFormat.B(pausedActive) +
            " stopped=" + KFormat.B(stopped) + " stoppedcur=" + stoppedCur +
            " section=" + KFormat.B(hasSection) + " start=" + KFormat.B(sectionStart == 0.25) +
            " end=" + KFormat.B(sectionEnd == 1.5) +
            " sectionpos=" + KFormat.B(ownSectionpos == sectionpos) + " reset=" + KFormat.B(resetSection) +
            " backpos=" + KFormat.B(ownBackpos == backpos) + " capturepos=" + KFormat.B(ownCapturepos == capturepos) +
            " autocap=" + KFormat.B(autocap) + " autocapdur=" + KFormat.B(autocapDur == -1.0) +
            " autoplay=" + autoplay + " typed=" + typed +
            " callback=" + callback + " methodmode=" + methodmode + " cache=" + KFormat.B(cache);
    }

    // --- 1.5 deterministic manual advance ----------------------------------------------------------------------
    public string kotlin_advance(double x1, double y1, double pos1, double x2, double y2, double pos2)
    {
        Rig r = Rig(false);
        AnimationPlayer p = r.Player;
        p.Play("run");
        p.Advance(1.0);
        double ownX1 = r.Target.Position.X;
        double ownY1 = r.Target.Position.Y;
        double ownPos1 = p.CurrentAnimationPosition;
        p.Advance(0.5);
        double ownX2 = r.Target.Position.X;
        double ownY2 = r.Target.Position.Y;
        double ownPos2 = p.CurrentAnimationPosition;
        p.AudioMaxPolyphony = 32;
        p.CallbackModeDiscrete = AnimationMixer.AnimationCallbackModeDiscrete.Recessive;
        p.CallbackModeMethod = AnimationMixer.AnimationCallbackModeMethod.Deferred;
        p.ResetOnSave = true;
        p.RootMotionLocal = false;
        bool active = p.Active;
        bool det = p.Deterministic;
        bool reset = p.ResetOnSave;
        bool local = p.RootMotionLocal;
        long poly = p.AudioMaxPolyphony;
        long discrete = (long)p.CallbackModeDiscrete;
        long method = (long)p.CallbackModeMethod;
        string roottrack = p.RootMotionTrack.ToString();
        string root = p.RootNode.ToString();
        Teardown();
        return "pos=" + KFormat.B(ownX1 == x1 && ownY1 == y1) + " pos2=" + KFormat.B(ownX2 == x2 && ownY2 == y2) +
            " cur=" + KFormat.B(ownPos1 == pos1 && ownPos2 == pos2) +
            " active=" + KFormat.B(active) + " det=" + KFormat.B(det) + " reset=" + KFormat.B(reset) +
            " local=" + KFormat.B(local) + " poly=" + poly + " discrete=" + discrete + " method=" + method +
            " roottrack=" + roottrack + " root=" + root;
    }

    // --- 1.5 a method track calling back into the script instance ----------------------------------------------
    public string kotlin_method()
    {
        Rig r = Rig(false);
        Animation a = r.Anim;
        AnimationPlayer p = r.Player;
        int mt = a.AddTrack(Animation.TrackType.Method);
        a.TrackSetPath(mt, ".");
        a.TrackInsertKey(mt, 0.5, new Dictionary { ["method"] = "kotlin_anim_target", ["args"] = new Godot.Collections.Array { 42L } });
        p.CallbackModeMethod = AnimationMixer.AnimationCallbackModeMethod.Immediate;
        methodHits = 0;
        methodArg = 0;
        p.Play("run");
        p.Advance(1.0);
        // typed MethodTrackGetParams icall segfaults in 4.8-beta2 mono; the Variant call path is the GDScript-proven channel
        Godot.Collections.Array args = a.Call("method_track_get_params", mt, 0).AsGodotArray();
        bool name = a.MethodTrackGetName(mt, 0).ToString() == "kotlin_anim_target";
        long mode = (long)p.CallbackModeMethod;
        Teardown();
        return "hits=" + methodHits + " arg=" + methodArg + " name=" + KFormat.B(name) +
            " params=" + args.Count + " param=" + KFormat.B((long)args[0] == 42) + " mode=" + mode;
    }

    // --- 1.5 AnimationTree -------------------------------------------------------------------------------------
    public string kotlin_tree(double x, double y)
    {
        Rig r = Rig(true);
        AnimationTree tree = r.Tree;
        AnimationRootNode root = Own(tree.GetTreeRoot());
        tree.AdvanceExpressionBaseNode = ".";
        tree.SetProcessCallback(AnimationTree.AnimationProcessCallback.Manual);
        tree.Advance(0.5);
        double ownX = r.Target.Position.X;
        double ownY = r.Target.Position.Y;
        bool rootOk = root != null;
        string rootClass = root != null ? root.GetClass() : "?";
        string player = tree.AnimPlayer.ToString();
        string exprbase = tree.AdvanceExpressionBaseNode.ToString();
        long callback = (long)tree.GetProcessCallback();
        bool active = tree.Active;
        bool det = tree.Deterministic;
        Teardown();
        return "root=" + KFormat.B(rootOk) + " class=" + rootClass + " player=" + player + " exprbase=" + exprbase +
            " callback=" + callback + " active=" + KFormat.B(active) + " det=" + KFormat.B(det) +
            " moved=" + KFormat.B(ownX == x && ownY == y);
    }

    // --- 1.5 the state machine graph and its playback ----------------------------------------------------------
    public string kotlin_state_machine(
        double pos1, double len1, double pos2, double fadelen, double fadepos, double pos3)
    {
        Rig r = Rig(true);
        AnimationTree tree = r.Tree;
        AnimationNodeStateMachine sm = r.Sm;
        var pb = tree.Get("parameters/playback").As<AnimationNodeStateMachinePlayback>()
            ?? throw new InvalidOperationException("the tree has no playback parameter");
        pb.Start("walk");
        tree.Advance(0.5);
        double ownPos1 = pb.GetCurrentPlayPosition();
        double ownLen1 = pb.GetCurrentLength();
        string travel1 = Names(pb.GetTravelPath());
        string node1 = pb.GetCurrentNode().ToString();
        bool playing1 = pb.IsPlaying();
        pb.Travel("idle");
        tree.Advance(0.5);
        string travel2 = Names(pb.GetTravelPath());
        double ownPos2 = pb.GetCurrentPlayPosition();
        double ownFadelen = pb.GetFadingLength();
        double ownFadepos = pb.GetFadingPosition();
        string fadenode = pb.GetFadingFromNode().ToString();
        pb.Stop();
        bool stopped = pb.IsPlaying();
        pb.Start("walk", false);
        tree.Advance(0.25);
        double ownPos3 = pb.GetCurrentPlayPosition();
        pb.Next();
        string list1 = Names(sm.GetNodeList());
        AnimationNode walk = Own(sm.GetNode("walk"));
        string name1 = sm.GetNodeName(walk).ToString();
        bool has1 = sm.HasNode("walk");
        sm.RenameNode("idle", "rest");
        string list2 = Names(sm.GetNodeList());
        sm.SetNodePosition("walk", new Vector2(50f, 60f));
        bool moved = sm.GetNodePosition("walk") == new Vector2(50f, 60f);
        var replacement = Own(new AnimationNodeAnimation());
        replacement.Animation = "run";
        sm.ReplaceNode("rest", replacement);
        bool replaced = sm.HasNode("rest");
        long trcount = sm.GetTransitionCount();
        string trfrom = sm.GetTransitionFrom(0).ToString();
        string trto = sm.GetTransitionTo(0).ToString();
        var tr = Own(sm.GetTransition(0));
        tr.XfadeTime = 0.25f;
        tr.Priority = 2;
        tr.SwitchMode = AnimationNodeStateMachineTransition.SwitchModeEnum.AtEnd;
        tr.AdvanceMode = AnimationNodeStateMachineTransition.AdvanceModeEnum.Auto;
        tr.AdvanceCondition = "go";
        tr.AdvanceExpression = "x > 1";
        tr.BreakLoopAtEnd = true;
        tr.Reset = false;
        string trprops = "xfade=" + KFormat.B(tr.XfadeTime == 0.25) + " prio=" + (long)tr.Priority +
            " switch=" + (long)tr.SwitchMode + " advance=" + (long)tr.AdvanceMode +
            " cond=" + tr.AdvanceCondition.ToString() + " expr=" + tr.AdvanceExpression +
            " break=" + KFormat.B(tr.BreakLoopAtEnd) + " reset=" + KFormat.B(tr.Reset);
        sm.RemoveTransition("walk", "rest");
        long trremoved = sm.GetTransitionCount();
        sm.RemoveNode("rest");
        string list3 = Names(sm.GetNodeList());
        sm.StateMachineType = AnimationNodeStateMachine.StateMachineTypeEnum.Nested;
        sm.AllowTransitionToSelf = true;
        sm.ResetEnds = true;
        sm.SetGraphOffset(new Vector2(5f, 5f));
        long type = (long)sm.StateMachineType;
        bool self = sm.AllowTransitionToSelf;
        bool ends = sm.ResetEnds;
        bool offset = sm.GetGraphOffset() == new Vector2(5f, 5f);
        pb.Dispose();
        Teardown();
        return "node=" + node1 + " playing=" + KFormat.B(playing1) + " pos1=" + KFormat.B(ownPos1 == pos1) +
            " len1=" + KFormat.B(ownLen1 == 2.0) +
            " travel1=" + travel1 + " travel2=" + travel2 + " pos2=" + KFormat.B(ownPos2 == pos2) +
            " fadelen=" + KFormat.B(ownFadelen == 0.0) + " fadepos=" + KFormat.B(ownFadepos == 0.0) +
            " fadenode=" + fadenode +
            " stopped=" + KFormat.B(stopped) + " pos3=" + KFormat.B(ownPos3 == pos3) + " list1=" + list1 +
            " has=" + KFormat.B(has1) + " name=" + name1 + " list2=" + list2 +
            " moved=" + KFormat.B(moved) + " replaced=" + KFormat.B(replaced) + " trcount=" + trcount +
            " from=" + trfrom + " to=" + trto + " " + trprops +
            " trremoved=" + trremoved + " list3=" + list3 + " type=" + type + " self=" + KFormat.B(self) +
            " ends=" + KFormat.B(ends) + " offset=" + KFormat.B(offset);
    }

    // --- 1.5 the blend graph, the authoring nodes and the extension statics ------------------------------------
    public string kotlin_blend(double b1snap, double b2snapX, double b2snapY, double remainBreak, double remainLoop)
    {
        var bt = Own(new AnimationNodeBlendTree());
        var na = Own(new AnimationNodeAnimation());
        na.Animation = "run";
        bt.AddNode("anim", na, new Vector2(10f, 20f));
        bt.ConnectNode("output", 0, "anim");
        string btlist1 = Names(bt.GetNodeList());
        string downcast = Own(bt.GetNode("anim")).GetClass();
        bt.DisconnectNode("output", 0);
        bt.RenameNode("anim", "clip");
        bt.SetNodePosition("clip", new Vector2(50f, 60f));
        bool btclippos = bt.GetNodePosition("clip") == new Vector2(50f, 60f);
        string btlist2 = Names(bt.GetNodeList());
        bt.GraphOffset = new Vector2(1f, 2f);
        bt.RemoveNode("clip");
        bool bthas = bt.HasNode("output");
        bool btremoved = bt.HasNode("clip");
        bool btoffset = bt.GraphOffset == new Vector2(1f, 2f);
        na.PlayMode = AnimationNodeAnimation.PlayModeEnum.Backward;
        na.AdvanceOnStart = true;
        na.UseCustomTimeline = true;
        na.TimelineLength = 3.0;
        na.StretchTimeScale = true;
        na.StartOffset = 0.5;
        na.LoopMode = Animation.LoopModeEnum.Pingpong;
        var os = Own(new AnimationNodeOneShot());
        os.MixMode = AnimationNodeOneShot.MixModeEnum.Add;
        os.FadeInTime = 0.25;
        os.FadeOutTime = 0.5;
        os.BreakLoopAtEnd = true;
        os.AbortOnReset = true;
        os.Autorestart = true;
        os.AutorestartDelay = 1.0;
        os.AutorestartRandomDelay = 0.5;
        var tr = Own(new AnimationNodeTransition());
        tr.InputCount = 2;
        tr.XfadeTime = 0.25;
        tr.AllowTransitionToSelf = false;
        tr.SetInputReset(0, true);
        tr.SetInputBreakLoopAtEnd(0, true);
        tr.SetInputAsAutoAdvance(0, true);
        var b1 = Own(new AnimationNodeBlendSpace1D());
        b1.MinSpace = -1f;
        b1.MaxSpace = 1f;
        b1.Snap = 0.1f;
        b1.ValueLabel = "value";
        b1.BlendMode = AnimationNodeBlendSpace1D.BlendModeEnum.Discrete;
        b1.Sync = true;
        b1.SyncMode = AnimationNodeBlendSpace1D.SyncModeEnum.Independent;
        b1.CyclicLength = 2.0;
        var nb = Own(new AnimationNodeAnimation());
        nb.Animation = "run";
        b1.AddBlendPoint(na, 0f, -1, "p0");
        b1.AddBlendPoint(nb, 1f, -1, "p1");
        long b1count = b1.GetBlendPointCount();
        bool b1pos = b1.GetBlendPointPosition(0) == 0.0;
        string b1name = b1.GetBlendPointName(0).ToString();
        int b1find = b1.FindBlendPointByName("p1");
        b1.ReorderBlendPoint(0, 1);
        string b1reordered = b1.GetBlendPointName(0).ToString();
        b1.SetBlendPointPosition(0, 0.5f);
        b1.SetBlendPointName(0, "q");
        b1.SetBlendPointNode(0, na);
        b1.RemoveBlendPoint(1);
        long b1after = b1.GetBlendPointCount();
        float ownB1snap = b1.Snap;
        bool b1min = b1.MinSpace == -1.0;
        bool b1max = b1.MaxSpace == 1.0;
        string b1label = b1.ValueLabel;
        long b1blend = (long)b1.BlendMode;
        bool b1sync = b1.Sync;
        long b1syncmode = (long)b1.SyncMode;
        bool b1cyclic = b1.CyclicLength == 2.0;
        var b2 = Own(new AnimationNodeBlendSpace2D());
        b2.AutoTriangles = false;
        b2.MinSpace = new Vector2(-1f, -1f);
        b2.MaxSpace = new Vector2(1f, 1f);
        b2.Snap = new Vector2(0.1f, 0.1f);
        b2.XLabel = "x";
        b2.YLabel = "y";
        var nc = Own(new AnimationNodeAnimation());
        nc.Animation = "run";
        b2.AddBlendPoint(na, new Vector2(0f, 0f), -1, "a");
        b2.AddBlendPoint(nb, new Vector2(1f, 0f), -1, "b");
        b2.AddBlendPoint(nc, new Vector2(0f, 1f), -1, "c");
        long b2count = b2.GetBlendPointCount();
        b2.AddTriangle(0, 1, 2);
        long b2tri = b2.GetTriangleCount();
        long b2point = b2.GetTrianglePoint(0, 1);
        b2.RemoveTriangle(0);
        long b2aftertri = b2.GetTriangleCount();
        b2.RemoveBlendPoint(2);
        long b2after = b2.GetBlendPointCount();
        Vector2 ownB2snap = b2.Snap;
        bool b2auto = b2.AutoTriangles;
        bool b2min = b2.MinSpace == new Vector2(-1f, -1f);
        bool b2max = b2.MaxSpace == new Vector2(1f, 1f);
        string b2x = b2.XLabel;
        string b2y = b2.YLabel;
        var ts = Own(new AnimationNodeTimeScale());
        bool added = ts.AddInput("in");
        long tscount = ts.GetInputCount();
        bool renamed = ts.SetInputName(0, "renamed");
        string tsname = ts.GetInputName(0);
        int tsfind = ts.FindInput("renamed");
        ts.RemoveInput(0);
        long tsafter = ts.GetInputCount();
        ts.SetFilterPath("Target:position", true);
        bool tsfiltered = ts.IsPathFiltered("Target:position");
        string tsfilters = Names(ts.Filters);
        var seek = Own(new AnimationNodeTimeSeek());
        seek.ExplicitElapse = true;
        long add2 = Own(new AnimationNodeAdd2()).GetInputCount();
        long blend2 = Own(new AnimationNodeBlend2()).GetInputCount();
        long sub2 = Own(new AnimationNodeSub2()).GetInputCount();
        float[] info = { 2f, 0.5f, 0f, 1f, 0f, 0f };
        bool looping = AnimationNodeExtension.IsLooping(info);
        double ownRemainBreak = AnimationNodeExtension.GetRemainingTime(info, true);
        double ownRemainLoop = AnimationNodeExtension.GetRemainingTime(info, false);
        string anim = na.Animation.ToString();
        long playmode = (long)na.PlayMode;
        bool advance = na.AdvanceOnStart;
        bool custom = na.UseCustomTimeline;
        bool timeline = na.TimelineLength == 3.0;
        bool stretch = na.StretchTimeScale;
        bool offset = na.StartOffset == 0.5;
        long loop = (long)na.LoopMode;
        long mix = (long)os.MixMode;
        bool fadein = os.FadeInTime == 0.25;
        bool fadeout = os.FadeOutTime == 0.5;
        bool breakLoop = os.BreakLoopAtEnd;
        bool abort = os.AbortOnReset;
        bool auto = os.Autorestart;
        bool delay = os.AutorestartDelay == 1.0;
        bool rand = os.AutorestartRandomDelay == 0.5;
        long inputs = tr.InputCount;
        bool xfade = tr.XfadeTime == 0.25;
        bool self = tr.AllowTransitionToSelf;
        bool reset = tr.IsInputReset(0);
        bool loopbreak = tr.IsInputLoopBrokenAtEnd(0);
        bool autoadv = tr.IsInputSetAsAutoAdvance(0);
        bool seekOk = seek.ExplicitElapse;
        string seekclass = seek.GetClass();
        Teardown();
        return "btlist1=" + btlist1 + " downcast=" + downcast + " btlist2=" + btlist2 +
            " bthas=" + KFormat.B(bthas) + " btremoved=" + KFormat.B(btremoved) +
            " btpos=" + KFormat.B(btclippos) + " btoffset=" + KFormat.B(btoffset) +
            " anim=" + anim + " playmode=" + playmode + " advance=" + KFormat.B(advance) +
            " custom=" + KFormat.B(custom) + " timeline=" + KFormat.B(timeline) + " stretch=" + KFormat.B(stretch) +
            " offset=" + KFormat.B(offset) + " loop=" + loop +
            " mix=" + mix + " fadein=" + KFormat.B(fadein) + " fadeout=" + KFormat.B(fadeout) +
            " break=" + KFormat.B(breakLoop) + " abort=" + KFormat.B(abort) + " auto=" + KFormat.B(auto) +
            " delay=" + KFormat.B(delay) + " rand=" + KFormat.B(rand) +
            " inputs=" + inputs + " xfade=" + KFormat.B(xfade) + " self=" + KFormat.B(self) +
            " reset=" + KFormat.B(reset) + " loopbreak=" + KFormat.B(loopbreak) + " autoadv=" + KFormat.B(autoadv) +
            " b1count=" + b1count + " b1pos=" + KFormat.B(b1pos) + " b1name=" + b1name + " b1find=" + b1find +
            " b1reordered=" + b1reordered + " b1after=" + b1after +
            " b1snap=" + KFormat.B(ownB1snap == b1snap) +
            " b1min=" + KFormat.B(b1min) + " b1max=" + KFormat.B(b1max) + " b1label=" + b1label +
            " b1blend=" + b1blend + " b1sync=" + KFormat.B(b1sync) + " b1syncmode=" + b1syncmode +
            " b1cyclic=" + KFormat.B(b1cyclic) +
            " b2count=" + b2count + " b2tri=" + b2tri + " b2point=" + b2point + " b2aftertri=" + b2aftertri +
            " b2after=" + b2after +
            " b2snap=" + KFormat.B(ownB2snap.X == b2snapX && ownB2snap.Y == b2snapY) + " b2auto=" + KFormat.B(b2auto) +
            " b2min=" + KFormat.B(b2min) + " b2max=" + KFormat.B(b2max) + " b2x=" + b2x + " b2y=" + b2y +
            " tsadd=" + KFormat.B(added) + " tscount=" + tscount + " tsrename=" + KFormat.B(renamed) +
            " tsname=" + tsname + " tsfind=" + tsfind + " tsafter=" + tsafter +
            " tsfiltered=" + KFormat.B(tsfiltered) + " tsfilters=" + tsfilters +
            " seek=" + KFormat.B(seekOk) + " seekclass=" + seekclass + " add2=" + add2 + " blend2=" + blend2 +
            " sub2=" + sub2 +
            " looping=" + KFormat.B(looping) + " remainbreak=" + KFormat.B(ownRemainBreak == remainBreak) +
            " remainloop=" + KFormat.B(ownRemainLoop == remainLoop);
    }

    // --- 1.5 SpriteFrames and the animated sprites -------------------------------------------------------------
    public string kotlin_sprite(
        double speed, double dur1, double playspeed2, double progress2, double playspeed3, double dur2)
    {
        var sf = Own(new SpriteFrames());
        sf.AddAnimation("run");
        sf.SetAnimationSpeed("run", 8.0);
        sf.SetAnimationLoop("run", true);
        sf.SetAnimationLoopMode("run", SpriteFrames.LoopMode.Linear);
        Image image = Own(Image.Create(4, 4, false, Image.Format.Rgba8));
        ImageTexture tex = Own(ImageTexture.CreateFromImage(image));
        sf.AddFrame("run", tex, 0.5f);
        double ownSpeed = sf.GetAnimationSpeed("run");
        double ownDur1 = sf.GetFrameDuration("run", 0);
        string names1 = string.Join(",", sf.GetAnimationNames());
        bool loop = sf.GetAnimationLoop("run");
        long mode = (long)sf.GetAnimationLoopMode("run");
        long frames = sf.GetFrameCount("run");
        bool texOk = Own(sf.GetFrameTexture("run", 0)) != null;
        var sp2 = new AnimatedSprite2D();
        sp2.SpriteFrames = sf;
        sp2.Animation = "run";
        sp2.Centered = false;
        sp2.Offset = new Vector2(1f, 2f);
        sp2.FlipH = true;
        sp2.FlipV = true;
        sp2.SpeedScale = 2f;
        sp2.Play("run");
        double ownPlayspeed2 = sp2.GetPlayingSpeed();
        bool playing2 = sp2.IsPlaying();
        long frame2 = sp2.Frame;
        sp2.SetFrameAndProgress(0, 0.5f);
        double ownProgress2 = sp2.FrameProgress;
        sp2.Pause();
        bool paused2 = sp2.IsPlaying();
        sp2.Stop();
        bool stopped2 = sp2.IsPlaying();
        sp2.PlayBackwards("run");
        bool back2 = sp2.IsPlaying();
        bool centered2 = sp2.Centered;
        bool offset2 = sp2.Offset == new Vector2(1f, 2f);
        bool fliph2 = sp2.FlipH;
        bool flipv2 = sp2.FlipV;
        string autoplay2 = sp2.Autoplay;
        var sp3 = new AnimatedSprite3D();
        sp3.SpriteFrames = sf;
        sp3.Animation = "run";
        sp3.Play("run");
        double ownPlayspeed3 = sp3.GetPlayingSpeed();
        string sp3class = sp3.GetClass();
        bool playing3 = sp3.IsPlaying();
        long frame3 = sp3.Frame;
        sp3.Free();
        sp2.Free();
        sf.SetFrame("run", 0, tex, 0.25f);
        double ownDur2 = sf.GetFrameDuration("run", 0);
        sf.DuplicateAnimation("run", "copy");
        string names2 = string.Join(",", sf.GetAnimationNames());
        sf.RemoveAnimation("copy");
        string names3 = string.Join(",", sf.GetAnimationNames());
        sf.RenameAnimation("run", "dash");
        string names4 = string.Join(",", sf.GetAnimationNames());
        sf.RemoveFrame("dash", 0);
        long afterremove = sf.GetFrameCount("dash");
        sf.Clear("dash");
        long afterclear = sf.GetFrameCount("dash");
        sf.ClearAll();
        string names5 = string.Join(",", sf.GetAnimationNames());
        Teardown();
        return "names=" + names1 + " speed=" + KFormat.B(ownSpeed == speed) + " loop=" + KFormat.B(loop) +
            " mode=" + mode + " frames=" + frames +
            " dur=" + KFormat.B(ownDur1 == dur1) + " tex=" + KFormat.B(texOk) +
            " sp2playing=" + KFormat.B(playing2) + " sp2frame=" + frame2 +
            " sp2speed=" + KFormat.B(ownPlayspeed2 == playspeed2) +
            " sp2progress=" + KFormat.B(ownProgress2 == progress2) + " sp2centered=" + KFormat.B(centered2) +
            " sp2offset=" + KFormat.B(offset2) +
            " sp2fliph=" + KFormat.B(fliph2) + " sp2flipv=" + KFormat.B(flipv2) + " sp2autoplay=" + autoplay2 +
            " sp2paused=" + KFormat.B(paused2) + " sp2stopped=" + KFormat.B(stopped2) + " sp2back=" + KFormat.B(back2) +
            " sp3class=" + sp3class + " sp3playing=" + KFormat.B(playing3) +
            " sp3frame=" + frame3 + " sp3speed=" + KFormat.B(ownPlayspeed3 == playspeed3) +
            " dur2=" + KFormat.B(ownDur2 == dur2) + " dup=" + names2 + " removed=" + names3 + " renamed=" + names4 +
            " afterremove=" + afterremove + " afterclear=" + afterclear + " clearall=" + names5;
    }

    // --- 1.5 every reachable enum's ENGINE integers ------------------------------------------------------------
    public string kotlin_enum() =>
        "Animation.TrackType=" + Ints(new long[] {
            (long)Animation.TrackType.Value, (long)Animation.TrackType.Position3D,
            (long)Animation.TrackType.Rotation3D, (long)Animation.TrackType.Scale3D,
            (long)Animation.TrackType.BlendShape, (long)Animation.TrackType.Method,
            (long)Animation.TrackType.Bezier, (long)Animation.TrackType.Audio,
            (long)Animation.TrackType.Animation }) +
        "|Animation.InterpolationType=" + Ints(new long[] {
            (long)Animation.InterpolationType.Nearest, (long)Animation.InterpolationType.Linear,
            (long)Animation.InterpolationType.Cubic, (long)Animation.InterpolationType.LinearAngle,
            (long)Animation.InterpolationType.CubicAngle, (long)Animation.InterpolationType.Makima,
            (long)Animation.InterpolationType.MakimaAngle }) +
        "|Animation.UpdateMode=" + Ints(new long[] {
            (long)Animation.UpdateMode.Continuous, (long)Animation.UpdateMode.Discrete,
            (long)Animation.UpdateMode.Capture }) +
        "|Animation.LoopMode=" + Ints(new long[] {
            (long)Animation.LoopModeEnum.None, (long)Animation.LoopModeEnum.Linear,
            (long)Animation.LoopModeEnum.Pingpong }) +
        "|Animation.LoopedFlag=" + Ints(new long[] {
            (long)Animation.LoopedFlag.None, (long)Animation.LoopedFlag.End,
            (long)Animation.LoopedFlag.Start }) +
        "|Animation.FindMode=" + Ints(new long[] {
            (long)Animation.FindMode.Nearest, (long)Animation.FindMode.Approx,
            (long)Animation.FindMode.Exact }) +
        "|AnimationMixer.AnimationCallbackModeProcess=" + Ints(new long[] {
            (long)AnimationMixer.AnimationCallbackModeProcess.Physics,
            (long)AnimationMixer.AnimationCallbackModeProcess.Idle,
            (long)AnimationMixer.AnimationCallbackModeProcess.Manual }) +
        "|AnimationMixer.AnimationCallbackModeMethod=" + Ints(new long[] {
            (long)AnimationMixer.AnimationCallbackModeMethod.Deferred,
            (long)AnimationMixer.AnimationCallbackModeMethod.Immediate }) +
        "|AnimationMixer.AnimationCallbackModeDiscrete=" + Ints(new long[] {
            (long)AnimationMixer.AnimationCallbackModeDiscrete.Dominant,
            (long)AnimationMixer.AnimationCallbackModeDiscrete.Recessive,
            (long)AnimationMixer.AnimationCallbackModeDiscrete.ForceContinuous }) +
        "|AnimationNode.FilterAction=" + Ints(new long[] {
            (long)AnimationNode.FilterAction.Ignore, (long)AnimationNode.FilterAction.Pass,
            (long)AnimationNode.FilterAction.Stop, (long)AnimationNode.FilterAction.Blend }) +
        "|AnimationNodeAnimation.PlayMode=" + Ints(new long[] {
            (long)AnimationNodeAnimation.PlayModeEnum.Forward,
            (long)AnimationNodeAnimation.PlayModeEnum.Backward }) +
        "|AnimationNodeBlendSpace1D.BlendMode=" + Ints(new long[] {
            (long)AnimationNodeBlendSpace1D.BlendModeEnum.Interpolated,
            (long)AnimationNodeBlendSpace1D.BlendModeEnum.Discrete,
            (long)AnimationNodeBlendSpace1D.BlendModeEnum.DiscreteCarry }) +
        "|AnimationNodeBlendSpace1D.SyncMode=" + Ints(new long[] {
            (long)AnimationNodeBlendSpace1D.SyncModeEnum.None,
            (long)AnimationNodeBlendSpace1D.SyncModeEnum.Independent,
            (long)AnimationNodeBlendSpace1D.SyncModeEnum.CyclicMutable,
            (long)AnimationNodeBlendSpace1D.SyncModeEnum.CyclicConstant }) +
        "|AnimationNodeBlendSpace2D.BlendMode=" + Ints(new long[] {
            (long)AnimationNodeBlendSpace2D.BlendModeEnum.Interpolated,
            (long)AnimationNodeBlendSpace2D.BlendModeEnum.Discrete,
            (long)AnimationNodeBlendSpace2D.BlendModeEnum.DiscreteCarry }) +
        "|AnimationNodeBlendSpace2D.SyncMode=" + Ints(new long[] {
            (long)AnimationNodeBlendSpace2D.SyncModeEnum.None,
            (long)AnimationNodeBlendSpace2D.SyncModeEnum.Independent,
            (long)AnimationNodeBlendSpace2D.SyncModeEnum.CyclicMutable,
            (long)AnimationNodeBlendSpace2D.SyncModeEnum.CyclicConstant }) +
        "|AnimationNodeOneShot.OneShotRequest=" + Ints(new long[] {
            (long)AnimationNodeOneShot.OneShotRequest.None, (long)AnimationNodeOneShot.OneShotRequest.Fire,
            (long)AnimationNodeOneShot.OneShotRequest.Abort, (long)AnimationNodeOneShot.OneShotRequest.FadeOut }) +
        "|AnimationNodeOneShot.MixMode=" + Ints(new long[] {
            (long)AnimationNodeOneShot.MixModeEnum.Blend, (long)AnimationNodeOneShot.MixModeEnum.Add }) +
        "|AnimationNodeStateMachine.StateMachineType=" + Ints(new long[] {
            (long)AnimationNodeStateMachine.StateMachineTypeEnum.Root,
            (long)AnimationNodeStateMachine.StateMachineTypeEnum.Nested,
            (long)AnimationNodeStateMachine.StateMachineTypeEnum.Grouped }) +
        "|AnimationNodeStateMachineTransition.SwitchMode=" + Ints(new long[] {
            (long)AnimationNodeStateMachineTransition.SwitchModeEnum.Immediate,
            (long)AnimationNodeStateMachineTransition.SwitchModeEnum.Sync,
            (long)AnimationNodeStateMachineTransition.SwitchModeEnum.AtEnd }) +
        "|AnimationNodeStateMachineTransition.AdvanceMode=" + Ints(new long[] {
            (long)AnimationNodeStateMachineTransition.AdvanceModeEnum.Disabled,
            (long)AnimationNodeStateMachineTransition.AdvanceModeEnum.Enabled,
            (long)AnimationNodeStateMachineTransition.AdvanceModeEnum.Auto }) +
        "|AnimationPlayer.AnimationProcessCallback=" + Ints(new long[] {
            (long)AnimationPlayer.AnimationProcessCallback.Physics,
            (long)AnimationPlayer.AnimationProcessCallback.Idle,
            (long)AnimationPlayer.AnimationProcessCallback.Manual }) +
        "|AnimationPlayer.AnimationMethodCallMode=" + Ints(new long[] {
            (long)AnimationPlayer.AnimationMethodCallMode.Deferred,
            (long)AnimationPlayer.AnimationMethodCallMode.Immediate }) +
        "|AnimationTree.AnimationProcessCallback=" + Ints(new long[] {
            (long)AnimationTree.AnimationProcessCallback.Physics,
            (long)AnimationTree.AnimationProcessCallback.Idle,
            (long)AnimationTree.AnimationProcessCallback.Manual }) +
        "|SpriteFrames.LoopMode=" + Ints(new long[] {
            (long)SpriteFrames.LoopMode.None, (long)SpriteFrames.LoopMode.Linear,
            (long)SpriteFrames.LoopMode.Pingpong }) +
        "|Error=" + Ints(new long[] { (long)Error.Ok, (long)Error.Unavailable }) +
        "|Tween.TransitionType=" + Ints(new long[] { (long)Tween.TransitionType.Linear }) +
        "|Tween.EaseType=" + Ints(new long[] { (long)Tween.EaseType.InOut });

    // --- 1.5 the meta-driven scalar widths, measured with a value that is NOT float32-exact --------------------
    public string kotlin_width(
        double length, double step, double keytime, double keytrans,
        double speedscale, double playspeed, double position, double framespeed)
    {
        Rig r = Rig(false);
        Animation a = r.Anim;
        AnimationPlayer p = r.Player;
        a.Length = 0.1;
        a.Step = 0.1f;
        int t = a.AddTrack(Animation.TrackType.Value);
        a.TrackSetPath(t, "Target:scale");
        a.TrackInsertKey(t, 0.1, new Vector2(0f, 0f));
        a.TrackSetKeyTransition(t, 0, 0.1f);
        double ownLength = a.Length;
        float ownStep = a.Step;
        double ownKeytime = a.TrackGetKeyTime(t, 0);
        float ownKeytrans = a.TrackGetKeyTransition(t, 0);
        p.Play("run");
        p.SpeedScale = 0.1f;
        p.Seek(0.1, true);
        float ownSpeedscale = p.SpeedScale;
        float ownPlayspeed = p.GetPlayingSpeed();
        double ownPosition = p.CurrentAnimationPosition;
        var sf = Own(new SpriteFrames());
        sf.AddAnimation("run");
        sf.SetAnimationSpeed("run", 0.1);
        double ownFramespeed = sf.GetAnimationSpeed("run");
        bool narrowed = ownStep != 0.1 && ownKeytrans != 0.1 && ownSpeedscale != 0.1 && ownPlayspeed != 0.1;
        bool wide = ownLength == 0.1 && ownKeytime == 0.1 && ownPosition == 0.1 && ownFramespeed == 0.1;
        int idx = a.TrackFindKey(t, 0.1, Animation.FindMode.Nearest);
        long count = a.TrackGetKeyCount(t);
        Teardown();
        return "length=" + KFormat.B(ownLength == length) + " step=" + KFormat.B(ownStep == step) +
            " keytime=" + KFormat.B(ownKeytime == keytime) + " keytrans=" + KFormat.B(ownKeytrans == keytrans) +
            " speedscale=" + KFormat.B(ownSpeedscale == speedscale) + " playspeed=" + KFormat.B(ownPlayspeed == playspeed) +
            " position=" + KFormat.B(ownPosition == position) + " framespeed=" + KFormat.B(ownFramespeed == framespeed) +
            " narrowed=" + KFormat.B(narrowed) + " wide=" + KFormat.B(wide) + " idx=" + idx + " count=" + count;
    }

    // --- 1.5 the CURRENT signatures, called explicitly so both languages bind the same engine hash --------------
    public string kotlin_compat(double seekpos, double valueX, double valueY)
    {
        Rig r = Rig(true);
        Animation a = r.Anim;
        AnimationPlayer p = r.Player;
        AnimationTree tree = r.Tree;
        AnimationNodeStateMachine sm = r.Sm;
        int vt = r.Vt;
        p.Play("run");
        p.Seek(0.5, true, false);
        double ownSeekpos = p.CurrentAnimationPosition;
        p.CurrentAnimation = "run";
        p.AssignedAnimation = "run";
        var ap = new AnimationPlayer();
        ap.Autoplay = "run";
        string autoplay = ap.Autoplay.ToString();
        ap.Autoplay = "";
        ap.Free();
        Vector2 value = a.ValueTrackInterpolate(vt, 1.0, false).AsVector2();
        int bz = a.AddTrack(Animation.TrackType.Bezier);
        a.TrackSetPath(bz, "Target:custom");
        a.BezierTrackInsertKey(bz, 0.0, 0.0f);
        int key = a.BezierTrackInsertKey(bz, 2.0, 10.0f, new Vector2(-0.25f, 0f), new Vector2(0.25f, 0f));
        Vector2 inh = a.BezierTrackGetKeyInHandle(bz, key);
        int found = a.TrackFindKey(vt, 2.0, Animation.FindMode.Exact, false, false);
        var na = Own(new AnimationNodeAnimation());
        na.Animation = "run";
        var b1 = Own(new AnimationNodeBlendSpace1D());
        b1.AddBlendPoint(na, 0f, -1, "p0");
        var b2 = Own(new AnimationNodeBlendSpace2D());
        b2.AutoTriangles = false;
        b2.AddBlendPoint(na, new Vector2(0f, 0f), -1, "a");
        var bt = Own(new AnimationNodeBlendTree());
        bt.AddNode("anim", na, new Vector2(10f, 20f));
        sm.AddNode("extra", na, new Vector2(10f, 20f));
        tree.TreeRoot = sm;
        var pb = tree.Get("parameters/playback").As<AnimationNodeStateMachinePlayback>()
            ?? throw new InvalidOperationException("the tree has no playback parameter");
        pb.Start("walk");
        pb.Travel("idle", true);
        string travel = Names(pb.GetTravelPath());
        pb.Dispose();
        string typed = p.CurrentAnimation.ToString();
        string assigned = p.AssignedAnimation.ToString();
        long b1count = b1.GetBlendPointCount();
        string b1name = b1.GetBlendPointName(0).ToString();
        long b2count = b2.GetBlendPointCount();
        bool bthas = bt.HasNode("anim");
        bool smhas = sm.HasNode("extra");
        string rootclass = Own(tree.GetTreeRoot()).GetClass();
        Teardown();
        return "seekpos=" + KFormat.B(ownSeekpos == seekpos) + " typed=" + typed + " assigned=" + assigned +
            " autoplay=" + autoplay +
            " value=" + KFormat.B(value.X == valueX && value.Y == valueY) + " bezierkey=" + key +
            " handle=" + KFormat.B(inh == new Vector2(-0.25f, 0f)) + " find=" + found +
            " b1count=" + b1count + " b1name=" + b1name + " b2count=" + b2count + " bthas=" + KFormat.B(bthas) +
            " smhas=" + KFormat.B(smhas) +
            " rootclass=" + rootclass + " travel=" + travel;
    }

    // --- 1.5 the engine's REGISTRATION of the authoring virtuals -----------------------------------------------
    private static string Reg(GodotObject obj, string method)
    {
        long listed = 0;
        long flags = -1;
        foreach (var entry in obj.GetMethodList())
        {
            if (entry["name"].AsString() == method)
            {
                listed += 1;
                flags = entry["flags"].AsInt64();
            }
        }
        return method + ":" + KFormat.B(obj.HasMethod(method)) + ":" + listed + ":" + flags;
    }

    public string kotlin_virtual()
    {
        var node = Own(new AnimationNodeTimeScale());
        var ext = Own(new AnimationNodeExtension());
        var player = new AnimationPlayer();
        string[] virtuals =
        {
            "_get_caption", "_get_child_by_name", "_get_child_nodes", "_get_parameter_default_value",
            "_get_parameter_list", "_has_filter", "_is_parameter_read_only", "_process",
        };
        var parts = virtuals.Select(v => Reg(node, v)).ToList();
        parts.Add("ext:" + Reg(ext, "_process_animation_node"));
        parts.Add("mixer:" + Reg(player, "_post_process_key_value"));
        player.Free();
        Teardown();
        return string.Join("|", parts);
    }
}

internal sealed class Rig
{
    public Node2D Target;
    public Animation Anim;
    public AnimationPlayer Player;
    public AnimationTree Tree;
    public AnimationNodeStateMachine Sm;
    public int Vt;

    public Rig(Node2D target, Animation anim, AnimationPlayer player, AnimationTree tree,
        AnimationNodeStateMachine sm, int vt)
    {
        Target = target;
        Anim = anim;
        Player = player;
        Tree = tree;
        Sm = sm;
        Vt = vt;
    }
}
