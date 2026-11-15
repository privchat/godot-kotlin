extends Node2D

# P5-321 — matrix 6.11 (bind/CONNECT_PERSIST 尾参) parity, run in BOTH the Kotlin project and the official C# reference
# project by parity/csharp_reference.py, which swaps res://scripts/bind_meta_store.kt -> res://scripts/BindMetaStore.cs
# and compares every BIND_META line. Every cell goes through the engine's own channels: Callable.bind /
# get_argument_count / get_bound_arguments_count / call / call_deferred / is_valid, Object.connect with a flag,
# Object.emit_signal, Object.get_signal_connection_list, and PackedScene.pack + ResourceSaver.save + load().instantiate().
# Nothing here reads a language-private ledger.
#
# Cells that must hold in BOTH languages increment `failures`:
#   (a) a fully bound one-argument Callable answers remaining arity 0, bound count 1, calls through to 42 and is valid;
#   (c) a signal connected to a bound method delivers the caller's amount FIRST and the bound tail AFTER it; the four
#       connect flags read back bit for bit; CONNECT_ONE_SHOT fires once and drops the connection; call_deferred and
#       CONNECT_DEFERRED deliver nothing in the emitting frame and the same values later; a freed receiver makes the
#       bound Callable invalid, answers arity 0, and the engine drops its connection so a later emission reaches nothing;
#   (b) a CONNECT_PERSIST connection survives pack/save/free/load/instantiate with its persist bit, its method and its
#       two bound arguments, and still fires; the connection without that bit does not come back.
# Those rules belong to the engine, not to either language: CallableCustomBind::call appends the binds after the caller's
# arguments (core/variant/callable_bind.cpp:141-150), get_argument_count subtracts them (:94-100) and
# get_bound_arguments_count adds them (:102-104); the flag values are core/object/object.h:356-359; ONE_SHOT disconnects
# after the call (core/object/object.cpp:1303-1312) and DEFERRED pushes to the MessageQueue instead (:1361-1362); a freed
# object disconnects everything aimed at it (:2419-2427) and Callable::is_valid then answers false because get_object()
# is null (core/variant/callable.cpp:150-155, :157-165); SceneState keeps only CONNECT_PERSIST connections
# (scene/resources/packed_scene.cpp:1241), stores the bind tail (:1255-1266, :1399-1404) and rebuilds Callable(node,
# method).bindv(binds) on instantiate (:747-763). The text writer omits `flags=` when it is exactly CONNECT_PERSIST
# (scene/resources/resource_format_text.cpp:1824-1827) and the reader defaults to that bit (:337) — asserted here as data.
#
# What may differ (printed as data, never asserted as a shared pass/fail): C# attaches ONE extra engine connection per
# declared [Signal] when the script instance is created — CSharpInstance::connect_event_signals builds an
# EventSignalCallable and calls owner->connect(signal_name, callable) with the default flags 0
# (modules/mono/csharp_script.cpp:1949-1963, reached from :1429 and :1459). Its call forwards to raise_event_signal
# (modules/mono/signal_awaiter_utils.cpp:178-186) which invokes the CLR backing delegate the generator emits for the
# event (ScriptSignalsGenerator.cs:289-308); get_as_text spells it "<class>::EventSignalMiddleman::<signal>" (:154-161).
# Kotlin has no CLR event to relay, so it attaches none. BIND_META_RELAY reports that count, and every connection-count
# assertion below selects by Callable equality against the callable the driver itself connected, so the relay cannot
# mask a real difference. The relay carries flags 0, so it is never written into the saved scene — BIND_META_SAVED is
# shared as it stands.
#
# The GDScript twin at the end is the engine-level anchor: a GDScript method bound completely, and a GDScript lambda
# bound with two tails and connected to the script's signal. It is the same code in both projects, so it proves the
# argument order without depending on either script language.
#
# Out of scope, recorded honestly: the Kotlin-closure face of 6.11(c) (Godot.makeCallableArgs handed out and bound on the
# GDScript side) and the interrupted-emission cases E/F stay in the Kotlin-only bind_probe — a throwing handler prints
# engine ERROR lines and C# reports an exception differently, so neither is a shared cell.

const SAVED_BAG := "user://bind_meta_bag.tscn"

var failures := 0
var holder = null
var store_res = null
var twin_hits := ""

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("BIND_META_FAIL ", detail)

# Only the connection the driver itself made, selected by Callable equality. C#'s EventSignalMiddleman relay (see the
# header) is a CallableCustom that does not override get_method(), so asking it prints an engine error
# (core/variant/callable.cpp:452-454); operator== answers false across different custom types without one (:263-286).
func _own(obj, cb: Callable) -> Array:
	var mine := []
	for connection in obj.get_signal_connection_list("kotlin_ping"):
		if connection["callable"] == cb:
			mine.append(connection)
	return mine

func twin_plain(x: int) -> int:
	return x * 2

func _ready() -> void:
	print("BIND_META_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load("res://scripts/bind_meta_store.kt")
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(store_res)
	add_child(holder)
	var state := str(holder.call("kotlin_state"))
	_check(state == "script=BindMetaStore label=bindmeta", "kotlin_state read %s" % state)
	print("BIND_META_STATE ", state)
	# Before any connect of our own: whatever is already attached is the language's own relay, reported as data.
	print("BIND_META_RELAY relay=", holder.get_signal_connection_list("kotlin_ping").size())
	_bind()
	_deliver()
	_flags()
	_one_shot()
	await _deferred()
	_freed()
	_persist()
	_twin()
	print("BIND_META_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "bind_meta_probe", failures)

# --- 6.11(a) bind every argument, then call with none: the arity, the bound count and the value (shared) ------------
func _bind() -> void:
	var plain := Callable(holder, "kotlin_plain")
	var bound := plain.bind(21)
	var answer = bound.call()
	_check(plain.get_argument_count() == 1, "plain arity=%s want=1" % str(plain.get_argument_count()))
	_check(plain.get_bound_arguments_count() == 0, "unbound callable reports %s bound" % str(plain.get_bound_arguments_count()))
	_check(bound.get_argument_count() == 0, "bound arity=%s want=0" % str(bound.get_argument_count()))
	_check(bound.get_bound_arguments_count() == 1, "bound count=%s want=1" % str(bound.get_bound_arguments_count()))
	_check(int(answer) == 42, "bound call()=%s want=42" % str(answer))
	_check(bound.is_valid(), "the bound callable is not valid")
	print("BIND_META_BIND plain_args=", plain.get_argument_count(), " bound_args=", bound.get_argument_count(),
		" bound_count=", bound.get_bound_arguments_count(), " call=", answer, " valid=", bound.is_valid())

# --- 6.11(c) the caller's argument first, the bound tail after it (shared) ------------------------------------------
func _deliver() -> void:
	holder.call("kotlin_clear")
	var tail := Callable(holder, "kotlin_on_ping").bind("tag", 7)
	_check(tail.get_argument_count() == 1, "the two-tail callable answers arity %s want=1" % str(tail.get_argument_count()))
	_check(holder.connect("kotlin_ping", tail) == OK, "connect kotlin_ping to the bound method refused")
	_check(holder.emit_signal("kotlin_ping", 5) == OK, "emit kotlin_ping(5) refused")
	var logged := str(holder.call("kotlin_log"))
	_check(logged == "5:tag:7", "the bound method received %s want=5:tag:7" % logged)
	holder.disconnect("kotlin_ping", tail)
	print("BIND_META_DELIVER log=", logged)

# --- 6.11 the four connect flags read back bit for bit (shared) ----------------------------------------------------
func _flags() -> void:
	var labels := ["plain", "deferred", "persist", "one_shot"]
	var bits := [0, Object.CONNECT_DEFERRED, Object.CONNECT_PERSIST, Object.CONNECT_ONE_SHOT]
	var read := []
	for index in range(4):
		var cb := Callable(holder, "kotlin_on_ping").bind(labels[index], index)
		_check(holder.connect("kotlin_ping", cb, bits[index]) == OK, "connect with flags=%s refused" % str(bits[index]))
		var conns := _own(holder, cb)
		var seen := -1
		if conns.size() == 1:
			seen = int(conns[0]["flags"])
		else:
			_check(false, "the flags cell holds %s own connections, want 1" % str(conns.size()))
		read.append(seen)
		holder.disconnect("kotlin_ping", cb)
	for index in range(4):
		_check(read[index] == bits[index], "%s read back %s want %s" % [labels[index], str(read[index]), str(bits[index])])
	print("BIND_META_FLAGS plain=", read[0], " deferred=", read[1], " persist=", read[2], " one_shot=", read[3])

# --- 6.11 CONNECT_ONE_SHOT fires once and the engine drops the connection (shared) ---------------------------------
func _one_shot() -> void:
	holder.call("kotlin_clear")
	var once := Callable(holder, "kotlin_on_ping").bind("once", 1)
	_check(holder.connect("kotlin_ping", once, Object.CONNECT_ONE_SHOT) == OK, "one-shot connect refused")
	holder.emit_signal("kotlin_ping", 3)
	holder.emit_signal("kotlin_ping", 4)
	var logged := str(holder.call("kotlin_log"))
	var left := _own(holder, once).size()
	_check(logged == "3:once:1", "one-shot delivered %s want=3:once:1" % logged)
	_check(left == 0, "one-shot left %s own connections, want 0" % str(left))
	print("BIND_META_ONE_SHOT log=", logged, " left=", left)

# --- 6.11(c) deferred: nothing in the emitting frame, the same values later (shared) -------------------------------
func _deferred() -> void:
	holder.call("kotlin_clear")
	Callable(holder, "kotlin_on_ping").bind("later", 9).call_deferred(1)
	var call_now := str(holder.call("kotlin_log"))
	var deferred := Callable(holder, "kotlin_on_ping").bind("def", 8)
	_check(holder.connect("kotlin_ping", deferred, Object.CONNECT_DEFERRED) == OK, "deferred connect refused")
	holder.emit_signal("kotlin_ping", 2)
	var signal_now := str(holder.call("kotlin_log"))
	# The queue flush follows the process_frame emission (scene/main/scene_tree.cpp:714 then :716), so the driver waits
	# two frame boundaries rather than assuming which side of the flush the coroutine resume lands on.
	await get_tree().process_frame
	await get_tree().process_frame
	var after := str(holder.call("kotlin_log"))
	holder.disconnect("kotlin_ping", deferred)
	_check(call_now == "", "call_deferred ran in the emitting frame: %s" % call_now)
	_check(signal_now == "", "a CONNECT_DEFERRED signal ran in the emitting frame: %s" % signal_now)
	_check(after == "1:later:9|2:def:8", "the deferred calls delivered %s want=1:later:9|2:def:8" % after)
	print("BIND_META_DEFERRED call_now=", call_now, " signal_now=", signal_now, " after=", after)

# --- 6.11(c) the receiver dies: the bound callable goes invalid and the connection goes with it (shared) ------------
func _freed() -> void:
	holder.call("kotlin_clear")
	var victim = Node2D.new()
	victim.name = "Victim"
	victim.set_script(store_res)
	add_child(victim)
	var doomed := Callable(victim, "kotlin_on_ping").bind("gone", 1)
	_check(doomed.is_valid(), "the bound callable is not valid before the receiver is freed")
	_check(holder.connect("kotlin_ping", doomed) == OK, "connect to the doomed receiver refused")
	var victim_id := victim.get_instance_id()
	remove_child(victim)
	victim.free()
	_check(not is_instance_id_valid(victim_id), "the victim survived free()")
	var left := 0
	for connection in holder.get_signal_connection_list("kotlin_ping"):
		if connection["callable"] == doomed:
			left += 1
	holder.emit_signal("kotlin_ping", 6)
	var logged := str(holder.call("kotlin_log"))
	_check(not doomed.is_valid(), "a bound callable on a freed receiver still answers is_valid()")
	_check(doomed.get_argument_count() == 0, "the dead callable answers arity %s want=0" % str(doomed.get_argument_count()))
	_check(left == 0, "the connection to the freed receiver survived it (%s)" % str(left))
	_check(logged == "", "the emission reached a body after the receiver died: %s" % logged)
	print("BIND_META_FREED valid=", doomed.is_valid(), " args=", doomed.get_argument_count(), " left=", left, " log=", logged)

# --- 6.11(b) CONNECT_PERSIST through pack/save/free/load/instantiate, the bound tail included (shared) --------------
func _persist() -> void:
	var bag := Node2D.new()
	bag.name = "Bag"
	bag.set_script(store_res)
	add_child(bag)
	var helper := Node2D.new()
	helper.name = "Helper"
	helper.set_script(store_res)
	bag.add_child(helper)
	helper.owner = bag
	bag.set("label", "saved")
	var saved := Callable(bag, "kotlin_on_ping").bind("saved", 3)
	var loose := Callable(helper, "kotlin_on_ping").bind("loose", 4)
	_check(bag.connect("kotlin_ping", saved, Object.CONNECT_PERSIST) == OK, "the persist connect refused")
	_check(bag.connect("kotlin_ping", loose) == OK, "the non-persist connect refused")
	bag.emit_signal("kotlin_ping", 2)
	_check(str(bag.call("kotlin_log")) == "2:saved:3", "the pre-save persist emission missed the bag")
	_check(str(helper.call("kotlin_log")) == "2:loose:4", "the pre-save non-persist emission missed the helper")

	var packed := PackedScene.new()
	var pack_error := packed.pack(bag)
	_check(pack_error == OK, "PackedScene.pack() failed: %s" % error_string(pack_error))
	_check(ResourceSaver.save(packed, SAVED_BAG) == OK, "ResourceSaver.save() failed")
	var text := ""
	var file = FileAccess.open(SAVED_BAG, FileAccess.READ)
	if file != null:
		text = file.get_as_text()
		file.close()
	var bag_id := bag.get_instance_id()
	var helper_id := helper.get_instance_id()
	var conn_count := text.count("signal=\"kotlin_ping\"")
	var bind_count := text.count("binds=")
	var flags_attr := text.contains(" flags=")
	_check(text.contains("method=\"kotlin_on_ping\""), "the saved scene does not name the bound method")
	_check(conn_count == 1, "the saved scene carries %s kotlin_ping connections, want only the persist one" % str(conn_count))
	_check(bind_count == 1, "the saved scene carries %s bind tails, want 1" % str(bind_count))
	_check(text.contains("\"saved\""), "the saved scene lost the bound string tail")
	_check(not flags_attr, "the writer emitted a flags= attribute for a plain CONNECT_PERSIST connection")
	_check(not text.contains(str(bag_id)), "the saved scene carries a live node id")
	print("BIND_META_SAVED conns=", conn_count, " binds=", bind_count, " flags_attr=", flags_attr)

	# Destroy the whole original scene. The PackedScene holds the packed state, so it has to be dropped first or the
	# "destroyed" ids survive for the wrong reason.
	packed = null
	bag.free()
	_check(not is_instance_id_valid(bag_id), "the bag survived free()")
	_check(not is_instance_id_valid(helper_id), "the helper survived the bag being freed")
	var scene = load(SAVED_BAG)
	_check(scene != null, "the saved scene would not load back")
	if scene == null:
		return
	var reopened = scene.instantiate()
	add_child(reopened)
	var want := Callable(reopened, "kotlin_on_ping").bind("saved", 3)
	var conns := _own(reopened, want)
	_check(conns.size() == 1, "the reopened scene has %s own connections, want the one persist one" % str(conns.size()))
	var flags := -1
	var method := "?"
	var bound_count := -1
	var targets_root := false
	if conns.size() == 1:
		flags = int(conns[0]["flags"])
		method = str(conns[0]["callable"].get_method())
		bound_count = conns[0]["callable"].get_bound_arguments_count()
		targets_root = conns[0]["callable"].get_object() == reopened
	_check(flags & Object.CONNECT_PERSIST != 0, "the surviving connection lost its persist bit: %s" % str(flags))
	_check(method == "kotlin_on_ping", "the surviving connection calls %s" % method)
	_check(bound_count == 2, "the surviving connection kept %s bound arguments, want 2" % str(bound_count))
	_check(targets_root, "the surviving connection does not target the reopened root")
	_check(reopened.is_connected("kotlin_ping", want),
		"is_connected does not recognise the persisted bound callable")
	_check(not reopened.is_connected("kotlin_ping", Callable(reopened.get_node("Helper"), "kotlin_on_ping").bind("loose", 4)),
		"the non-persist connection came back too")
	reopened.emit_signal("kotlin_ping", 5)
	var after := str(reopened.call("kotlin_log"))
	var helper_after := str(reopened.get_node("Helper").call("kotlin_log"))
	_check(after == "5:saved:3", "emitting after the reopen delivered %s want=5:saved:3" % after)
	_check(helper_after == "", "the non-persist handler ran after the reopen: %s" % helper_after)
	print("BIND_META_PERSIST conns=", conns.size(), " flags=", flags, " method=", method, " bound=", bound_count,
		" after=", after, " helper=", helper_after)
	reopened.free()

# --- the engine-level anchor: a GDScript method and a GDScript lambda, the same code in both projects ---------------
func _twin() -> void:
	var plain := Callable(self, "twin_plain")
	var answer = plain.bind(21).call()
	_check(plain.get_argument_count() == 1, "the GDScript twin answers arity %s want=1" % str(plain.get_argument_count()))
	_check(int(answer) == 42, "the GDScript twin bound call()=%s want=42" % str(answer))
	twin_hits = ""
	var lambda := func(amount, tag, weight): twin_hits = "%s:%s:%s" % [str(amount), str(tag), str(weight)]
	var bound := lambda.bind("twin", 7)
	_check(holder.connect("kotlin_ping", bound) == OK, "connect kotlin_ping to the bound GDScript lambda refused")
	holder.emit_signal("kotlin_ping", 5)
	holder.disconnect("kotlin_ping", bound)
	_check(twin_hits == "5:twin:7", "the bound GDScript lambda received %s want=5:twin:7" % twin_hits)
	print("BIND_META_TWIN plain_args=", plain.get_argument_count(), " plain=", answer, " lambda=", twin_hits)