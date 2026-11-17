extends Node

# P5-349 (matrix 1.5) — `SkeletonModifier3D`'s four virtuals, handed back to the engine code that asks them. Nothing here
# calls a virtual: every cell is an observation of a `Skeleton3D` pass, because `Skeleton3D` is the only product caller
# of this family in the pinned 4.8-beta3 tree.
# The caller chain is `Skeleton3D::advance` (scene/3d/skeleton_3d.cpp:472-478) → `_update_deferred(UPDATE_FLAG_MODIFIER)`
# (:1010-1024, which queues `NOTIFICATION_UPDATE_SKELETON` **at most once per frame**, :1020-1022) → that notification
# (:352-462) → `_process_modifiers()` (:1239-1277) → `mod->process_modification(update_delta)` (:1257 / :1271) →
# `SkeletonModifier3D::process_modification` (scene/3d/skeleton_modifier_3d.cpp:126-132) → `_process_modification`
# (:134-143) → the two `GDVIRTUAL_CALL`s. Read that way the family has four facts worth a driver:
#  * **The delta is the accumulated one, and every pass eats it.** `advance` adds into `update_delta` (:475) and nothing
#    zeroes it but `_process_modifiers` (:1275-1276) — including when the modifier is inactive, because
#    `process_modification` returns at :127-129 *inside* that loop. So `advance(0.25)` twice is one ask carrying `0.5`
#    (`accumulate`), the next `advance(0.125)` is `0.125` and not `0.625` (`consumed`), and a delta spent while
#    inactive never reaches the next activation (`inactive_eats`).
#  * **Being in the tree is not being in the pass.** `_find_modifiers` (:1225-1237) walks `get_child(i)` only, so a
#    modifier under a `Node3D` child of the skeleton is invisible; `add/move/remove_child_notify` (:1279-1294) re-dirty
#    the list, so a `move_child` alone arms one pass (:505-508); and the child order *is* the ask order, which two
#    modifiers with different offsets can read out of each other's writes.
#  * **A modifier's write does not survive its own frame.** The notification snapshots every bone pose before the loop
#    (:365-374, `BonePoseBackup` skeleton_3d.h:147-167 — note it carries `global_pose` too) and restores all of it at
#    :455-458 once the skin transforms have been pushed (:440-452). So `get_bone_pose_position(0)` reads the base pose
#    after every pass that modified, and the only script-visible trace that a bone *was* changed is that the write set
#    `UPDATE_FLAG_POSE` (`set_bone_pose_position` :903-914 → `_make_dirty()` :1004-1008), which is what lets the
#    notification reach `emit_signal(skeleton_updated)` at :386 instead of returning at :381-385. This driver counts
#    that pair (`modification_processed`, `skeleton_updated`) for exactly that reason: the value `:1267` interpolates
#    for `influence < 1` goes to the RenderingServer and is readable from no channel, so the blend itself is a
#    documented boundary and the two operands it consumes — what the modifier found and what it wrote — are what
#    `poses=` below reports.
#  * **The two refusals of one virtual look alike and are not alike.** cpp:135 asks `_process_modification_with_delta`
#    and, if unanswered, cpp:139 asks `_process_modification` — inside the `#ifndef DISABLE_DEPRECATED` at :138, i.e.
#    compiled into every ordinary build (SConstruct:190 default True, :608-609), which is the misreading P5-348b
#    closed. Both halves are `GDVIRTUAL_CALL`, so a refusal prints nothing: this binding answers a missing name with
#    `err_invalid_method` + `table_miss` + one `miss_names` histogram line (KotlinScript.kt:1914-1918 → :1953-1961) and
#    a *present name of the wrong arity* with `err_too_few`/`err_too_many` and no miss line at all
#    (KotlinScript.kt:1907-1912 → KotlinScriptMethods.kt:2320-2329, which answers before any reader runs). The
#    engine's behavior is identical in both cases — `process_modification` emits `modification_processed` at :131 as if
#    it had been answered — so only the ledger separates "the script named nothing" from "the script named it wrongly",
#    and that is what the last two groups are for.
# The three fixtures are the three declaration shapes. `kotlin_custom_skeleton_modifier.kt` declares all four virtuals
# plus the `_set_active` decoy (h:107 is a plain C++ virtual with no `GDVIRTUAL_BIND`, so `sat=0` under every `active`
# toggle is the negative half of "who calls this name"). `..._legacy.kt` declares only the deprecated zero-arg name, so
# the fall-through is the only thing that can modify a bone. `..._unbound.kt` declares the right words with the wrong
# arities. `_skeleton_changed` is handed `GDVIRTUAL2(_skeleton_changed, Skeleton3D*, Skeleton3D*)` (h:101, bound cpp:176)
# and its null half is reachable twice — the first parenting (`changes=` carries `0>id`) and a move under a
# non-skeleton (`id>0`, and then `_validate_bone_names` is *not* asked: cpp:70 gates it on `if (new_sk)`).
# `modifier_callback_mode_process` stays MANUAL in every group but the fourth: `advance()` is the only deterministic
# source of a delta, and the IDLE/PHYSICS arms (:463-468) run off frame time, so those cells assert cadence and sign
# and print what they measured rather than pinning a number.

const BASE_X := 2.0
const OFFSET_A := 5.0
const OFFSET_B := 9.0
const OFFSET_GD := 7.0
const SCRIPT_ANSWERED := "res://scripts/kotlin_custom_skeleton_modifier.kt"
const SCRIPT_LEGACY := "res://scripts/kotlin_custom_skeleton_modifier_legacy.kt"
const SCRIPT_UNBOUND := "res://scripts/kotlin_custom_skeleton_modifier_unbound.kt"
# The names as the engine asks with them — the `GDVIRTUAL_BIND` spellings, which is what `miss_names` keys on
# (KotlinScript.kt:799-820), not the C++ virtuals they wrap.
const V_DELTA := "_process_modification_with_delta"
const V_LEGACY := "_process_modification"
const V_CHANGED := "_skeleton_changed"
const V_VALIDATE := "_validate_bone_names"
# Counters no cell in this round may move. `arg_reads=` is deliberately absent: `_skeleton_changed` legitimately hands
# two object arguments, so group 1 and 2 read them, and only the shape group is allowed to expect none.
const CLEAN := ["err_invalid_argument=", "container_fail=", "prop_set_fail=", "obj_gone="]

var failures := 0


# The GDScript twin, for the cell that needs two modifiers whose order is readable: it records the pose it found before
# writing and the pose it wrote, the same pair the Kotlin fixture reports, so the two traces say who ran first.
class GdModifier:
	extends SkeletonModifier3D

	var offset := 0.0
	var sink := []

	func _process_modification_with_delta(delta: float) -> void:
		var skeleton := get_skeleton()
		if skeleton == null:
			sink.append("-")
			return
		var before := str(skeleton.get_bone_pose_position(0).x)
		skeleton.set_bone_pose_position(0, Vector3(offset, 0.0, 0.0))
		sink.append("%s>%s" % [before, str(offset)])

	func kotlin_state() -> String:
		return "script=GdModifier poses=" + ";".join(sink)


func _ready() -> void:
	# Each group awaits frames inside itself, so each is a coroutine and each call needs `await` — GDScript refuses the
	# bare call at parse time rather than silently returning a signal.
	var passed := await _pass_cells()
	var life := await _lifecycle_cells()
	var blend := await _blend_cells()
	var modes := await _mode_cells()
	var legacy := await _fallback_cells()
	var shape := await _shape_cells()
	print("SKELETON_MODIFIER_RESULT failures=", failures, " pass=", passed, " life=", life, " blend=", blend,
		" modes=", modes, " legacy=", legacy, " shape=", shape)
	# Every rig hangs off this node, so `finish()` closing the scene is what makes the reference half of the round mean
	# anything: the skeletons the `_skeleton_changed` pairs named are reachable only through these children.
	preload("res://scene/probe_result.gd").finish(get_tree(), "skeleton_modifier_probe", failures)


# ---- rigs -------------------------------------------------------------------------------------------------------------
# A skeleton with one bone whose rest pose and current pose both read BASE_X, in the tree, driven by hand.
func _skeleton() -> Skeleton3D:
	var sk := Skeleton3D.new()
	sk.modifier_callback_mode_process = Skeleton3D.MODIFIER_CALLBACK_MODE_PROCESS_MANUAL
	add_child(sk)
	var bone := sk.add_bone("b0")
	sk.set_bone_rest(bone, Transform3D(Basis(), Vector3(BASE_X, 0.0, 0.0)))
	sk.set_bone_pose(bone, Transform3D(Basis(), Vector3(BASE_X, 0.0, 0.0)))
	return sk


# The modifier is attached by the caller, not here: `_skeleton_changed`/`_validate_bone_names` are asked synchronously
# inside `add_child` (cpp:145-150 → :60-73), so a cell that wants them in its own window has to take the ledger
# snapshot first.
func _modifier(path: String, offset: float) -> Dictionary:
	var script = load(path)
	_check(script != null, "rig_script", "%s did not load" % path)
	var mod := SkeletonModifier3D.new()
	mod.set_script(script)
	if mod.has_method("kotlin_offset"):
		mod.call("kotlin_offset", offset)
	var rig := {"mod": mod, "proc": 0, "skel": 0}
	mod.modification_processed.connect(_on_processed.bind(rig))
	return rig


func _attach(sk: Skeleton3D, rig: Dictionary) -> void:
	sk.add_child(rig["mod"])


func _watch(sk: Skeleton3D, rig: Dictionary) -> void:
	sk.skeleton_updated.connect(_on_updated.bind(rig))


func _on_processed(rig: Dictionary) -> void:
	rig["proc"] = int(rig["proc"]) + 1


func _on_updated(rig: Dictionary) -> void:
	rig["skel"] = int(rig["skel"]) + 1


# ---- group 1: one pass, one ask --------------------------------------------------------------------------------------
func _pass_cells() -> int:
	var sk := _skeleton()
	var rig := _modifier(SCRIPT_ANSWERED, OFFSET_A)
	var mod = rig["mod"]
	_watch(sk, rig)
	var before := _probe()
	var state0 := _state(rig)
	_attach(sk, rig)
	var parent_state := _state(rig)
	var mid := _probe()
	await get_tree().process_frame
	var after := _probe()
	var state1 := _state(rig)
	var cells := 0
	# Parenting asks the pair, in the engine's own order: `_skeleton_changed(null, sk)` (cpp:67-68) then
	# `_validate_bone_names` (:70-71) — and for this fixture neither of them is a miss.
	cells += _count(_num(parent_state, "chg") == 1 and _num(parent_state, "val") == 1
		and _num(parent_state, "dlt") == 0, "parent_pair", parent_state)
	var asked := _list(parent_state, "asked")
	cells += _count(asked == ["c", "v"], "parent_order", parent_state)
	cells += _count(_token(parent_state, "changes=").split(">")[0] == "0", "parent_old_null", parent_state)
	cells += _count(_miss(before, mid, V_CHANGED) == 0 and _miss(before, mid, V_VALIDATE) == 0, "parent_no_miss",
		"%s|%s" % [_token(mid, "miss_names="), _token(after, "miss_names=")])
	# The pass `add_child_notify` armed (:1279-1282 → :505-508): one ask, carrying the delta nothing advanced. Kotlin
	# renders that `0.0`, which is why every delta expectation below spells the float the way `Double.toString` does.
	cells += _count(_num(state1, "dlt") - _num(state0, "dlt") == 1, "arm_asks_once", state1)
	# cpp:135-137 is `if (GDVIRTUAL_CALL(_process_modification_with_delta, p_delta)) { return; }` — an answered modern
	# name never falls through, so a fixture that declares both names must still show `lgc=0`. Group 5 is the same pair
	# read the other way round.
	cells += _count(_num(state1, "lgc") == 0, "modern_short_circuits_legacy", state1)
	cells += _count(_last(_list(state1, "deltas")) == "0.0", "arm_delta_zero", state1)
	cells += _count(int(rig["proc"]) == 1, "arm_processed", str(rig["proc"]))
	# ... and because the fixture wrote a bone inside the ask, `UPDATE_FLAG_POSE` got set from the notification itself,
	# so it reached :386 instead of returning at :381. This is the only signal a script has that a modifier modified.
	cells += _count(int(rig["skel"]) == 1, "arm_updated", str(rig["skel"]))
	# The pose the driver can read afterwards is the base again: :455-458 puts back what :369-371 saved.
	cells += _count(_pose(sk) == BASE_X, "arm_restored", str(_pose(sk)))
	cells += _count(_list(state1, "poses")[0] == "%s>%s" % [_f(BASE_X), _f(OFFSET_A)], "arm_pre_post", state1)
	cells += _count(_clean(before, after), "arm_clean", "%s|%s" % [before, after])
	# accumulate: two advances, one frame, one ask carrying the sum.
	sk.advance(0.25)
	sk.advance(0.25)
	before = _probe()
	await get_tree().process_frame
	after = _probe()
	state0 = state1
	state1 = _state(rig)
	cells += _count(_num(state1, "dlt") - _num(state0, "dlt") == 1, "accumulate_asks", state1)
	cells += _count(_last(_list(state1, "deltas")) == "0.5", "accumulate_sum", state1)
	cells += _count(_clean(before, after), "accumulate_clean", "%s|%s" % [before, after])
	# consumed: :1275-1276 zeroed the accumulator, so the next ask carries only its own advance.
	sk.advance(0.125)
	await get_tree().process_frame
	state0 = state1
	state1 = _state(rig)
	cells += _count(_last(_list(state1, "deltas")) == "0.125", "consumed", state1)
	# One notify per frame: an advance and a driver-side pose write in the same window are still one ask (:1020-1022),
	# and the ask still finds the base, because the previous pass restored before this one began.
	sk.advance(0.25)
	sk.set_bone_pose_position(0, Vector3(BASE_X + 1.0, 0.0, 0.0))
	before = _probe()
	await get_tree().process_frame
	after = _probe()
	state0 = state1
	state1 = _state(rig)
	cells += _count(_num(state1, "dlt") - _num(state0, "dlt") == 1, "once_per_frame", state1)
	cells += _count(_last(_list(state1, "deltas")) == "0.25", "once_per_frame_delta", state1)
	cells += _count(_clean(before, after), "once_per_frame_clean", "%s|%s" % [before, after])
	# Asked but writing nothing: the ask still runs, `modification_processed` still fires (cpp:131 is after the
	# `_process_modification` call, not after a successful one), and `skeleton_updated` does not — this window was armed
	# by `advance()` alone, so nothing set the POSE flag and the notification returned at :381-385.
	mod.call("kotlin_write", 0)
	sk.advance(0.25)
	await get_tree().process_frame
	state0 = state1
	state1 = _state(rig)
	cells += _count(_num(state1, "dlt") - _num(state0, "dlt") == 1, "refuse_asked", state1)
	cells += _count(_last(_list(state1, "poses")) == "%s=n" % _f(BASE_X + 1.0), "refuse_no_write", state1)
	cells += _count(int(rig["proc"]) == 5 and int(rig["skel"]) == 4, "refuse_pair",
		"%d/%d" % [int(rig["proc"]), int(rig["skel"])])
	# Inactive: :127-129 returns before both the ask and the emit, and :1276 still eats the delta.
	mod.active = false
	sk.advance(0.5)
	before = _probe()
	await get_tree().process_frame
	after = _probe()
	state0 = state1
	state1 = _state(rig)
	var proc_off := int(rig["proc"])
	var skel_off := int(rig["skel"])
	cells += _count(_num(state1, "dlt") == _num(state0, "dlt"), "inactive_silent", state1)
	cells += _count(int(rig["proc"]) == proc_off and int(rig["skel"]) == skel_off, "inactive_no_emit",
		"%d/%d" % [proc_off, skel_off])
	cells += _count(_clean(before, after), "inactive_clean", "%s|%s" % [before, after])
	# Re-activated through `set_active`, which arms its own pass by way of `_force_update_skeleton_skin` (cpp:101-107 →
	# :84-93 → `Skeleton3D::force_update_deferred` :1116-1118 → `_make_dirty()`). The ask lands with 0.0, not with the
	# 0.5 the dead pass swallowed — and `skeleton_updated` fires this time because the arming itself set POSE.
	mod.active = true
	await get_tree().process_frame
	state0 = state1
	state1 = _state(rig)
	cells += _count(_num(state1, "dlt") - _num(state0, "dlt") == 1, "reactivate_asks", state1)
	cells += _count(_last(_list(state1, "deltas")) == "0.0", "inactive_eats", state1)
	cells += _count(int(rig["skel"]) == skel_off + 1, "reactivate_updated", str(int(rig["skel"])))
	# `_set_active` is not a virtual: h:107 declares it, cpp:101-107 calls it, and cpp:171-177 binds no `GDVIRTUAL` for
	# it — so the table entry this fixture declares for the name is never reached.
	cells += _count(_num(state1, "sat") == 0, "set_active_not_virtual", state1)
	# The class's two exported properties, read through the scripted instance and through the engine's own list.
	mod.influence = 0.5
	cells += _count(_close(mod.influence, 0.5) and _close(mod.get_influence(), 0.5), "influence_round_trip",
		str(mod.influence))
	cells += _count(_prop(mod, "influence")[0] == TYPE_FLOAT and _prop(mod, "influence")[1] == "0,1,0.001",
		"influence_hint", str(_prop(mod, "influence")))
	cells += _count(_prop(mod, "active")[0] == TYPE_BOOL, "active_hint", str(_prop(mod, "active")))
	mod.influence = 1.0
	mod.call("kotlin_write", 1)
	return cells


# ---- group 2: what the skeleton the modifier stands on does ----------------------------------------------------------
func _lifecycle_cells() -> int:
	var sk1 := _skeleton()
	var sk2 := _skeleton()
	var rig := _modifier(SCRIPT_ANSWERED, OFFSET_A)
	var mod = rig["mod"]
	_watch(sk1, rig)
	_attach(sk1, rig)
	await get_tree().process_frame
	var state := _state(rig)
	var id1 := sk1.get_instance_id()
	var id2 := sk2.get_instance_id()
	var cells := 0
	# b1 reparent: the pair moves once and it moves once only — `remove_child` alone reaches :151-154, which does not
	# touch `skeleton_id`.
	sk1.remove_child(mod)
	_watch(sk2, rig)
	sk2.add_child(mod)
	state = _state(rig)
	cells += _count(_num(state, "chg") == 2, "reparent_changed_once", state)
	cells += _count(_list(state, "changes")[1] == "%d>%d" % [id1, id2], "reparent_ids", state)
	cells += _count(_num(state, "val") == 2, "reparent_validated", state)
	# b2 the same-skeleton round trip: the stored id still resolves, so `old_sk != new_sk` (cpp:67) is false and only
	# the :70 half runs. A fixture that answered `_validate_bone_names` only on a change would see nothing here.
	sk2.remove_child(mod)
	sk2.add_child(mod)
	state = _state(rig)
	cells += _count(_num(state, "chg") == 2, "same_skeleton_no_change", state)
	cells += _count(_num(state, "val") == 3, "same_skeleton_validates", state)
	# b3 out from under any skeleton: `_update_skeleton_path` clears the id (cpp:50-56), so the pair answers
	# (id, null) — and `_validate_bone_names` is not asked at all, which is the one place cpp:67-72 parts company.
	var plain := Node3D.new()
	add_child(plain)
	sk2.remove_child(mod)
	plain.add_child(mod)
	state = _state(rig)
	cells += _count(_num(state, "chg") == 3, "outward_changed", state)
	cells += _count(_list(state, "changes")[2] == "%d>0" % id2, "outward_new_null", state)
	cells += _count(_num(state, "val") == 3, "outward_no_validate", state)
	# b4 back in: the id was cleared, so the first half now reads (0, id) — the same shape as the very first parenting
	# for a different reason, which is what `changes=` and not a counter is here for.
	plain.remove_child(mod)
	sk2.add_child(mod)
	state = _state(rig)
	cells += _count(_list(state, "changes")[3] == "0>%d" % id2, "back_in_old_null", state)
	cells += _count(_num(state, "val") == 4, "back_in_validates", state)
	# b5 a modifier the skeleton cannot see: `_find_modifiers` walks direct children only (:1229-1233). Parented under
	# a `Node3D` child of the skeleton it is asked nothing at all — not even the pair, because old and new both resolve
	# to null (cpp:64-67).
	var holder := Node3D.new()
	sk2.add_child(holder)
	var blind := _modifier(SCRIPT_ANSWERED, OFFSET_A)
	holder.add_child(blind["mod"])
	sk2.advance(0.25)
	await get_tree().process_frame
	var blind_state := _state(blind)
	cells += _count(_num(blind_state, "chg") == 0 and _num(blind_state, "val") == 0, "grandchild_not_resolved",
		blind_state)
	cells += _count(_num(blind_state, "dlt") == 0, "grandchild_never_asked", blind_state)
	cells += _count(_num(_state(rig), "dlt") > 0, "sibling_still_asked", _state(rig))
	# b6 the order of the walk is the order of the children, and two modifiers read each other's writes because the
	# restore only happens at the end of the notification (:455-458) — so the trace order is evidence, not a guess.
	var gd_rig := _gd_modifier(OFFSET_GD)
	var gd = gd_rig["mod"]
	sk2.add_child(gd)
	sk2.move_child(mod, sk2.get_child_count() - 1)
	await get_tree().process_frame
	var trace_a := _last(_list(_state(rig), "poses"))
	var trace_gd := _last(_list(_state(gd_rig), "poses"))
	cells += _count(trace_a.begins_with(_f(OFFSET_GD)), "order_kotlin_last", trace_a + "|" + trace_gd)
	cells += _count(trace_gd.begins_with(_f(BASE_X)), "order_gd_first", trace_a + "|" + trace_gd)
	sk2.move_child(mod, 0)
	await get_tree().process_frame
	trace_a = _last(_list(_state(rig), "poses"))
	trace_gd = _last(_list(_state(gd_rig), "poses"))
	cells += _count(trace_a.begins_with(_f(BASE_X)) and trace_gd.begins_with(_f(OFFSET_A)), "move_flips_order",
		trace_a + "|" + trace_gd)
	# Moving re-dirties the list (:1287-1291), so a `move_child` alone is enough to arm a pass — no advance needed.
	var before := _probe()
	var asks := _num(_state(rig), "dlt")
	sk2.move_child(gd, 0)
	await get_tree().process_frame
	cells += _count(_num(_state(rig), "dlt") == asks + 1, "move_arms_pass", _state(rig))
	cells += _count(_clean(before, _probe()), "move_clean", before)
	return cells


func _gd_modifier(offset: float) -> Dictionary:
	var gd := GdModifier.new()
	gd.offset = offset
	var rig := {"mod": gd, "proc": 0, "skel": 0}
	gd.modification_processed.connect(_on_processed.bind(rig))
	return rig


# ---- group 3: what a frame leaves behind ---------------------------------------------------------------------------
func _blend_cells() -> int:
	var sk := _skeleton()
	var rig := _modifier(SCRIPT_ANSWERED, OFFSET_A)
	var mod = rig["mod"]
	_watch(sk, rig)
	_attach(sk, rig)
	await get_tree().process_frame
	var cells := 0
	mod.influence = 0.5
	# Pass one at half weight: the ask still sees the base and still writes the whole offset. Those two numbers are the
	# operands of `:1267`'s `modifier_pose_cache.interpolate_with(pose_cache, influence)` — the first one is what
	# `make_bone_modified()` snapshotted at the instant of the write (:890-892, skeleton_3d.h:124-127) — and the result
	# is pushed to the skin (:440-452) and then restored away (:455-458), so no channel can read the interpolated value
	# back. Asserting the operands and the restore is as far as a driver reaches.
	sk.advance(0.25)
	await get_tree().process_frame
	var state := _state(rig)
	var first := _last(_list(state, "poses"))
	cells += _count(first == "%s>%s" % [_f(BASE_X), _f(OFFSET_A)], "blend_operands", state)
	cells += _count(_pose(sk) == BASE_X, "blend_restored", str(_pose(sk)))
	cells += _count(int(rig["skel"]) == 2, "blend_updated_twice", str(int(rig["skel"])))
	# Pass two, identical input: the base again, never the half-weighted value. This is the cell that says a modifier
	# compounds nowhere — `influence` scales each frame against the stored pose, not against the last frame's result.
	sk.advance(0.25)
	await get_tree().process_frame
	var second := _last(_list(_state(rig), "poses"))
	cells += _count(second == first, "blend_does_not_compound", first + "|" + second)
	cells += _count(_close(mod.influence, 0.5), "influence_holds", str(mod.influence))
	# Zero weight takes the same branch (:1255) and leaves the same traces; the difference is only in what :1267 hands
	# the rendering server, which is the boundary above.
	mod.influence = 0.0
	sk.advance(0.25)
	await get_tree().process_frame
	cells += _count(_last(_list(_state(rig), "poses")) == first, "zero_weight_same_trace", _state(rig))
	cells += _count(_pose(sk) == BASE_X, "zero_weight_pose", str(_pose(sk)))
	mod.influence = 1.0
	return cells


# ---- group 4: who advances the delta --------------------------------------------------------------------------------
func _mode_cells() -> int:
	var sk := _skeleton()
	var rig := _modifier(SCRIPT_ANSWERED, OFFSET_A)
	var mod = rig["mod"]
	_watch(sk, rig)
	_attach(sk, rig)
	await get_tree().process_frame
	var cells := 0
	var asks := _num(_state(rig), "dlt")
	# MANUAL installs neither internal process (`_process_changed` :492-501 takes the `else` arm for this mode), so
	# three frames of nothing to do ask nothing.
	await get_tree().process_frame
	await get_tree().process_frame
	await get_tree().process_frame
	cells += _count(_num(_state(rig), "dlt") == asks, "manual_never_runs", _state(rig))
	cells += _count(int(rig["proc"]) == 1, "manual_no_emit", str(int(rig["proc"])))
	# IDLE installs the internal process and each frame hands `advance(get_process_delta_time())` (:463-465). Which
	# frame the first ask lands in is a deferred-notification ordering question this file does not pin, so the window is
	# two frames and the assertion is that the count grew and that everything after it carries a real delta.
	sk.modifier_callback_mode_process = Skeleton3D.MODIFIER_CALLBACK_MODE_PROCESS_IDLE
	await get_tree().process_frame
	await get_tree().process_frame
	var idle_state := _state(rig)
	cells += _count(_num(idle_state, "dlt") > asks, "idle_runs", idle_state)
	var idle_delta := _last(_list(idle_state, "deltas"))
	cells += _count(float(idle_delta) > 0.0, "idle_delta_positive", idle_delta)
	# PHYSICS is the same call with `get_physics_process_delta_time()` (:466-468), and the mode swap turns the idle arm
	# off, so the asks that follow are physics-paced.
	sk.modifier_callback_mode_process = Skeleton3D.MODIFIER_CALLBACK_MODE_PROCESS_PHYSICS
	await get_tree().physics_frame
	await get_tree().physics_frame
	var physics_state := _state(rig)
	var physics_delta := _last(_list(physics_state, "deltas"))
	cells += _count(_num(physics_state, "dlt") > _num(idle_state, "dlt"), "physics_runs", physics_state)
	cells += _count(float(physics_delta) > 0.0, "physics_delta_positive", physics_delta)
	# Back to MANUAL, and after one frame to drain whatever was already queued the skeleton goes quiet for good: the
	# mode change itself arms nothing (:480-486 only reaches `_process_changed`).
	sk.modifier_callback_mode_process = Skeleton3D.MODIFIER_CALLBACK_MODE_PROCESS_MANUAL
	await get_tree().process_frame
	asks = _num(_state(rig), "dlt")
	await get_tree().process_frame
	await get_tree().process_frame
	cells += _count(_num(_state(rig), "dlt") == asks, "manual_again_quiet", _state(rig))
	cells += _count(_close(mod.influence, 1.0), "mode_cell_influence", str(mod.influence))
	return cells


# ---- group 5: the deprecated name, which every product build compiles ----------------------------------------------
func _fallback_cells() -> int:
	var sk := _skeleton()
	var rig := _modifier(SCRIPT_LEGACY, OFFSET_B)
	var mod = rig["mod"]
	_watch(sk, rig)
	var before := _probe()
	_attach(sk, rig)
	var mid := _probe()
	await get_tree().process_frame
	var after := _probe()
	var state := _state(rig)
	var cells := 0
	# cpp:135 asks the modern name, gets `CALL_ERROR_INVALID_METHOD`, falls through, and cpp:139 is answered. The bone
	# write happens and both signals fire, so the fallback is not a diagnostic path — in a default build it is the
	# working one, which is the fact P5-348b restored to the census.
	cells += _count(_num(state, "lgc") == 1 and _num(state, "dlt") == 0, "legacy_answers", state)
	cells += _count(_list(state, "poses")[0] == "%s>%s" % [_f(BASE_X), _f(OFFSET_B)], "legacy_writes", state)
	cells += _count(int(rig["proc"]) == 1 and int(rig["skel"]) == 1, "legacy_pair",
		"%d/%d" % [int(rig["proc"]), int(rig["skel"])])
	# The refusal that produced the fallback is counted per name, and it is *not* an arity refusal: the name is absent,
	# so `table_miss`/`miss_names`/`err_invalid_method` move and `err_too_few` does not.
	cells += _count(_miss(before, mid, V_DELTA) == 0, "legacy_delta_deferred", _token(mid, "miss_names="))
	cells += _count(_miss(before, mid, V_LEGACY) == 0, "legacy_no_miss_legacy", _token(mid, "miss_names="))
	# Entering the tree can also ask optional lifecycle methods. The histogram below
	# identifies the two SkeletonModifier3D misses within the aggregate.
	cells += _count(_delta(before, mid, "err_invalid_method=") >= 2, "legacy_invalid_parenting", "%s|%s" % [before, mid])
	cells += _count(_delta(before, mid, "table_miss=") >= 2 and _delta(before, mid, "dispatch_error=") >= 2,
		"legacy_table_miss", "%s|%s" % [before, mid])
	cells += _count(_delta(before, mid, "err_too_few=") == 0 and _delta(before, mid, "err_too_many=") == 0,
		"legacy_not_arity", "%s|%s" % [before, mid])
	# The parenting pair is absent as well, which is why one window carries two refusals; by the next line the
	# histogram names all three missing spellings.
	cells += _count(_miss(before, mid, V_CHANGED) == 1 and _miss(before, mid, V_VALIDATE) == 1, "legacy_pair_absent",
		_token(mid, "miss_names="))
	cells += _count(_miss(mid, after, V_DELTA) == 1, "legacy_miss_per_pass", _token(after, "miss_names="))
	cells += _count(_delta(mid, after, "err_invalid_method=") == 1, "legacy_pass_refusal_one",
		"%s|%s" % [mid, after])
	cells += _count(_clean(before, after), "legacy_clean", "%s|%s" % [before, after])
	# A legacy answer is handed no delta at all: `GDVIRTUAL0` passes nothing, so :475's accumulation is invisible to it.
	sk.advance(0.25)
	await get_tree().process_frame
	state = _state(rig)
	cells += _count(_num(state, "lgc") == 2, "legacy_second_pass", state)
	cells += _count(_list(state, "poses")[1] == "%s>%s" % [_f(BASE_X), _f(OFFSET_B)], "legacy_still_base", state)
	# Freeing the modifier must not leave the skeleton walking a dead id: `_process_modifiers` skips `!t_obj`
	# (:1241-1244), so the pass runs and asks no one. The state is read before the free because the counter lives in
	# the script instance the free takes away.
	var last := _state(rig)
	var proc_off := int(rig["proc"])
	sk.remove_child(mod)
	mod.free()
	sk.advance(0.25)
	await get_tree().process_frame
	cells += _count(_num(last, "lgc") == 2, "legacy_before_free", last)
	cells += _count(int(rig["proc"]) == proc_off, "freed_not_asked", "%d" % proc_off)
	return cells


# ---- group 6: right words, wrong shapes ------------------------------------------------------------------------------
func _shape_cells() -> int:
	var sk := _skeleton()
	# Drain the initial rest and pose updates before watching the renamed modifier.
	await get_tree().process_frame
	var rig := _modifier(SCRIPT_UNBOUND, 0.0)
	_watch(sk, rig)
	var before := _probe()
	_attach(sk, rig)
	var mid := _probe()
	await get_tree().process_frame
	var after := _probe()
	var state := _state(rig)
	var cells := 0
	# Nothing ran: the four counters this class would move if any of its spellings had been reachable are all 0 in the
	# state string it prints, and its own decoy counter with them.
	cells += _count(_token(state, "decoys=") == "0" and _token(state, "asked=") == "", "shape_nothing_ran", state)
	# `_skeleton_changed` is there with one parameter where `GDVIRTUAL2` hands two: refused as TOO MANY, and with no
	# miss line, because the name was found.
	cells += _count(_delta(before, mid, "err_too_many=") == 1, "shape_too_many", "%s|%s" % [before, mid])
	cells += _count(_miss(before, mid, V_CHANGED) == 0, "shape_changed_not_missing", _token(mid, "miss_names="))
	# `_validate_bone_names` is renamed, so *that* one is a miss — one parenting, both kinds of refusal.
	cells += _count(_miss(before, mid, V_VALIDATE) == 1, "shape_validate_missing", _token(mid, "miss_names="))
	cells += _count(_delta(before, mid, "err_invalid_method=") >= 1, "shape_parenting_invalid",
		"%s|%s" % [before, mid])
	# The pass refuses twice over: :135 finds no `_process_modification_with_delta` at all, :139 then finds
	# `_process_modification` carrying a parameter the call does not have. Two counters in one pass, and the histogram
	# names only the first of them — which is precisely the pair of facts the legacy group reads the other way round.
	cells += _count(_miss(mid, after, V_DELTA) == 1, "shape_delta_missing", _token(after, "miss_names="))
	cells += _count(_miss(mid, after, V_LEGACY) == 0, "shape_legacy_present", _token(after, "miss_names="))
	cells += _count(_delta(mid, after, "err_too_few=") == 1, "shape_too_few", "%s|%s" % [mid, after])
	cells += _count(_delta(mid, after, "err_invalid_method=") == 1, "shape_invalid_one", "%s|%s" % [mid, after])
	# `wrongArgumentCount` answers before any reader is reached (KotlinScriptMethods.kt:2320-2329), so a wrong-arity
	# ask costs nothing but the refusal.
	cells += _count(_delta(mid, after, "arg_reads=") == 0, "shape_no_arg_read", "%s|%s" % [mid, after])
	cells += _count(_clean(mid, after), "shape_clean", "%s|%s" % [mid, after])
	# And this is the cell that separates the engine's indifference from the script's: the node emitted
	# `modification_processed` once, behaved as a modifier, and modified nothing — `skeleton_updated` stays 0 because the
	# only thing that sets POSE from here is a bone write (:903-914) that never happened, so the notification returned
	# at :381-385.
	cells += _count(int(rig["proc"]) == 1, "shape_emitted_anyway", str(int(rig["proc"])))
	cells += _count(int(rig["skel"]) == 0, "shape_never_updated", str(int(rig["skel"])))
	cells += _count(_pose(sk) == BASE_X, "shape_pose_untouched", str(_pose(sk)))
	sk.advance(0.25)
	await get_tree().process_frame
	var again := _state(rig)
	cells += _count(_token(again, "decoys=") == "0" and _token(again, "asked=") == "", "shape_second_pass_quiet", again)
	cells += _count(_miss(after, _probe(), V_DELTA) == 1, "shape_miss_grows_again", _token(again, "miss_names="))
	return cells


# ---- helpers ---------------------------------------------------------------------------------------------------------
func _pose(sk: Skeleton3D) -> float:
	return sk.get_bone_pose_position(0).x


func _state(rig: Dictionary) -> String:
	return _drop_head(str(rig["mod"].call("kotlin_state")))


func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()


func _drop_head(state: String) -> String:
	var index := state.find(" ")
	return "" if index < 0 else state.substr(index + 1)


func _last(list: Array) -> String:
	return "" if list.is_empty() else str(list[list.size() - 1])


func _num(text: String, key: String) -> int:
	return _value(text, key + "=")


func _value(text: String, key: String) -> int:
	# Whole-token match, key including the '=': "val=" must not answer a query for a longer key.
	for token in text.split(" "):
		if token.begins_with(key):
			return int(token.substr(key.length()))
	return -999


func _token(text: String, key: String) -> String:
	for token in text.split(" "):
		if token.begins_with(key):
			return token.substr(key.length())
	return ""


func _list(text: String, key: String) -> Array:
	var token := _token(text, key + "=")
	if token == "":
		return []
	return Array(token.split(";"))


func _delta(before: String, after: String, key: String) -> int:
	return _value(after, key) - _value(before, key)


# `miss_names` is `name:count` pairs sorted by name (KotlinScript.kt:819-820). The histogram, not the aggregate, is
# what attributes one refusal to one engine call site.
func _miss(before: String, after: String, name: String) -> int:
	return _miss_at(after, name) - _miss_at(before, name)


func _miss_at(state: String, name: String) -> int:
	for pair in _token(state, "miss_names=").split(","):
		if pair.begins_with(name + ":"):
			return int(pair.substr(name.length() + 1))
	return 0


func _clean(before: String, after: String) -> bool:
	for key in CLEAN:
		if _delta(before, after, key) != 0:
			return false
	return true


func _prop(mod, prop_name: String) -> Array:
	for entry in mod.get_property_list():
		if entry.name == prop_name:
			return [entry.type, entry.hint_string]
	return [TYPE_NIL, ""]


func _f(value: float) -> String:
	return str(value)


func _close(left, right: float) -> bool:
	return absf(float(left) - right) < 0.0001


# Each cell reports itself either way and contributes 1 to the group tally, so a red first run says which line of this
# file the engine disagreed with rather than only how many times.
func _count(passed: bool, label: String, detail := "") -> int:
	_check(passed, label, detail)
	return 1


func _check(passed: bool, label: String, detail := "") -> void:
	if passed:
		return
	failures += 1
	print("SKELETON_MODIFIER_FAILURE %s %s" % [label, detail])
