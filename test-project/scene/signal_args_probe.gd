extends Node

# A3/#43 second half acceptance: a connected Kotlin closure that reads an emission of any arity.
#
# The emitting side (scene/signal_probe.gd) could check itself because a `@Signal` declaration exists to reference.
# A connection has nothing to reference — it names a signal with a string, and the signals worth connecting to are
# the ones GDScript or the engine declared: `Timer.timeout()` has no arguments, `Area2D.body_entered(Node)` has one
# object. `Object::emit_signalp` forwards the emitter's array untouched (core/object/object.cpp:1256-1340), so the
# only place an argument can be checked on this side is the getter the handler asks for.
#
# Each case therefore asks three questions in order:
#  * did the **handler** run, and did each argument arrive with the kind and value the emitter passed?
#  * does the value still read back **after** the emission returned — the snapshot rule, which is what makes a
#    stored argument safe rather than a pointer into the emitter's frame;
#  * what does the **ledger** say, for the cases that answer nothing to GDScript: an unreadable ARRAY argument, a
#    getter asked for the wrong shape, an emission of the wrong arity at a legacy closure.
#
# The legacy `(Long) -> Unit` connection is measured here too, next to the typed ones, because its gate — one engine
# INT or a counted refusal — is what `closure_probe` case G1 has always asserted. A two-argument emission at such a
# connection reaches it with the first argument only; that is the old channel's documented shape, not a new rule.
#
# #45 adds the four faces that were only nameable before: containers, dictionaries, `Callable` arguments, and the
# signals the **engine** declared rather than GDScript. Each of them has a case whose only evidence is the ledger,
# because a walk that refused (a nested array, an element whose node was freed) answers nothing to GDScript either —
# `container_fail` and `obj_gone` say what broke, `sig_arg_refused` and `boundary_sites` say what the handler asked
# for, and the two sets have to stay distinguishable.

const ARGS_PATH := "res://scripts/signal_args_store.kt"

signal gd_bare
signal gd_pair
signal gd_mixed
signal gd_one
signal gd_objects
signal gd_tricky
signal gd_legacy
signal gd_empty_legacy
signal gd_deferred
signal gd_lists
signal gd_maps
signal gd_node_list
signal gd_node_map
signal gd_callables
signal gd_deep
signal gd_gone
signal gd_round

var failures := 0
var store = null
var handles := []

var noted := []
var pings := 0
var taken := []
var taken_array := []
var got_callable := false

func gd_note(one, two, three) -> void:
	noted = [one, two, three]

func gd_ping() -> void:
	pings += 1

# Called *by* a Kotlin handler through a `Callable` argument: what the handler passed has to arrive as an engine
# container, which is the only path that writes an ARRAY/DICTIONARY Variant out of this binding's snapshot.
func gd_take_container(array, dict) -> void:
	taken = [array, dict]

func gd_take_callable(other) -> void:
	got_callable = true

func gd_take_array(array) -> void:
	taken_array = array

func _ready() -> void:
	print("ARGS_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var args_script = ResourceLoader.load(ARGS_PATH)
	_check(args_script != null, "A", "the driver script did not load")
	if args_script == null:
		_finish()
		return

	store = Node.new()
	store.set_script(args_script)
	add_child(store)
	var base: String = _probe()
	print("ARGS_BASE=", base)
	_check(_value(base, "sig_reads=") == 0.0, "A", "arguments were read before the test started: %s" % base)
	_check(_value(base, "sig_arg_refused=") == 0.0, "A", "a getter refused before the test started: %s" % base)
	_check(_value(base, "conn_open=") == 0.0, "A", "a connection was already open: %s" % base)
	_check(_value(base, "boundary=") == 0.0, "A", "a boundary fault happened before the test started: %s" % base)

	# B: zero arguments. The old channel could not deliver this at all — an emission with nothing to carry used to
	# be refused as a missing INT argument, so a timer or a mouse-enter signal never reached a Kotlin closure.
	var bare: String = store.call("kotlin_listen", self, "gd_bare")
	handles.append(_id(bare))
	_check(bare.contains("connected=true"), "B", "the closure did not connect: %s" % bare)
	var reads_b0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_bare")
	var recall_b: String = store.call("kotlin_recall")
	print("ARGS_BARE=", recall_b)
	_check(recall_b.contains("hits=1"), "B", "a zero-argument emission did not reach the closure: %s" % recall_b)
	_check(recall_b.contains("size=0"), "B", "the closure saw %s arguments, expected none" % recall_b)
	_check(_value(_probe(), "sig_reads=") == reads_b0, "B", "an empty emission read something")

	# C: two arguments of different types, and the snapshot outliving the emission.
	var pair: String = store.call("kotlin_listen", self, "gd_pair")
	handles.append(_id(pair))
	var reads_c0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_pair", 20, "seven")
	var recall_c: String = store.call("kotlin_recall")
	print("ARGS_PAIR=", recall_c)
	_check(recall_c.contains("size=2"), "C", "the closure saw %s" % recall_c)
	_check(recall_c.contains("kinds=INT|STRING"), "C", "the kinds arrived as %s" % recall_c)
	_check(recall_c.contains("values=20|seven"), "C", "the values arrived as %s" % recall_c)
	_check(_value(_probe(), "sig_reads=") == reads_c0 + 2.0, "C", "two arguments should be two reads: %s" % _probe())
	_check(store.call("kotlin_recall") == recall_c, "C", "the snapshot did not outlive the emitting frame")

	# D: four arguments, four Variant types, in emission order.
	var mixed: String = store.call("kotlin_listen", self, "gd_mixed")
	handles.append(_id(mixed))
	var reads_d0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_mixed", 7, true, 0.25, "aoe")
	var recall_d: String = store.call("kotlin_recall")
	print("ARGS_MIXED=", recall_d)
	_check(recall_d.contains("kinds=INT|BOOL|FLOAT|STRING"), "D", "the kinds arrived as %s" % recall_d)
	_check(recall_d.contains("values=7|true|0.25|aoe"), "D", "the values arrived as %s" % recall_d)
	_check(_value(_probe(), "sig_reads=") == reads_d0 + 4.0, "D", "four arguments should be four reads: %s" % _probe())

	# D2: an INT read as a Double — the widening §0.4 第 7 条 already allows at a method parameter.
	var one: String = store.call("kotlin_listen_widened", self, "gd_one")
	handles.append(_id(one))
	emit_signal("gd_one", 3)
	_check(store.call("kotlin_detail").contains("widened=3.0"), "D2",
		"an INT emission did not widen: %s" % store.call("kotlin_detail"))

	# E: object arguments. They cross as instance ids, so the handler's wrappers have to name the same objects the
	# emitter passed, and the reference count has to be the engine's own answer at that moment.
	var target = Node2D.new()
	add_child(target)
	var resource = LabelSettings.new()
	var target_id := int(target.get_instance_id())
	var resource_id := int(resource.get_instance_id())
	var count_before := int(resource.get_reference_count())
	var objects: String = store.call("kotlin_listen_objects", self, "gd_objects")
	handles.append(_id(objects))
	var reads_e0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_objects", target, resource)
	var detail_e: String = store.call("kotlin_detail")
	var count_after := int(resource.get_reference_count())
	print("ARGS_OBJECTS=", detail_e, " before=", count_before, " after=", count_after)
	_check(detail_e.contains("object_ids=%d,%d" % [target_id, resource_id]), "E",
		"the handler wrapped different objects: %s" % detail_e)
	_check(count_after == count_before, "E",
		"the emission changed the reference count from %d to %d" % [count_before, count_after])
	_check(_value(_probe(), "sig_reads=") == reads_e0 + 2.0, "E", "two object arguments should be two reads")

	# F: an argument the handler asks for in the wrong shape. Since #45 the ARRAY *itself* is readable — the walk
	# succeeds, so it counts as a read — but `long()` on it still refuses, and the fault has to land in the ledger,
	# not in the process.
	var tricky: String = store.call("kotlin_listen_refuse", self, "gd_tricky")
	handles.append(_id(tricky))
	var reads_f0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_tricky", [1, 2, 3])
	var after_f: String = _probe()
	print("ARGS_TRICKY=", after_f)
	_check(store.call("kotlin_recall").contains("kinds=ARRAY"), "F",
		"an unreadable argument was not named: %s" % store.call("kotlin_recall"))
	_check(_value(after_f, "sig_arg_refused=") == 1.0, "F", "the wrong-shape read was not counted: %s" % after_f)
	_check(_value(after_f, "sig_reads=") == reads_f0 + 1.0, "F",
		"a readable ARRAY argument should count as one read: %s" % after_f)
	_check(_value(after_f, "container_fail=") == 0.0, "F", "a readable array should not fail the walk: %s" % after_f)
	_check(_value(after_f, "boundary=") == 1.0, "F", "the refusal did not reach the boundary: %s" % after_f)
	_check(_field(after_f, "boundary_sites=").contains("Callable.gd_tricky:1"), "F",
		"the refusal was not attributed to the signal: %s" % _field(after_f, "boundary_sites="))
	_check(int(store.call("kotlin_state").length()) > 0, "F", "the instance stopped answering after the refusal")

	# G: the legacy closure, both ways. An emission with no arguments must still be refused in front of the handler,
	# and a two-argument emission must still deliver its first one.
	var empty_legacy: String = store.call("kotlin_listen_legacy", self, "gd_empty_legacy")
	handles.append(_id(empty_legacy))
	emit_signal("gd_empty_legacy")
	var after_g1: String = _probe()
	_check(_value(after_g1, "conn_bad_arg=") == 1.0, "G",
		"a zero-argument emission at a legacy closure was not refused: %s" % after_g1)
	_check(store.call("kotlin_detail").contains("legacy_hits=0"), "G", "the legacy handler ran on a refused emission")
	var legacy: String = store.call("kotlin_listen_legacy", self, "gd_legacy")
	handles.append(_id(legacy))
	emit_signal("gd_legacy", 12, "ignored")
	_check(store.call("kotlin_detail").contains("legacy_hits=1"), "G", "the legacy handler did not run")
	_check(store.call("kotlin_detail").contains("legacy_total=12"), "G",
		"the legacy handler did not get the first argument: %s" % store.call("kotlin_detail"))

	# H: calling a GDScript callable with more than one argument, and with none.
	var note_callable: Callable = Callable(self, "gd_note")
	var fired: String = store.call("kotlin_fire", note_callable, 3)
	print("ARGS_FIRE=", fired, " noted=", noted)
	_check(fired.contains("ok=true"), "H", "the three-argument call failed: %s" % fired)
	_check(noted == [1, "two", true], "H", "GDScript received %s, expected [1, two, true]" % str(noted))
	var ping_callable: Callable = Callable(self, "gd_ping")
	var fired0: String = store.call("kotlin_fire", ping_callable, 0)
	_check(fired0.contains("ok=true"), "H", "the zero-argument call failed: %s" % fired0)
	_check(pings == 1, "H", "a zero-argument call did not reach GDScript: pings=%d" % pings)

	# I: a handout called with anything — nothing, then two arguments, then the same handout as a signal listener.
	var given: Callable = store.call("kotlin_give")
	given.call()
	_check(store.call("kotlin_detail").contains("given_size=0"), "I",
		"a handout called with no arguments read: %s" % store.call("kotlin_detail"))
	given.call(3, "x")
	_check(store.call("kotlin_detail").contains("given_values=3|x"), "I",
		"a handout called with two arguments read: %s" % store.call("kotlin_detail"))
	connect("gd_pair", given)
	var reads_i0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_pair", 5, "hand")
	var detail_i: String = store.call("kotlin_detail")
	print("ARGS_HANDOUT=", detail_i)
	_check(detail_i.contains("given_hits=3"), "I", "the handout fired %s times, expected 3" % detail_i)
	_check(detail_i.contains("given_values=5|hand"), "I", "the handout read the emission as %s" % detail_i)
	_check(_value(_probe(), "sig_reads=") == reads_i0 + 4.0, "I",
		"one emission with two listeners should read four arguments: %s" % _probe())

	# J: a typed connection fired from Kotlin, which never touches the engine's argument array at all.
	var deferred: String = store.call("kotlin_listen", self, "gd_deferred")
	var deferred_id := _id(deferred)
	handles.append(deferred_id)
	var reads_j0 := _value(_probe(), "sig_reads=")
	var called_j: String = store.call("kotlin_defer", deferred_id)
	print("ARGS_DEFER=", called_j, " ", store.call("kotlin_recall"))
	_check(called_j.contains("called=true"), "J", "the deferred fire was refused: %s" % called_j)
	_check(store.call("kotlin_recall").contains("values=4|queued|false"), "J",
		"the deferred arguments arrived as %s" % store.call("kotlin_recall"))
	_check(_value(_probe(), "sig_reads=") == reads_j0, "J", "a Kotlin-side fire should read no engine arguments")

	# K closes the ledger and therefore runs last; the cases between it and J are #45's four new faces, lettered in
	# the order they were written rather than in the order they run.

	# L: the four scalar containers, read elementwise by the rules a `List<>` *parameter* applies. The arrays here
	# are anonymous arguments of `emit_signal`, so they are already gone when the assertion below reads the field
	# back — a stronger snapshot test than case C's, which re-reads a stored scalar.
	var lists: String = store.call("kotlin_listen_lists", self, "gd_lists")
	handles.append(_id(lists))
	var reads_l0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_lists", [1, 2, 3], ["a", "b"], [1.5, 2.5], [true, false])
	var detail_l: String = store.call("kotlin_detail")
	print("ARGS_LISTS=", detail_l)
	_check(detail_l.contains("list=1,2,3|a,b|1.5,2.5|true,false"), "L", "the lists arrived as %s" % detail_l)
	_check(_value(_probe(), "sig_reads=") == reads_l0 + 4.0, "L",
		"four container arguments should be four reads: %s" % _probe())

	# M: the same four as dictionaries, addressed by key — `Dictionary` is a hash map, so a joined list of entries
	# would be an assertion about hashing rather than about this boundary.
	var maps: String = store.call("kotlin_listen_maps", self, "gd_maps")
	handles.append(_id(maps))
	var reads_m0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_maps", {"hp": 30}, {"label": "hero"}, {"speed": 0.5}, {"alive": true})
	var detail_m: String = store.call("kotlin_detail")
	print("ARGS_MAPS=", detail_m)
	_check(detail_m.contains("map=30|hero|0.5|true"), "M", "the maps arrived as %s" % detail_m)
	_check(_value(_probe(), "sig_reads=") == reads_m0 + 4.0, "M", "four dictionary arguments should be four reads")

	# N: containers of objects. The ids have to be the emitter's own objects, and the reference count the handler
	# reads has to be the engine's answer *at that moment* — taken through the argument channel, because GDScript
	# reading the element itself would hold a reference of its own (#44's discipline).
	var hero = Node2D.new()
	hero.name = "hero"
	add_child(hero)
	var tex = LabelSettings.new()
	var hero_id := int(hero.get_instance_id())
	var tex_id := int(tex.get_instance_id())
	var tex_before := int(tex.get_reference_count())
	var node_list: String = store.call("kotlin_listen_array_objects", self, "gd_node_list")
	handles.append(_id(node_list))
	var reads_n0 := _value(_probe(), "sig_reads=")
	# A *typed* GDScript array, because an emitter may well declare one and this layer only ever indexes it.
	var typed: Array[Node2D] = [hero]
	emit_signal("gd_node_list", typed, [tex])
	var detail_n: String = store.call("kotlin_detail")
	var tex_inside := int(tex.get_reference_count())
	print("ARGS_NODE_LIST=", detail_n, " tex_before=", tex_before, " tex_inside=", tex_inside)
	_check(detail_n.contains("array=%d|2|1" % hero_id), "N",
		"the node list arrived as %s (expected the hero id, one reference above the script's own, one element)" % detail_n)
	_check(tex_inside == tex_before, "N",
		"the array left a reference behind: before=%d now=%d" % [tex_before, tex_inside])
	_check(_value(_probe(), "sig_reads=") == reads_n0 + 2.0, "N", "two container arguments should be two reads")

	# O: a dictionary whose values are objects.
	var node_map: String = store.call("kotlin_listen_map_objects", self, "gd_node_map")
	handles.append(_id(node_map))
	var reads_o0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_node_map", {"hero": hero}, {"tex": tex})
	var detail_o: String = store.call("kotlin_detail")
	print("ARGS_NODE_MAP=", detail_o)
	_check(detail_o.contains("map_obj=hero=%d;tex=2;" % hero_id), "O", "the node map arrived as %s" % detail_o)
	_check(_value(_probe(), "sig_reads=") == reads_o0 + 2.0, "O", "two dictionary arguments should be two reads")

	# P: two `Callable` arguments — the one shape on this channel that is a borrow, not a snapshot. Argument 0 is
	# called with a list and a dictionary, which is the only way a container written here reaches GDScript (a
	# `@Signal` declaration refuses a container parameter), and argument 1 is called with this script's own handout.
	# Then the borrow is called *again* from a later call, and must answer nothing.
	var callables: String = store.call("kotlin_listen_callable", self, "gd_callables")
	handles.append(_id(callables))
	var before_p: String = _probe()
	emit_signal("gd_callables", Callable(self, "gd_take_container"), Callable(self, "gd_take_callable"))
	var after_p: String = _probe()
	var detail_p: String = store.call("kotlin_detail")
	print("ARGS_CALLABLES=", detail_p, " taken=", taken, " got_callable=", got_callable)
	_check(detail_p.contains("kinds=CALLABLE|CALLABLE borrowed=true/true first=true second=true"), "P",
		"the callables arrived as %s" % detail_p)
	_check(taken == [[1, 2, 3], { "hp": 5 }], "P", "GDScript received %s, expected [[1, 2, 3], {hp:5}]" % str(taken))
	_check(got_callable, "P", "this script's own handout did not reach GDScript as an argument")
	_check(_delta(before_p, after_p, "sig_reads=") == 2.0, "P", "two callable arguments should be two reads: %s" % after_p)
	_check(_delta(before_p, after_p, "cb_borrowed=") == 2.0, "P", "the emission registered no borrows: %s" % after_p)
	_check(_delta(before_p, after_p, "cb_invoke=") == 2.0, "P", "neither call reached GDScript: %s" % after_p)
	var late: String = store.call("kotlin_call_late")
	var after_late: String = _probe()
	print("ARGS_LATE=", late, " ", after_late)
	_check(late.contains("valid=false called=false borrowed=true"), "P",
		"the expired borrow still answered: %s" % late)
	_check(_delta(after_p, after_late, "cb_stale=") == 1.0, "P", "the expired call was not counted: %s" % after_late)

	# Q: an argument with a kind and no value. A nested array fails the *walk* — `container_fail` — and so does a
	# Dictionary with a non-text key, so neither counts as a read; asking `longList` for the first one is the
	# handler's own bug and lands on the boundary, attributed to this signal. (Until P2-1 the second argument was a
	# `Vector2`, then a `Quaternion` (until P2-2), then an `RID` (until P2-15), then a `Signal` (until P5-95); every one
	# is a readable value now, and no Variant kind is left unnamed, so the second case is a second walk failure.)
	var deep: String = store.call("kotlin_listen_deep", self, "gd_deep")
	handles.append(_id(deep))
	var before_q: String = _probe()
	emit_signal("gd_deep", [[1, 2], [3]], {1: 2})
	var after_q: String = _probe()
	print("ARGS_DEEP=", store.call("kotlin_detail"))
	_check(store.call("kotlin_detail").contains("deep=ARRAY|DICTIONARY"), "Q",
		"the unnameable kinds: %s" % store.call("kotlin_detail"))
	_check(_delta(before_q, after_q, "container_fail=") == 2.0, "Q", "the nested array and the int-keyed map did not fail the walk: %s" % after_q)
	_check(_delta(before_q, after_q, "sig_reads=") == 0.0, "Q", "an argument the walk refused is not a read: %s" % after_q)
	_check(_delta(before_q, after_q, "sig_arg_refused=") == 1.0, "Q", "the wrong-shape read was not counted: %s" % after_q)
	_check(_delta(before_q, after_q, "boundary=") == 1.0, "Q", "the refusal did not reach the boundary: %s" % after_q)
	_check(_field(after_q, "boundary_sites=").contains("Callable.gd_deep:1"), "Q",
		"the refusal was not attributed to the signal: %s" % _field(after_q, "boundary_sites="))

	# R: an array whose element was already freed when the emission ran — #44's G case, on the signal side.
	var ghost = Node2D.new()
	ghost.name = "ghost"
	add_child(ghost)
	var stale = [ghost]
	ghost.free()
	var gone: String = store.call("kotlin_listen_gone", self, "gd_gone")
	handles.append(_id(gone))
	var before_r: String = _probe()
	emit_signal("gd_gone", stale)
	var after_r: String = _probe()
	print("ARGS_GONE=", store.call("kotlin_detail"), " ", after_r)
	_check(store.call("kotlin_detail").contains("gone=ARRAY"), "R", "the dead-element array was not named: %s" % store.call("kotlin_detail"))
	_check(_delta(before_r, after_r, "obj_gone=") == 1.0, "R", "the freed element was not attributed: %s" % after_r)
	_check(_delta(before_r, after_r, "container_fail=") == 1.0, "R", "the walk did not refuse the array: %s" % after_r)
	_check(_delta(before_r, after_r, "sig_arg_refused=") == 1.0, "R", "the getter refusal was not counted: %s" % after_r)
	_check(_field(after_r, "boundary_sites=").contains("Callable.gd_gone:1"), "R",
		"the refusal was not attributed to the signal: %s" % _field(after_r, "boundary_sites="))

	# S: the signals the **engine** declared and wrote, which is the face #43 left unmeasured. `tree_entered()`
	# arrives with no arguments at all, `child_entered_tree(Node)` with one object the engine built, and neither
	# emission came from this binding. The `node2D(0)` refusal is caught *inside* the handler, so it counts as a
	# refused read and never as a boundary fault — the contrast with Q and R is the point.
	var fresh = Node.new()
	fresh.name = "engine_child"
	var listen_engine: String = store.call("kotlin_listen_engine", store, "child_entered_tree")
	handles.append(_id(listen_engine))
	var listen_tree: String = store.call("kotlin_listen", fresh, "tree_entered")
	handles.append(_id(listen_tree))
	var before_s: String = _probe()
	# Into the **store**, not into this scene: `child_entered_tree` is emitted by the parent, and the connection
	# above is on the parent.
	store.add_child(fresh)
	var after_s: String = _probe()
	var detail_s: String = store.call("kotlin_detail")
	print("ARGS_ENGINE=", detail_s, " recall=", store.call("kotlin_recall"), " ", after_s)
	_check(detail_s.contains("engine=OBJECT|engine_child|true|refused|1|0"), "S",
		"the engine's own argument read as %s" % detail_s)
	_check(store.call("kotlin_recall").contains("size=0 kinds= values="), "S",
		"tree_entered arrived as %s" % store.call("kotlin_recall"))
	_check(_delta(before_s, after_s, "sig_reads=") == 1.0, "S", "the engine's object argument should read once: %s" % after_s)
	_check(_delta(before_s, after_s, "sig_arg_refused=") == 1.0, "S", "the caught refusal was not counted: %s" % after_s)
	_check(_delta(before_s, after_s, "boundary=") == 0.0, "S", "a refusal the handler caught reached the boundary: %s" % after_s)
	var timer = Timer.new()
	timer.wait_time = 0.02
	timer.one_shot = true
	add_child(timer)
	var listen_timer: String = store.call("kotlin_listen", timer, "timeout")
	handles.append(_id(listen_timer))
	var reads_s1 := _value(_probe(), "sig_reads=")
	timer.start()
	await get_tree().create_timer(0.2).timeout
	var detail_s1: String = store.call("kotlin_recall")
	print("ARGS_TIMER=", detail_s1)
	_check(detail_s1.contains("size=0 kinds= values="), "S", "Timer.timeout arrived as %s" % detail_s1)
	_check(_value(_probe(), "sig_reads=") == reads_s1, "S", "a zero-argument engine emission should read nothing")

	# T: the container written back out. GDScript emits one, then Kotlin fires the same connection with containers
	# of its own — the same handler, two emitters, and only the engine half counts as a read.
	var round: String = store.call("kotlin_listen_round", self, "gd_round")
	var round_id := _id(round)
	handles.append(round_id)
	var reads_t0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_round", [1, 2], { "hp": 3 })
	_check(store.call("kotlin_detail").contains("round=ARRAY|1,2|DICTIONARY|3"), "T",
		"the emitted containers arrived as %s" % store.call("kotlin_detail"))
	var called_t: String = store.call("kotlin_defer_round", round_id)
	_check(called_t.contains("called=true"), "T", "the deferred container fire was refused: %s" % called_t)
	_check(store.call("kotlin_detail").contains("round=ARRAY|7,8|DICTIONARY|9"), "T",
		"the fired containers arrived as %s" % store.call("kotlin_detail"))
	_check(_value(_probe(), "sig_reads=") == reads_t0 + 2.0, "T",
		"only the GDScript emission should read engine arguments: %s" % _probe())

	# U: the shape #44 left unproven — a wrapper kept out of a container argument, handed back to GDScript inside an
	# array while its node is alive, and then handed back again a frame after GDScript freed the node.
	var live: String = store.call("kotlin_emit_held", Callable(self, "gd_take_array"))
	print("ARGS_HELD=", live, " taken=", taken_array)
	_check(live.contains("called=true alive=true"), "T", "the kept wrapper did not go back into an array: %s" % live)
	_check(taken_array.size() == 1 and int(taken_array[0].get_instance_id()) == hero_id, "T",
		"GDScript got %s, expected the hero" % str(taken_array))
	hero.free()
	await get_tree().process_frame
	var state_u: String = store.call("kotlin_held_state")
	var before_u: String = _probe()
	var dead: String = store.call("kotlin_emit_held", Callable(self, "gd_take_array"))
	var after_u: String = _probe()
	print("ARGS_HELD_DEAD=", state_u, " ", dead, " ", after_u)
	_check(state_u.contains("alive=false"), "U", "the wrapper of a freed node still claimed to be alive: %s" % state_u)
	_check(dead.contains("called=false"), "U", "a container of a freed node reached GDScript: %s" % dead)
	_check(_delta(before_u, after_u, "obj_gone=") == 1.0, "U", "the dead element was not attributed: %s" % after_u)
	_check(_delta(before_u, after_u, "container_fail=") == 1.0, "U", "the refused container was not counted: %s" % after_u)
	_check(_delta(before_u, after_u, "cb_invoke_fail=") == 1.0, "U", "the refused call was not counted: %s" % after_u)
	_check(str(store.call("kotlin_state")).contains("label=argsstore"), "U", "the instance stopped answering")

	# K: closing every connection and re-reading the ledger, which is the only way to tell a leak from a success.
	for handle in handles:
		var released: String = store.call("kotlin_release", handle)
		_check(released.contains("disconnected=true"), "K", "a connection could not be released: %s" % released)
	var tail: String = _probe()
	print("ARGS_TAIL=", tail)
	_check(_value(tail, "sig_emits=") == _value(base, "sig_emits="), "K",
		"the receiving side counted an emission of its own: %s" % tail)
	# The handout from case I is the one registration this scene leaves open on purpose: GDScript holds it, so
	# its `Callable` is alive and `conn_live` counts it. Every *connection* made above went through `kotlin_release`.
	_check(_value(tail, "conn_live=") == _value(tail, "conn_handout_live="), "K",
		"something other than the handout is still registered: %s" % tail)
	_check(_value(tail, "conn_handout_live=") == 1.0, "K", "the handout GDScript holds is not counted: %s" % tail)
	_check(_value(tail, "conn_open=") == _value(tail, "conn_disconnected="), "K",
		"open=%s disconnected=%s" % [_value(tail, "conn_open="), _value(tail, "conn_disconnected=")])
	_check(_value(tail, "cb_held_live=") == 0.0, "K", "a retained callable outlived the scene: %s" % tail)
	_check(_value(tail, "owned_open=") == 0.0, "K", "an argument wrapper took an owned reference: %s" % tail)
	# Whole-session totals: a case that stops running, or a refusal attributed somewhere else, moves one of these.
	_check(_value(tail, "sig_reads=") == 33.0, "K", "sig_reads=%s, expected 33" % _value(tail, "sig_reads="))
	_check(_value(tail, "sig_arg_refused=") == 4.0, "K", "the four refusals did not add up: %s" % tail)
	# Four since P5-95: Q's second argument is now an int-keyed Dictionary (a walk failure) instead of a Signal.
	_check(_value(tail, "container_fail=") == 4.0, "K", "the four failed walks did not add up: %s" % tail)
	_check(_value(tail, "obj_gone=") == 2.0, "K", "the two dead elements did not add up: %s" % tail)
	_check(_value(tail, "cb_borrowed=") == 6.0, "K", "six callable arguments were expected: %s" % tail)
	_check(_value(tail, "cb_invoke=") == 5.0, "K", "five callable arguments were called: %s" % tail)
	_check(_value(tail, "cb_invoke_fail=") == 1.0, "K", "case U should fail exactly one call: %s" % tail)
	_check(_value(tail, "cb_stale=") == 1.0, "K", "case P should find exactly one expired borrow: %s" % tail)
	_check(_value(tail, "boundary=") == 3.0, "K", "the three escaping refusals should be the only faults: %s" % tail)
	for site in ["Callable.gd_tricky:1", "Callable.gd_deep:1", "Callable.gd_gone:1"]:
		_check(_field(tail, "boundary_sites=").contains(site), "K", "%s is missing from %s" % [site, _field(tail, "boundary_sites=")])


	_finish()

func _finish() -> void:
	print("ARGS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "signal_args_probe", failures)

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

# A ledger cell read twice, minus what it was. Every new case below counts its own deltas so a case that stops
# running cannot hide behind a total that happens to match.
func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _field(state: String, key: String) -> String:
	var index := state.find(key)
	if index < 0:
		return ""
	var rest := state.substr(index + key.length())
	return rest.split(" ")[0]

func _id(answer: String) -> int:
	var index := answer.find("conn=")
	if index < 0:
		return -1
	var rest := answer.substr(index + 5)
	var space := rest.find(" ")
	return int(rest.substr(0, space) if space >= 0 else rest)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("ARGS_FAIL ", case, ": ", detail)
