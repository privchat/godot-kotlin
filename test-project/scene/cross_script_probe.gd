extends Node2D

# P5-323 — matrix 2.11 (cross-script calls) parity, run in BOTH the Kotlin project and the official C# reference
# project by parity/csharp_reference.py, which swaps res://scripts/cross_actor.kt -> res://scripts/CrossActor.cs,
# cross_target.kt -> CrossTarget.cs and cross_heir.kt -> CrossHeir.cs, then compares every CROSS_SCRIPT line.
# The channel is the engine's own node tree: Object.call reaches the caller script, the caller borrows a typed
# sibling script and calls it directly, and Object.get reads the exported property the cross-script write changed.
# Nothing here reads a language-private ledger. The GDScript twins below carry the same `as TwinTarget` /
# `get_node_or_null` shapes so the engine's own parser anchors what a native scripting language answers.
#
# Kotlin borrows the live scriptUser from the instance table. C# resolves its tied managed instance.
# Both must see the same object by base, leaf, path and child, and reject unrelated types.
# The throwing getters normalize only their respective type exceptions to "wrong-type".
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

func _hard() -> void:
	var wrong := str(actor.call("kotlin_hard_cast", "Ally"))
	var exact := str(actor.call("kotlin_hard_cast", "Foe"))
	var derived := str(actor.call("kotlin_hard_cast", "Heir"))
	_check(wrong == "wrong-type" and exact == "ok" and derived == "ok", "throwing typed getter")
	print("CROSS_SCRIPT_HARD answer=", wrong, " exact=", exact, " derived=", derived)

func _heir() -> void:
	var identity := str(actor.call("kotlin_heir_cast"))
	_check(identity == "base=true leaf=true same=true refused=true", "typed lookup: " + identity)
	print("CROSS_SCRIPT_HEIR ", identity)
	var heir: Node = actor.get_node("Heir")
	var attack := str(actor.call("kotlin_find_target", "Heir"))
	_check(attack == "target attacks for 15" and heir.call("kotlin_hits") == 1, "base call missed leaf state")
	heir.set_script(actor_res)
	var swapped := str(actor.call("kotlin_typed_get", "Heir"))
	heir.set_script(heir_res)
	var rebound := str(actor.call("kotlin_heir_cast"))
	_check(swapped == "null" and rebound == identity and heir.call("kotlin_hits") == 0, "stale script after swap")
	heir.free()
	var freed := str(actor.call("kotlin_typed_get", "Heir"))
	_check(freed == "null", "freed leaf resolved")
	print("CROSS_SCRIPT_SWAP attack=", attack, " swapped=", swapped, " rebound=", rebound == identity, " freed=", freed)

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