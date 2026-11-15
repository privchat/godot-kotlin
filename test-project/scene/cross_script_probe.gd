extends Node2D

# P5-323 — matrix 2.11 (cross-script calls) parity, run in BOTH the Kotlin project and the official C# reference
# project by parity/csharp_reference.py, which swaps res://scripts/cross_actor.kt -> res://scripts/CrossActor.cs,
# cross_target.kt -> CrossTarget.cs and cross_heir.kt -> CrossHeir.cs, then compares every CROSS_SCRIPT line.
# The channel is the engine's own node tree: Object.call reaches the caller script, the caller borrows a typed
# sibling script and calls it directly, and Object.get reads the exported property the cross-script write changed.
# Nothing here reads a language-private ledger. The GDScript twins below carry the same `as TwinTarget` /
# `get_node_or_null` shapes so the engine's own parser anchors what a native scripting language answers.
#
# The two languages reach the same answers by different routes. C# hands back the script class's OWN managed object:
# InteropUtils.UnmanagedGetManaged asks for the CSharpInstance's tied handle first
# (GodotSharp/Core/NativeInterop/InteropUtils.cs:22-26), and that object was created as the script's CLR type
# (Bridge/ScriptManagerBridge.cs:145/:158/:160, from CSharpInstance::_internal_new_managed,
# modules/mono/csharp_script.cpp:1879-1900), so `as CrossTarget` is ordinary CLR type identity. Kotlin has no managed
# wrapper per node: the generated cast guards liveness (NodeAccess.kt:30) then compares the per-instance HOLDER type
# (`KotlinScriptType.instanceState(instanceId) as? holder`, script-tables.gradle.kts:7824-7828, KotlinScript.kt:742).
# The soft getters match too: `GetNodeOrNull<T>` = `GetNodeOrNull(path) as T` (NodeExtensions.cs:80-83) and
# `GetChildOrNull<T>` = a bounds-checked `GetChild(idx) as T` (:126-130) against Kotlin's getNodeOrNull /
# getNode2DOrNull (Node.kt:146-155), which resolve through Node.get_node_or_null (NodeAccess.kt:419-425, silent on a
# missing path) and filter the native class with an object cast (:412-416).
#
# Cells that must hold in BOTH languages increment `failures`: a typed child borrow calls the sibling's body, a child
# with no script is refused, a path lookup calls the target and refuses a missing path / a scriptless node / a native
# Node / a node carrying a DIFFERENT script class, the native Node2D filter accepts self and a parent path and refuses
# a plain Node and a missing path, a cross-script write is visible through Object.get and the hit counter proves the
# calls ran on the live instance, two borrows of one node are the same instance, the self node borrows as its own
# class and not as the sibling's, the typed getter answers ok/null/null, a freed target stops resolving, and the
# GDScript twin answers the same contract.
#
# Two faces are language differences, printed as data and never asserted as a shared pass/fail:
#   1. CROSS_SCRIPT_HARD — C# also spells a THROWING typed getter, `GetNode<T>` = `(T)(object)GetNode(path)`
#      (NodeExtensions.cs:45-48, InvalidCastException documented at :38-40), so a node carrying a different script
#      class raises InvalidCastException there. Kotlin generates only the null-returning `as<Class>(): <Class>?`
#      (script-tables.gradle.kts:7825) and has no throwing generic node getter, so the same question answers null.
#   2. CROSS_SCRIPT_HEIR — C#'s `as CrossTarget` succeeds on a CrossHeir node because CLR identity includes base
#      types. Kotlin's cast compares the holder type, and a CrossHeir node's state is a `crossheir` holder, so
#      `asCrossTarget()` answers null while `asCrossHeir()` answers the instance — even though the holder's `user`
#      IS a CrossTarget by Kotlin inheritance. Making that cast inheritance-aware is its own slice: it changes every
#      emitted table, so it needs byte-identical reruns and its own negatives.
#
# Out of scope this round: the captured-borrow-after-free ownership face and the wrong-argument-type refusal stay with
# the Kotlin-only typed_node / boundary evidence; script inheritance CHAINS (method/property/signal merging) are
# chain_probe's cell, not this one.

class TwinTarget:
	extends Node2D
	var power := 10
	var tag := "none"

	func _ready() -> void:
		power = 15

	func attack() -> String:
		return "target attacks for %d" % power

class TwinActor:
	extends Node2D

	func attack_child() -> String:
		var target := get_child(1) as TwinTarget
		return target.attack() if target != null else "missing"

	func find_target(path: String) -> String:
		var target := get_node_or_null(path) as TwinTarget
		return target.attack() if target != null else "missing"

var failures := 0
var actor = null
var foe = null
var actor_res = null
var target_res = null
var heir_res = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("CROSS_SCRIPT_FAIL ", detail)

func _ready() -> void:
	print("CROSS_SCRIPT_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	actor_res = load("res://scripts/cross_actor.kt")
	target_res = load("res://scripts/cross_target.kt")
	heir_res = load("res://scripts/cross_heir.kt")
	_check(actor_res != null and target_res != null and heir_res != null, "a cross-script resource did not load")
	actor = Node2D.new()
	actor.name = "Actor"
	var visual := Node2D.new()
	visual.name = "视觉"
	foe = Node2D.new()
	foe.name = "Foe"
	foe.set_script(target_res)
	var plain := Node.new()
	plain.name = "Plain"
	var ally := Node2D.new()
	ally.name = "Ally"
	ally.set_script(actor_res)
	var heir := Node2D.new()
	heir.name = "Heir"
	heir.set_script(heir_res)
	actor.add_child(visual)
	actor.add_child(foe)
	actor.add_child(plain)
	actor.add_child(ally)
	actor.add_child(heir)
	actor.set_script(actor_res)
	add_child(actor)
	_child()
	_path()
	_native()
	_buff()
	_identity()
	_self()
	_typed()
	_hard()
	_heir()
	_freed()
	_twin()
	_plain()
	print("CROSS_SCRIPT_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "cross_script_probe", failures)

# --- 2.11 a typed child borrow calls the sibling script's body, and a scriptless child is refused (shared) --------
func _child() -> void:
	var attack := str(actor.call("kotlin_attack_child"))
	var wrong: bool = actor.call("kotlin_wrong_child_type")
	_check(attack == "target attacks for 15",
		"the typed child borrow answered '%s' want='target attacks for 15'" % attack)
	_check(wrong, "the wrong-script child was not refused")
	print("CROSS_SCRIPT_CHILD attack=", attack, " wrong=", wrong)

# --- 2.11 a path lookup borrows and calls, and four wrong targets are refused (shared) ---------------------------
func _path() -> void:
	var found := str(actor.call("kotlin_find_target", "Foe"))
	var unknown := str(actor.call("kotlin_find_target", "Unknown"))
	var visual := str(actor.call("kotlin_find_target", "视觉"))
	var plain := str(actor.call("kotlin_find_target", "Plain"))
	var ally := str(actor.call("kotlin_find_target", "Ally"))
	_check(found == "target attacks for 15", "the path borrow answered '%s'" % found)
	_check(unknown == "missing", "a missing path answered '%s' want=missing" % unknown)
	_check(visual == "missing", "a scriptless node answered '%s' want=missing" % visual)
	_check(plain == "missing", "a native Node answered '%s' want=missing" % plain)
	_check(ally == "missing", "a node carrying a different script class answered '%s' want=missing" % ally)
	print("CROSS_SCRIPT_PATH foe=", found, " unknown=", unknown, " visual=", visual, " plain=", plain, " ally=", ally)

# --- 2.11 the native-class filter: self and a parent path pass, a plain Node and a missing path do not (shared) ---
func _native() -> void:
	var me: bool = actor.call("kotlin_has_2d_path", ".")
	var parent: bool = actor.call("kotlin_has_2d_path", "Foe/..")
	var plain: bool = actor.call("kotlin_has_2d_path", "Plain")
	var unknown: bool = actor.call("kotlin_has_2d_path", "Unknown")
	_check(me, "the self path did not resolve as a Node2D")
	_check(parent, "the parent path did not resolve as a Node2D")
	_check(not plain, "a native Node passed the Node2D filter")
	_check(not unknown, "a missing path passed the Node2D filter")
	print("CROSS_SCRIPT_NATIVE self=", me, " parent=", parent, " plain=", plain, " unknown=", unknown)

# --- 2.11 a cross-script write reaches the engine property, and the hits prove the live instance ran (shared) -----
func _buff() -> void:
	var buff := str(actor.call("kotlin_buff", 5))
	var engine := int(foe.get("power"))
	_check(buff == "power=20 attack=target attacks for 20 hits=3",
		"the cross-script buff answered '%s' want='power=20 attack=target attacks for 20 hits=3'" % buff)
	_check(engine == 20, "the cross-script write did not reach the engine property: %s want=20" % str(engine))
	print("CROSS_SCRIPT_BUFF ", buff, " engine=", engine)

# --- 2.11 two borrows of one node are the same instance, not two copies (shared) ---------------------------------
func _identity() -> void:
	var identity := str(actor.call("kotlin_identity"))
	_check(identity == "same=true tag=borrowed",
		"two borrows of one node answered '%s' want='same=true tag=borrowed'" % identity)
	print("CROSS_SCRIPT_IDENTITY ", identity)

# --- 2.11 the self node borrows as its own class and not as the sibling's (shared) -------------------------------
func _self() -> void:
	var answer := str(actor.call("kotlin_self"))
	_check(answer == "actor=true target=false", "the self borrow answered '%s'" % answer)
	print("CROSS_SCRIPT_SELF ", answer)

# --- 2.11 the typed getter over a matching, a wrong-script and a scriptless node (shared) ------------------------
func _typed() -> void:
	var foe_get := str(actor.call("kotlin_typed_get", "Foe"))
	var ally_get := str(actor.call("kotlin_typed_get", "Ally"))
	var visual_get := str(actor.call("kotlin_typed_get", "视觉"))
	_check(foe_get == "ok", "the matching node answered '%s' want=ok" % foe_get)
	_check(ally_get == "null", "the wrong-script node answered '%s' want=null" % ally_get)
	_check(visual_get == "null", "the scriptless node answered '%s' want=null" % visual_get)
	print("CROSS_SCRIPT_TYPED foe=", foe_get, " ally=", ally_get, " visual=", visual_get)

# --- 2.11 the throwing getter: C# raises InvalidCastException, Kotlin has only the null-returning cast (data) ----
func _hard() -> void:
	print("CROSS_SCRIPT_HARD answer=", str(actor.call("kotlin_hard_cast", "Ally")))

# --- 2.11 inheritance: C# `as Base` succeeds on a subclass, Kotlin's holder comparison is exact-type (data) ------
func _heir() -> void:
	print("CROSS_SCRIPT_HEIR ", str(actor.call("kotlin_heir_cast")))

# --- 2.11 a freed target stops resolving through both the borrow and the native filter (shared) -----------------
func _freed() -> void:
	foe.free()
	var answer := str(actor.call("kotlin_find_target", "Foe"))
	var path: bool = actor.call("kotlin_has_2d_path", "Foe")
	_check(answer == "missing", "a freed target still answered '%s' want=missing" % answer)
	_check(not path, "a freed target still resolves as a Node2D path")
	print("CROSS_SCRIPT_FREED foe=", answer, " path=", path)

# --- the engine-level anchor: GDScript's own `as` / get_node_or_null answer the same contract (shared) -----------
func _twin() -> void:
	var twin := TwinActor.new()
	twin.name = "TwinActor"
	var t_visual := Node2D.new()
	t_visual.name = "TVisual"
	var t_foe := TwinTarget.new()
	t_foe.name = "TFoe"
	var t_plain := Node.new()
	t_plain.name = "TPlain"
	twin.add_child(t_visual)
	twin.add_child(t_foe)
	twin.add_child(t_plain)
	add_child(twin)
	var attack := twin.attack_child()
	var found := twin.find_target("TFoe")
	var unknown := twin.find_target("TUnknown")
	var visual := twin.find_target("TVisual")
	var plain := twin.find_target("TPlain")
	var me := twin.get_node_or_null(".") as TwinActor
	var wrong := twin.get_node_or_null(".") as TwinTarget
	var first := twin.get_node_or_null("TFoe") as TwinTarget
	var second := twin.get_node_or_null("TFoe") as TwinTarget
	first.tag = "borrowed"
	_check(attack == "target attacks for 15", "the GDScript twin's child borrow answered '%s'" % attack)
	_check(found == attack, "the GDScript twin's path borrow answered '%s'" % found)
	_check(unknown == "missing" and visual == "missing" and plain == "missing",
		"the GDScript twin refused %s/%s/%s want=missing" % [unknown, visual, plain])
	_check(me != null and wrong == null, "the GDScript twin's self cast answered self=%s wrong=%s" %
		[str(me != null), str(wrong == null)])
	_check(first == second and second.tag == "borrowed",
		"the GDScript twin's two borrows answered same=%s tag=%s" % [str(first == second), second.tag])
	print("CROSS_SCRIPT_TWIN attack=", attack, " unknown=", unknown, " visual=", visual, " plain=", plain,
		" self=", me != null, " wrong=", wrong == null, " same=", first == second, " tag=", second.tag,
		" power=", t_foe.power)

# --- the fixed-arity method the negative control leaves alone (shared) -------------------------------------------
func _plain() -> void:
	var plain := Callable(actor, "kotlin_plain")
	var answer = plain.call(3)
	_check(plain.get_argument_count() == 1, "kotlin_plain answers arity %s want=1" % str(plain.get_argument_count()))
	_check(int(answer) == 6, "kotlin_plain(3)=%s want=6" % str(answer))
	print("CROSS_SCRIPT_PLAIN args=", plain.get_argument_count(), " call=", answer)