extends Node

# B4 acceptance: the API the pinned `extension_api.json` generated has to run on a real engine.
#
# The build-time half of this batch is a check (`verifyEngineApi` reads the same 7 MB dump and fails the build on a
# stale triple) and a generator (`godot.api` is emitted from it). Neither of those says that a running Godot answers
# the triples the way the dump describes, so every case below reads the *same* value twice, through two channels
# that share nothing but the engine object:
#
#  * the **Kotlin** half is the generated member — `timer.wait_time`, `label.text`, `panel.mouse_filter`,
#    `branch.find_child(…)` — which reaches the engine as `(class, method, hash)` on the Variant path.
#  * the **GDScript** half is the engine's own property or method on the same object — `timer.wait_time` in
#    GDScript is a ClassDB property read with no Kotlin involved.
#
# A write that never crossed the boundary would read back exactly what this side wrote through the first channel
# alone; the second channel is what proves the `MethodBind` ran. Each case also parents what it creates under the
# scripted node, so the driver can reach the same object by path.
#
#  * **A** loads the script and mounts it — the run-time surface claim (`API_STATS`) is printed by the binary
#    itself and `dev.py` compares it with `logs/development/api-coverage.json`.
#  * **B** is `Timer`: a `float` pair, three bool pairs, the enum-valued process callback, and a generated call.
#    **Bf** writes the same three bools with nothing else touching the object, in two complementary patterns, because
#    their getters and setters share one hash each in the dump and a bind resolved by hash rather than name would
#    otherwise hide inside case B's own value changes (`Timer::stop()` clears `autostart` — an engine rule, and the
#    first run of this driver mistook it for a channel disagreement). **C** and **D** are `Label` and `Control`: a
#    `String` pair plus enum-valued properties, and an inherited member reached through a subclass wrapper.
#    `Label.text` is the case that a name-harvest bug deleted from the generated surface, which is why it is
#    asserted from both channels.
#  * **E** is the `Node` extension group (`find_child`, `get_parent`, `get_index`, `get_name`) and the first
#    generated member that *answers an object* — `get_parent` returns a node, and a Variant holds no reference on
#    one, so the id is the whole of what the engine gives.
#  * **F** is `Resource` on a reference the script instance owns, handed back as a declared `RefCounted` so the
#    engine's own `resource_name` read is in the room. **Fb** releases the same kind of reference when no outside
#    holder exists, which is the only case where the object dies on the call — together they say what
#    `RefCounted.release()`'s answer means. `duplicate()` is *not* generated — the answer would be an id whose only
#    reference dies with the returned Variant — and the case that would have used it is the reason.
#  * **G** is `Object`'s inherited members, including the parameter the reserved-name rule had to rename.
#  * **H/I/J/K** are the four refusals: a `Label` member reached through a `Timer` id, a member read through an id
#    whose object is gone, a hash this engine has no bind for, and a reader whose declared type the engine did not
#    answer. All four raise inside Kotlin and are caught *inside* the script, so `boundary=` has to stay 0 — a
#    refusal that escaped to the boundary would mean the guard is not the one we wrote.
#  * **L** gives everything back and reads the ledger at rest.
#
# Every case ends with `API_LEDGER <case> obj_gone= delta= boundary=`. `delta=` is what makes a counter that moved
# attributable to the case that moved it, and here the honest expectation is that it never moves: reading a member
# through a dead id is refused by the liveness guard *before* the engine is called, so no return Variant is ever read
# and no object answer can name something that has died.

const STORE_PATH := "res://scripts/api_store.kt"

var failures := 0
var store_script = null
var store = null
var host = null
var lastObjGone := 0.0
var lastGoneDelta := 0.0

func _ready() -> void:
	print("API_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = ResourceLoader.load(STORE_PATH)
	_check(store_script != null and store_script.get_class() == "KotlinScript", "A",
		"api_store.kt loaded as %s" % ("null" if store_script == null else store_script.get_class()))
	if store_script == null:
		_finish()
		return

	host = Node2D.new()
	host.name = "host"
	host.set_script(store_script)
	add_child(host)
	store = host

	var head := _probe()
	print("API_HEAD_STATE=", head)
	_check(_value(head, "instances_alive=") == 1.0, "A", "the scripted host did not attach: %s" % head)
	_check(_value(head, "boundary=") == 0.0, "A", "a boundary fault happened before the first case: %s" % head)
	_check(str(store.call("kotlin_state")) == "script=ApiStore", "A", "the dispatcher is not running ApiStore")
	print("API_STATS=", str(store.call("api_stats")))

	# B: `Timer` — the float pair, three bool pairs, the enum-valued process callback, and a generated call.
	var answer_b := str(store.call("api_timer", 2.5, true, 1))
	var timer_b = host.get_node_or_null("ProbeTimer")
	print("API_TIMER=", answer_b)
	_check(timer_b != null and timer_b.get_class() == "Timer", "B",
		"the Kotlin call did not build a Timer in the tree: %s" % answer_b)
	if timer_b != null:
		_check(timer_b.wait_time == 2.5, "B", "the engine holds wait_time=%s, Kotlin wrote 2.5" % str(timer_b.wait_time))
		_check(timer_b.one_shot == true, "B", "the engine says one_shot=%s" % str(timer_b.one_shot))
		_check(int(timer_b.process_callback) == 1, "B",
			"the engine says process_callback=%s, Kotlin wrote the INT 1" % str(timer_b.process_callback))
		_check(answer_b.contains("wait=2.5"), "B", "Kotlin read back %s" % answer_b)
		_check(answer_b.contains("one_shot=true"), "B", "the bool round trip is not what was written: %s" % answer_b)
		_check(answer_b.contains("autostart=true"), "B",
			"the write of autostart did not read back on this side: %s" % answer_b)
		# `Timer::stop()` clears autostart (scene/main/timer.cpp:129-133), so the engine's read *after* the generated
		# stop() is false and Kotlin's own post-stop read has to say the same. The first run of this case failed
		# because the driver compared Kotlin's pre-stop read against the engine's post-stop one.
		_check(timer_b.autostart == false, "B",
			"the engine's autostart after the generated stop(): %s" % str(timer_b.autostart))
		_check(answer_b.contains("autostart_after_stop=false"), "B",
			"Kotlin did not see the engine's stop()-clears-autostart rule: %s" % answer_b)
		_check(answer_b.contains("callback=1"), "B", "the enum-shaped property reads %s" % answer_b)
		_check(answer_b.contains("paused=false"), "B", "is_paused answered %s" % answer_b)
		_check(answer_b.contains("left_positive=true"), "B", "get_time_left after start(): %s" % answer_b)
		_check(answer_b.contains("stopped=false") and answer_b.contains("stopped_after=true"), "B",
			"the generated start()/stop()/is_stopped() trio disagrees: %s" % answer_b)
	_check(_ledger("B"), "B", "a generated call reached the boundary guard")

	# Bf: the three `bool` properties alone, in two complementary patterns. Their getters share hash 36873697 and
	# their setters 2586408642 in the dump — the hash covers the signature, not the name — so a bind resolved by hash
	# instead of name would show as two properties agreeing. Three bools carry two values, so one pattern cannot
	# cover every pair; the two below put each property on the odd side once.
	var slot := 0
	for pattern in [[true, false, true], [false, true, false]]:
		slot += 1
		var answer_bf := str(store.call("api_flags", pattern[0], pattern[1], pattern[2], slot))
		var flag_timer = host.get_node_or_null("ProbeFlagTimer%d" % slot)
		print("API_FLAGS", slot, "=", answer_bf)
		_check(flag_timer != null, "Bf", "no Timer for pattern %s: %s" % [str(pattern), answer_bf])
		if flag_timer != null:
			_check(flag_timer.one_shot == pattern[0], "Bf",
				"pattern %s: the engine says one_shot=%s" % [str(pattern), str(flag_timer.one_shot)])
			_check(flag_timer.autostart == pattern[1], "Bf",
				"pattern %s: the engine says autostart=%s" % [str(pattern), str(flag_timer.autostart)])
			_check(flag_timer.paused == pattern[2], "Bf",
				"pattern %s: the engine says paused=%s" % [str(pattern), str(flag_timer.paused)])
		_check(answer_bf == "one_shot=%s autostart=%s paused=%s" % [str(pattern[0]).to_lower(),
				str(pattern[1]).to_lower(), str(pattern[2]).to_lower()], "Bf",
			"pattern %s: Kotlin read %s" % [str(pattern), answer_bf])
	_check(_ledger("Bf"), "Bf", "a generated bool property call reached the boundary guard")

	# C: `Label` — the property the generator first lost, plus enum-valued alignment and a Control property read
	# through the subclass wrapper.
	var answer_c := str(store.call("api_label", "hp-bar", 1))
	var label_c = host.get_node_or_null("ProbeLabel")
	print("API_LABEL=", answer_c)
	_check(label_c != null and label_c.get_class() == "Label", "C", "no Label in the tree: %s" % answer_c)
	if label_c != null:
		_check(label_c.text == "hp-bar", "C", "the engine holds text=%s, Kotlin wrote \"hp-bar\"" % str(label_c.text))
		_check(int(label_c.horizontal_alignment) == 1, "C",
			"the engine holds horizontal_alignment=%s, Kotlin wrote the INT 1" % str(label_c.horizontal_alignment))
		_check(label_c.visible_ratio == 0.25, "C", "the engine holds visible_ratio=%s" % str(label_c.visible_ratio))
		_check(label_c.clip_text == true, "C", "the engine holds clip_text=%s" % str(label_c.clip_text))
		_check(label_c.tooltip_text == "hover", "C",
			"Control's property did not cross through the Label wrapper: %s" % str(label_c.tooltip_text))
		_check(int(label_c.focus_mode) == 2, "C", "the engine holds focus_mode=%s" % str(label_c.focus_mode))
		_check(label_c.uppercase == false, "C", "the engine holds uppercase=%s" % str(label_c.uppercase))
		_check(answer_c.contains("text=hp-bar"), "C", "Kotlin read back %s" % answer_c)
		_check(answer_c.contains("class=Label"), "C", "the engine's own class answer is missing: %s" % answer_c)
	_check(_ledger("C"), "C", "a generated property call reached the boundary guard")

	# D: `Control` on a Panel — the theme-override call group, where the engine's default argument is a
	# `StringName` the generator could not transcribe, so Kotlin passes the two it can.
	var answer_d := str(store.call("api_control", 1, 4))
	var panel_d = host.get_node_or_null("ProbePanel")
	print("API_CONTROL=", answer_d)
	_check(panel_d != null and panel_d.get_class() == "Panel", "D", "no Panel in the tree: %s" % answer_d)
	if panel_d != null:
		_check(int(panel_d.mouse_filter) == 1, "D", "the engine holds mouse_filter=%s" % str(panel_d.mouse_filter))
		_check(int(panel_d.mouse_default_cursor_shape) == 4, "D",
			"the engine holds mouse_default_cursor_shape=%s" % str(panel_d.mouse_default_cursor_shape))
		_check(panel_d.clip_contents == true, "D", "the engine holds clip_contents=%s" % str(panel_d.clip_contents))
		_check(panel_d.tooltip_text == "panel", "D", "the engine holds tooltip_text=%s" % str(panel_d.tooltip_text))
	_check(answer_d.contains("override=22") and answer_d.contains("has=true"), "D",
		"the theme override written by Kotlin is not readable: %s" % answer_d)
	_check(answer_d.contains("after_remove=false"), "D", "removing the override did not take: %s" % answer_d)
	_check(answer_d.contains("rtl=false"), "D", "is_layout_rtl answered %s" % answer_d)
	_check(answer_d.contains("font_size="), "D", "get_theme_default_font_size printed nothing: %s" % answer_d)
	_check(_ledger("D"), "D", "a generated theme-override call reached the boundary guard")

	# E: the `Node` extension group, and the member that answers an object.
	var answer_e := str(store.call("api_tree", "leaf"))
	var branch_e = host.get_node_or_null("branch")
	var leaf_e = host.get_node_or_null("branch/leaf")
	print("API_TREE=", answer_e)
	_check(branch_e != null and leaf_e != null, "E", "the tree Kotlin built is not reachable by path: %s" % answer_e)
	_check(answer_e.contains("found=true") and answer_e.contains("named=leaf"), "E",
		"find_child(…, owned=false) did not reach the node the engine can see: %s" % answer_e)
	# The engine's own default, not a Kotlin one: `find_child` skips a child with no owner unless asked not to
	# (scene/main/node.cpp:2014), and these two nodes were built at runtime, so the one-argument call is the one
	# that answers null. This is the transcribed-default case, so both halves are asserted.
	_check(answer_e.contains("owned_default_found=false"), "E",
		"the transcribed owned=true default did not behave like the engine's own: %s" % answer_e)
	_check(answer_e.contains("ancestor=true"), "E", "is_ancestor_of answered false: %s" % answer_e)
	_check(answer_e.contains("children=1"), "E", "get_child_count on the branch: %s" % answer_e)
	_check(answer_e.contains("index=0"), "E", "get_index on the leaf: %s" % answer_e)
	_check(answer_e.contains("leaf_name=leaf"), "E", "get_name did not answer a StringName's text: %s" % answer_e)
	_check(answer_e.contains("parent_same=true"), "E",
		"get_parent answered a different object than the branch Kotlin holds: %s" % answer_e)
	if leaf_e != null:
		_check(leaf_e.get_parent() == branch_e, "E", "GDScript's get_parent and Kotlin's disagree")
		_check(answer_e.contains(leaf_e.get_path()), "E",
			"the path Kotlin read (%s) is not the engine's own (%s)" % [answer_e, leaf_e.get_path()])
	_check(_ledger("E"), "E", "a generated Node call reached the boundary guard")
	# `find_child` with the engine's own `owned = true` answers *no object*. `variant_get_object_instance_id` reads
	# `ObjData::id` (core/variant/variant.cpp:1549-1557) — 0 for an answer that never named an object, still non-zero
	# for one whose object has since died — so the two have to be told apart and `obj_gone` left alone for the first,
	# because every other scene reads that cell as the dead-object signal.
	_check(lastGoneDelta == 0.0, "E", "a null object answer was counted as a dead object: %s" % answer_e)

	# F: `Resource` on an owned reference, handed back as a declared `RefCounted`.
	var res_f = store.call("api_resource", "hero-settings")
	print("API_RESOURCE_CLASS=", "null" if res_f == null else res_f.get_class())
	_check(res_f != null, "F", "api_resource answered null")
	if res_f != null:
		_check(res_f.get_class() == "LabelSettings", "F", "the engine says %s" % res_f.get_class())
		_check(res_f.resource_name == "hero-settings", "F",
			"the engine holds resource_name=%s, Kotlin wrote \"hero-settings\"" % str(res_f.resource_name))
		_check(res_f.resource_local_to_scene == true, "F",
			"the engine holds resource_local_to_scene=%s" % str(res_f.resource_local_to_scene))
		_check(res_f.resource_path == "", "F", "a fresh resource reports path=%s" % str(res_f.resource_path))
		var read_f := str(store.call("api_resource_read"))
		print("API_RESOURCE_READ=", read_f)
		_check(read_f.contains("name=hero-settings"), "F", "Kotlin read %s" % read_f)
		# `is_built_in()` is `path_cache.is_empty() || …` (core/io/resource.h:147), so a never-saved resource *is*
		# builtin even though its `resource_path` is empty — the two reads answer different questions. Compared
		# against the engine's own call rather than a guessed value: whatever the rule is, both channels must say
		# the same thing about the same object.
		_check(read_f.contains("builtin=" + str(res_f.is_built_in()).to_lower()), "F",
			"Kotlin read builtin=%s, the engine's own is_built_in() says %s" % [read_f, str(res_f.is_built_in())])
		_check(read_f.contains("local=true"), "F", "resource_local_to_scene read %s" % read_f)
		_check(read_f.contains("class=LabelSettings"), "F", "the engine's class answer: %s" % read_f)
		_check(_value(read_f, "refs=") >= 2.0, "F",
			"the script's owned reference and the driver's holder are both missing: %s" % read_f)
		var released_f := str(store.call("api_resource_release"))
		print("API_RESOURCE_RELEASED=", released_f, " engine_valid=", is_instance_valid(res_f))
		# The script closed its own reference; the object cannot die here because the driver still holds one, and
		# `RefCounted.release()` answers whether *that call* destroyed it. The ledger cell is what says the
		# reference really went back, so the two are pinned together below.
		_check(released_f.contains("released=false") and released_f.contains("alive=true"), "F",
			"a release with an outside holder destroyed or lost the object: %s" % released_f)
		_check(is_instance_valid(res_f), "F", "releasing the script's reference freed an object GDScript holds")
		_check(_value(_probe(), "ref_release=") >= 1.0, "F",
			"the release never reached the reference-count ledger: %s" % _probe())
		res_f = null
	_check(_ledger("F"), "F", "a generated resource call reached the boundary guard")
	# Fb: the same release with no outside holder, which is the only case where the object really dies here.
	var answer_fb := str(store.call("api_resource_alone"))
	print("API_RESOURCE_ALONE=", answer_fb)
	_check(answer_fb.contains("before=1"), "Fb", "the script's own reference was not the only one: %s" % answer_fb)
	_check(answer_fb.contains("released=true") and answer_fb.contains("alive=false"), "Fb",
		"the last reference did not close the object: %s" % answer_fb)
	_check(_ledger("Fb"), "Fb", "the standalone release reached the boundary guard")

	# G: `Object`'s inherited members on a plain node.
	var answer_g := str(store.call("api_object"))
	print("API_OBJECT=", answer_g)
	_check(answer_g.contains("class=Node"), "G", "get_class answered %s" % answer_g)
	_check(answer_g.contains("id_matches=true"), "G", "get_instance_id and the wrapper's id differ: %s" % answer_g)
	_check(answer_g.contains("has_free=true"), "G", "has_method(\"free\") answered false: %s" % answer_g)
	_check(answer_g.contains("is_node=true") and answer_g.contains("is_control=false"), "G",
		"is_class disagreed with the class the node reports: %s" % answer_g)
	_check(answer_g.contains("meta=false"), "G", "has_meta on a node with no metadata: %s" % answer_g)
	# The declared arity, defaults included: add_child(node, force_readable_name=false, internal=false) is 3,
	# get_child(idx, include_internal=false) is 2, get_child_count(include_internal=false) is 1. These are the
	# numbers the generator's own optional-argument handling reads from the same dump.
	_check(answer_g.contains("args=3") and answer_g.contains("args_child=2") and answer_g.contains("args_count=1"),
		"G", "get_method_argument_count answered %s" % answer_g)
	_check(answer_g.contains("can_revert=false"), "G", "property_can_revert(name) answered %s" % answer_g)
	_check(_ledger("G"), "G", "a generated Object call reached the boundary guard")

	# H: a generated `Label` member reached through a Timer's id. `wrap(id)` promises no class test, and the call
	# boundary supplies it — the check that makes a generated extension safe on a wrapper that was built wrong.
	var answer_h := str(store.call("api_wrong_class"))
	print("API_WRONG_CLASS=", answer_h)
	_check(answer_h.contains("is not a Label"), "H", "the class guard did not refuse: %s" % answer_h)
	_check(answer_h.contains("nullable=null"), "H", "as_label_or_null answered for a Timer: %s" % answer_h)
	_check(not answer_h.contains("UNEXPECTED"), "H", "a Label member ran on a Timer: %s" % answer_h)
	_check(_ledger("H"), "H", "the wrong-class refusal escaped to the boundary")

	# I: a member read through an id whose object is gone.
	var answer_i := str(store.call("api_dead_object"))
	print("API_DEAD_OBJECT=", answer_i)
	_check(answer_i.contains("is no longer alive"), "I", "the liveness guard did not refuse: %s" % answer_i)
	_check(answer_i.contains("alive=false"), "I", "the engine still answers for the freed id: %s" % answer_i)
	_check(not answer_i.contains("UNEXPECTED"), "I", "a freed Label answered its text: %s" % answer_i)
	# Reading a member through a dead id is refused *before* the engine is called — `objectOf` resolves the receiver
	# first — so nothing reaches the Variant reader and `obj_gone` stays where it was. That is the honest shape of
	# this cell: it counts an answer that named an object which has since died, which no case here produces.
	_check(_ledger("I"), "I", "the dead-object refusal escaped to the boundary")
	_check(lastGoneDelta == 0.0, "I", "the liveness guard counted a dead-object answer it never read: %s" % answer_i)

	# J: a hash the pinned engine has no bind for — the runtime half of what `verifyEngineApi` refuses at build time.
	var answer_j := str(store.call("api_stale_triple"))
	print("API_STALE_TRIPLE=", answer_j)
	_check(answer_j.contains("Missing Godot method Label.get_text"), "J",
		"a wrong hash did not fail the bind lookup: %s" % answer_j)
	_check(not answer_j.contains("UNEXPECTED"), "J", "a stale triple called something: %s" % answer_j)
	_check(_ledger("J"), "J", "the stale-triple refusal escaped to the boundary")

	# K: a reader whose declared type the engine did not answer. `get_wait_time` really is a float, so this is the
	# guard, not the call, being tested: it must refuse instead of coercing.
	var answer_k := str(store.call("api_type_mismatch"))
	print("API_TYPE_MISMATCH=", answer_k)
	_check(answer_k.contains("expected STRING but the engine answered FLOAT"), "K",
		"the typed reader coerced instead of refusing: %s" % answer_k)
	_check(not answer_k.contains("UNEXPECTED"), "K", "a STRING reader returned a float: %s" % answer_k)

	_check(_ledger("K"), "K", "the type-mismatch refusal escaped to the boundary")

	# L: give everything back and read the ledger at rest.
	for who in ["ProbeTimer", "ProbeLabel", "ProbePanel", "branch", "ProbeWrongTimer", "ProbeObject",
			"ProbeFlagTimer1", "ProbeFlagTimer2"]:
		_free_child(who)
	await get_tree().process_frame
	var tail_before := _probe()
	# Freeing a node must not name a dead object: every child here is still alive when `free()` is called, and a
	# wrapper that read its id *after* the engine destroyed it would land in `obj_gone`.
	_check(_value(tail_before, "obj_gone=") == 0.0, "L",
		"a dead object was named between case K and the tail: %s" % tail_before)
	_check(_value(tail_before, "boundary=") == 0.0, "L", "a freeing call reached the boundary: %s" % tail_before)
	host.set_script(null)
	host.free()
	store = null
	host = null
	store_script = null
	await get_tree().process_frame
	await get_tree().process_frame
	var tail := _probe()
	print("API_TAIL_STATE=", tail)
	_check(_value(tail, "instances_alive=") == 0.0, "L", "a script instance outlived its host: %s" % tail)
	_check(_value(tail, "boundary=") == 0.0, "L", "a Kotlin fault reached the boundary: %s" % tail)
	_check(_value(tail, "obj_gone=") == 0.0, "L",
		"a dead object was named after the host went away: %s" % tail)
	# Nothing in this generated surface has an argument the boundary cannot write, so a refusal *before* the engine
	# is called would mean the table declares a shape the callers do not implement. 0 is the assertion; a future
	# type family that lands in the generator without a writer is what would move it.
	_check(_value(tail, "api_call_refused=") == 0.0, "L", "a generated call refused to write an argument: %s" % tail)
	_check(_value(tail, "owned_open=") == _value(tail, "owned_released=") + _value(tail, "owned_dropped_on_free="),
		"L", "an owned reference never closed: %s" % tail)
	_finish()

func _finish() -> void:
	print("API_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "api_probe", failures)

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

## The two ledger cells that must stay clean through every case, printed per case so a counter that moves can be
## attributed to the case that moved it. `delta=` is that attribution: this scene expects it to stay 0 for every case,
## because a dead receiver raises before the engine answers and nothing else here returns an object at all. L then
## asserts the cell itself is 0, which a run that moved it and moved it back could not pass.
func _ledger(case: String) -> bool:
	var state := _probe()
	var gone := _value(state, "obj_gone=")
	lastGoneDelta = gone - lastObjGone
	lastObjGone = gone
	print("API_LEDGER ", case, " obj_gone=", gone, " delta=", lastGoneDelta, " boundary=", _value(state, "boundary="))
	return _value(state, "boundary=") == 0.0

func _free_child(who: String) -> void:
	var node = host.get_node_or_null(who)
	if node == null:
		_check(false, "L", "nothing named %s to free" % who)
	else:
		node.free()

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("API_FAIL ", case, ": ", detail)
