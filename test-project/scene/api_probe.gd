extends Node

signal tween_gate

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
#  * **M** measures what a return slot costs, one generated call at a time. The positive and the engine's own
#    refusal each carve exactly one return slot and release exactly one; the wrong class, the dead receiver and the
#    stale hash are all refused *before* `object_method_bind_call` runs, so they carve none at all.
#    `slot_return_carved` is the cell that moves if a refusal ever carves a return slot again and
#    `slot_return_unconstructed` the one that moves if it then releases it; both are counted over return slots
#    alone, because the stale hash makes the engine print an error, and printing an error asks every language for
#    its backtrace — nine slots of this binding's own `debug_*` work, none of them a return slot.
#  * **L** gives everything back and reads the ledger at rest.
#
# Every case ends with `API_LEDGER <case> obj_gone= delta= boundary=`. `delta=` is what makes a counter that moved
# attributable to the case that moved it, and here the honest expectation is that it never moves: reading a member
# through a dead id is refused by the liveness guard *before* the engine is called, so no return Variant is ever read
# and no object answer can name something that has died.
#
# Every measurement in M prints two kinds of marker — `API_SLOTS <case> alloc= destroyed= skipped= repeat= ret=
# ret_unconstructed=` for the process-wide ledger and `API_SLOT_CALL <case> slots=carved/released/skipped/repeated
# ret=carved/unconstructed answer=` for each single generated call — and `dev.py` re-derives the arithmetic instead
# of trusting this file: the markers are what make the case load-bearing, because a driver that never reached them
# would still print `failures=0`.

const STORE_PATH := "res://scripts/api_store.kt"

var failures := 0
# P5-150 — X11's one deliberate write naming a dead wrapper, measured there and accounted for in case L.
var x11_dead_named := 0.0
var x11_refused := 0.0
# P5-301 — X20's deliberate write through *property syntax*, accounted for in case L alongside X11's.
var x20_dead_refused := 0.0
# P5-304 — X24's custom physics server creation callback flips this if the engine ever calls it in-process.
var p5304_created := false
var store_script = null
var store = null
var host = null
var lastObjGone := 0.0
var lastGoneDelta := 0.0

func _orphan_statics(store: Node) -> void:
	var orphan := Node.new()
	orphan.name = "KotlinApiOrphan"
	var id := orphan.get_instance_id()
	var kotlin: Array = store.call("api_orphan_ids", true)
	var engine := Node.get_orphan_node_ids()
	var expected := OS.is_debug_build()
	var found := id in kotlin and id in engine
	orphan.free()
	var after: Array = store.call("api_orphan_ids", false)
	var released := not is_instance_id_valid(id) and id not in after
	print("API_NODE_STATICS expected=", expected, " found=", found, " released=", released)
	_check(found == expected and (id in kotlin) == (id in engine) and released, "X",
		"static Kotlin orphan diagnostics diverged from the engine or retained the object")

func _engine_defaults(store: Node) -> void:
	var translation := Translation.new()
	var body := PhysicsServer2D.body_create()
	var joint := PhysicsServer2D.joint_create()
	var unconfigured := PhysicsServer2D.joint_get_type(joint) == PhysicsServer2D.JOINT_TYPE_MAX
	var witness := str(store.call("api_engine_defaults", translation, body, joint))
	var names := translation.get_message(&"welcome") == &"默认译文" and translation.get_message(&"welcome", &"menu") == &"菜单译文"
	var pinned := unconfigured and PhysicsServer2D.joint_get_type(joint) == PhysicsServer2D.JOINT_TYPE_PIN
	PhysicsServer2D.free_rid(joint)
	PhysicsServer2D.free_rid(body)
	print("API_ENGINE_DEFAULTS ", witness, " engine_names=", names, " engine_pin=", pinned)
	_check(witness == "names=true groups=true pinned=true" and names and pinned,
		"X", "StringName, Variant, or empty RID defaults did not reach the engine")

func _optional_callables(store: Node) -> void:
	var root := Node3D.new()
	var body := StaticBody3D.new()
	var collision := CollisionShape3D.new()
	collision.shape = BoxShape3D.new()
	body.add_child(collision)
	root.add_child(body)
	add_child(root)
	var mesh := NavigationMesh.new()
	mesh.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	var geometry := NavigationMeshSourceGeometryData3D.new()
	var spawner := MultiplayerSpawner.new()
	var multiplayer := SceneMultiplayer.new()
	spawner.spawn_function = func(_data): return null
	multiplayer.auth_callback = func(_peer_id, _data): pass
	var before := _probe()
	var witness := str(store.call("api_optional_callables", mesh, geometry, root, spawner, multiplayer))
	var parsed := geometry.has_data() and not geometry.get_vertices().is_empty()
	var cleared := spawner.spawn_function.is_null() and multiplayer.auth_callback.is_null()
	var balanced := _value(_probe(), "cb_held_live=") == _value(before, "cb_held_live=")
	print("API_CALLABLE_DEFAULTS ", witness, " engine_geometry=", parsed, " engine_cleared=", cleared, " balanced=", balanced)
	_check(witness == "omitted=true cleared=true copied=true released=true" and parsed and cleared and balanced,
		"X", "empty Callable defaults or explicit clears lost geometry, callback state, or ownership")
	spawner.free()
	root.free()

func _dynamic_object_methods(store: Node) -> void:
	var label := Label.new()
	var settings := LabelSettings.new()
	var printable := Node.new()
	printable.set_script(load("res://scripts/object_virtuals.kt"))
	var baseline := settings.get_reference_count()
	var witness := str(store.call("api_dynamic_object_properties", label, settings, printable))
	var balanced := settings.get_reference_count() == baseline
	print("API_OBJECT_METHODS ", witness, " balanced=", balanced)
	_check(witness == "text=true refused=true retained=true cleared=true released=true printed=true" and balanced,
		"X", "dynamic Object methods lost their property values, ownership, or string virtual")
	printable.free()
	label.free()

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
	_orphan_statics(store)
	_dynamic_object_methods(store)
	_optional_callables(store)
	_engine_defaults(store)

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

	# M: what a return slot costs, measured one generated call at a time.
	#
	# `object_method_bind_call` placement-constructs its return unconditionally —
	# `memnew_placement(r_return, Variant(mb->call(o, args, p_arg_count, error)))`,
	# core/extension/gdextension_interface.cpp:1341 — so a call the engine *answers*, including one it refuses in
	# its own call error, owes exactly one release; and a call this binding refuses before the proc runs owes none,
	# because nothing was ever constructed. Those are different facts and need different measurements, which is why
	# the `slot_*` trio in api_store.kt exists beside H/I/J above: those cases create, name and parent nodes as they
	# go, so a delta taken around them is the sum of everything they touched.
	#
	# The bracket itself has to be taken *inside* Kotlin, by `api_store.kt`'s `measured`. One `store.call(...)` from
	# here spends on the order of a hundred slots in the dispatch path — the argument read, the string answer, the
	# `Callable` hop — before `callGenerated` carves its single return slot, so a delta measured from GDScript
	# describes the boundary and not the thing under test. What this file asserts is therefore the `slots=` and
	# `ret=` suffixes each measured call reports for itself, plus a process-wide bracket over the whole block to
	# catch a suffix that under-reports.
	#
	# "It did not crash" is not the assertion, and cannot be: on a single-precision build a NIL Variant is four zero
	# bytes, `memScoped` frames usually leave zeros, and `variant_destroy` over zeros destroys a NIL and prints
	# nothing. The old order — return slot carved first, `method()`/`objectOf()` evaluated inside the argument list,
	# `finally { result.destroy() }` unconditional — was therefore invisible on a wrong hash, a wrong class and a
	# dead receiver alike, and that is measured rather than argued: with the old order restored, every release-side
	# cell stays 0, `slot_alloc == slot_destroyed`, and the run prints nothing at all
	# (logs/qoder-parity/p0-1-slot-before.log). `slot_return_carved` is what makes that shape visible, and
	# `slot_return_unconstructed` what makes the order-alone regression visible once the tracking is right
	# (logs/qoder-parity/p0-1-slot-negative.log).
	var slotLabel := Label.new()
	slotLabel.name = "ProbeSlotLabel"
	slotLabel.text = "slot"
	host.add_child(slotLabel)
	var slotTimer := Timer.new()
	slotTimer.name = "ProbeSlotTimer"
	host.add_child(slotTimer)
	# Never parented: this one exists only to become a dead id, and freeing a node that is in the tree would spend
	# the measurement on exit notifications instead of on the call.
	var slotDoomed := Label.new()
	slotDoomed.text = "doomed"
	var doomedId := slotDoomed.get_instance_id()
	slotDoomed.free()

	var slotsBefore := _slots("M0")

	# M1 — the positive: the proc runs, so one slot is carved and one is released, and that slot is the return slot.
	var m1 := _slot_call("M1", str(store.call("slot_read", slotLabel.get_instance_id())))
	_check(m1.answer == "slot", "M", "the measured generated read did not answer the label's text: %s" % m1.answer)
	_check(m1.carved == 1.0 and m1.released == 1.0, "M",
		"a generated call that answered carved %s slots and released %s, expected one of each"
			% [m1.carved, m1.released])
	_check(m1.ret == 1.0, "M", "a generated call that answered carved %s return slots, expected 1" % m1.ret)

	# M2 — the wrong class: `objectOf` refuses before the proc, so no return slot ever exists.
	var m2 := _slot_call("M2", str(store.call("slot_read", slotTimer.get_instance_id())))
	_check(m2.answer.contains("is not a Label"), "M", "the class guard did not refuse: %s" % m2.answer)
	_check(m2.carved == 0.0 and m2.ret == 0.0, "M",
		"a wrong-class refusal carved %s slots, %s of them return slots" % [m2.carved, m2.ret])

	# M3 — the dead receiver: `objectOf` refuses on the id lookup, again before the proc.
	var m3 := _slot_call("M3", str(store.call("slot_read", doomedId)))
	_check(m3.answer.contains("is no longer alive"), "M", "the liveness guard did not refuse: %s" % m3.answer)
	_check(m3.carved == 0.0 and m3.ret == 0.0, "M",
		"a dead-receiver refusal carved %s slots, %s of them return slots" % [m3.carved, m3.ret])

	# M4 — the stale hash: `method` refuses, the earliest of the three guards. The engine prints its own miss for a
	# hash with no bind, which is the second `expected_errors` line this scene allows, and that print re-enters this
	# binding's `debug_*` virtuals for the Kotlin backtrace — nine slots of its own, all constructed and released.
	# So `carved` is deliberately *not* pinned here; `ret` is, and `_slot_call` has already required
	# `carved == released` with `skipped == repeat == 0`, which is the whole of what this case owes.
	var m4 := _slot_call("M4", str(store.call("slot_stale_hash", slotLabel.get_instance_id())))
	_check(m4.answer.contains("Missing Godot method Label.get_text"), "M",
		"a wrong hash did not fail the bind lookup: %s" % m4.answer)
	_check(m4.ret == 0.0, "M", "a stale-hash refusal carved %s return slots" % m4.ret)

	# M5 — the engine's own refusal. `Object.call` naming a method the receiver does not have is a bind the engine
	# finds, an arity it accepts and an answer it refuses: `Object::callp` sets `CALL_ERROR_INVALID_METHOD` and
	# returns a NIL (core/object/object.cpp:902-906), outside any `DEBUG_ENABLED` guard, so the proc *ran* in both
	# variants and the slot holds the NIL `mb->call` returned, owing its release exactly like a real answer. This is
	# the case that separates "the proc ran" from "the call succeeded". Three slots and not one, measured: the
	# method name is a `StringName` argument, which `variantWriteStringName` builds through a String Variant
	# intermediate (two slots, the intermediate destroyed inside the writer), plus the return slot.
	var m5 := _slot_call("M5", str(store.call("slot_engine_refused", slotLabel.get_instance_id())))
	_check(m5.answer.contains("engine call error"), "M",
		"a name the engine has no member for did not come back as a call error: %s" % m5.answer)
	_check(m5.carved == 3.0 and m5.released == 3.0, "M",
		"a call the engine refused carved %s slots and released %s, expected the name's two and the return"
			% [m5.carved, m5.released])
	_check(m5.ret == 1.0, "M", "a call the engine refused carved %s return slots, expected 1" % m5.ret)

	# M6 — the refusal this binding owes, because the engine does not. `Label.set_text` declares one argument and
	# this call site passes none, which is the shape that used to reach the engine: its TOO_FEW_ARGUMENTS check is
	# inside `#ifdef DEBUG_ENABLED` (core/variant/binder_common.h:188-194), so a debug engine answered `engine call
	# error 4` while the release template indexed an empty default-argument vector at -1 and trapped
	# (logs/qoder-parity/p0-5-release-arity-before.log). The guard now runs before anything is carved, so the
	# assertion is the same one M2 and M3 make, plus the counter that names *which* guard answered.
	var m6 := _slot_call("M6", str(store.call("slot_arity_refused", slotLabel.get_instance_id())))
	_check(m6.answer.contains("declares 1 argument"), "M", "the arity guard did not refuse: %s" % m6.answer)
	_check(m6.carved == 0.0 and m6.ret == 0.0, "M",
		"an arity refusal carved %s slots, %s of them return slots" % [m6.carved, m6.ret])
	# `_value` answers -1.0 for a key it cannot find, so this also fails against a binary built before the cell
	# existed rather than passing on a guard that is not there.
	var m6State := _probe()
	_check(_value(m6State, "api_call_arity_refused=") == 1.0, "M",
		"the arity guard did not account for its one refusal: %s" % m6State)
	# The same cell on its own short line, because `dev.py` reads it a second time independently of `_check` and the
	# iOS unified log truncates a message as long as `API_TAIL_STATE` mid-line — the `<…>` in
	# logs/development/ios-api_probe.log is the channel's own marker, and this cell sits near the end of that line, so
	# on the simulator it never arrived at all. `int()` because `_value` answers -1.0 for a key the running binary
	# does not have, and that -1 must reach the validator as a refusal rather than as a missing line.
	print("API_ARITY_REFUSED=", int(_value(m6State, "api_call_arity_refused=")))

	# The process-wide cross-check on the six brackets above. Every slot carved anywhere between M0 and M7 — the two
	# calls that reached the proc, the nine the stale-hash diagnostic spent, plus whatever the dispatch path itself
	# costs — was released inside the same window. This is what stops a `slots=` suffix that reports 1/1/0/0 while the
	# call actually leaked: the suffix is taken inside Kotlin, so only a bracket over the whole block can see a slot
	# the suffix itself forgot to count.
	var slotsAfter := _slots("M7")
	_check(slotsAfter.alloc - slotsBefore.alloc == slotsAfter.destroyed - slotsBefore.destroyed, "M",
		"the measured block carved %s slots and released %s" % [slotsAfter.alloc - slotsBefore.alloc,
			slotsAfter.destroyed - slotsBefore.destroyed])
	_check(slotsAfter.alloc - slotsBefore.alloc >= 13.0, "M",
		("the six measured calls carved %s slots between them, fewer than the four the two calls that reached the " +
			"proc spent plus the nine the stale-hash diagnostic spent") % (slotsAfter.alloc - slotsBefore.alloc))
	_check(_ledger("M"), "M", "a measured slot case escaped to the boundary")

	# S (P2-4): generated engine members with math-struct arguments, returns and properties. The engine's own view
	# of the label (read by GDScript) and Kotlin's read-back both have to show the values written.
	var math := str(store.call("api_math"))
	print("API_MATH=", math)
	var math_label = host.get_node_or_null("ProbeMathLabel")
	_check(math_label != null, "S", "api_math did not add its label")
	if math_label != null:
		_check(math_label.custom_minimum_size == Vector2(64, 16) and math_label.pivot_offset == Vector2(2.5, -1)
				and math_label.modulate == Color(1, 0.5, 0.25, 0.75) and math_label.size == Vector2(120, 40), "S",
			"the engine sees min=%s pivot=%s modulate=%s size=%s" % [math_label.custom_minimum_size,
				math_label.pivot_offset, math_label.modulate, math_label.size])
	_check(math == "min=Vector2(x=64.0, y=16.0) pivot=Vector2(x=2.5, y=-1.0) modulate=Color(r=1.0, g=0.5, b=0.25, a=0.75)"
			+ " size=Vector2(x=120.0, y=40.0) rect=Rect2(position=Vector2(x=0.0, y=0.0), size=Vector2(x=120.0, y=40.0))"
			+ " xf=Transform2D(x=Vector2(x=1.0, y=0.0), y=Vector2(x=0.0, y=1.0), origin=Vector2(x=0.0, y=0.0))", "S",
		"Kotlin read back %s" % math)
	_check(_ledger("S"), "S", "the math case escaped to the boundary")

	# T (P2-5): the newly generated classes on real instances. Kotlin writes through the generated wrappers, the engine
	# answers through its own properties, and Kotlin's read-back has to agree.
	var classes := str(store.call("api_classes"))
	print("API_CLASSES=", classes)
	_check(classes == "sprite=true/Vector2(x=3.0, y=-4.0)/2 zoom=Vector2(x=2.0, y=0.5) monitoring=false button=Go/true"
			+ " layer=7 volume=-6.0 speed=1.5 font=22/3 texture_width=0", "T", "Kotlin read back %s" % classes)
	var sprite = host.get_node_or_null("ProbeSprite")
	_check(sprite is Sprite2D and sprite.flip_h and not sprite.centered and sprite.offset == Vector2(3, -4)
			and sprite.hframes == 4 and sprite.frame == 2, "T", "the engine's Sprite2D reads %s" % str(sprite))
	var camera = host.get_node_or_null("ProbeCamera")
	_check(camera is Camera2D and camera.zoom == Vector2(2, 0.5), "T", "the engine's Camera2D zoom is %s" % str(camera.zoom if camera else null))
	var button = host.get_node_or_null("ProbeButton")
	_check(button is Button and button.text == "Go" and button.toggle_mode, "T", "the engine's Button reads %s" % str(button))
	var layer = host.get_node_or_null("ProbeLayer")
	_check(layer is CanvasLayer and layer.layer == 7, "T", "the engine's CanvasLayer layer is %s" % str(layer.layer if layer else null))
	_check(_ledger("T"), "T", "the classes case escaped to the boundary")

	# U (P2-6): enum arguments and an enum return. The engine's own offset_left/anchor_right show the writes landed.
	var enums := str(store.call("api_enums"))
	print("API_ENUMS=", enums)
	_check(enums == "offset=12.0 error=0 copied=enum-source", "U", "Kotlin read back %s" % enums)
	var enum_panel = host.get_node_or_null("ProbeEnumPanel")
	_check(enum_panel is Control and enum_panel.offset_left == 12.0 and enum_panel.anchor_right == 1.0, "U",
		"the engine's Control reads offset_left=%s anchor_right=%s" % [enum_panel.offset_left if enum_panel else null,
			enum_panel.anchor_right if enum_panel else null])
	_check(_ledger("U"), "U", "the enum case escaped to the boundary")

	# V (P2-7): NodePath and Packed arrays through generated members — the engine sees what Kotlin wrote.
	var packed := str(store.call("api_packed"))
	print("API_PACKED=", packed)
	_check(packed == "neighbor=../ProbeEnumPanel path_ends=true has=true tabs=[10.0, 24.5] colors=[font_color, outline_color]",
		"V", "Kotlin read back %s" % packed)
	var packed_panel = host.get_node_or_null("ProbePackedPanel")
	_check(packed_panel is Control and packed_panel.focus_neighbor_left == NodePath("../ProbeEnumPanel"), "V",
		"the engine's focus_neighbor_left is %s" % str(packed_panel.focus_neighbor_left if packed_panel else null))
	var packed_label = host.get_node_or_null("ProbePackedLabel")
	_check(packed_label is Label and packed_label.tab_stops == PackedFloat32Array([10.0, 24.5]), "V",
		"the engine's tab_stops is %s" % str(packed_label.tab_stops if packed_label else null))
	_check(_ledger("V"), "V", "the packed case escaped to the boundary")

	# W (P2-8): Variant arguments and returns (a meta round trip of six shapes, the engine sees them) and two static
	# binds called with no receiver.
	var variant := str(store.call("api_variant"))
	print("API_VARIANT=", variant)
	var vparts := variant.split(" uid_len=")
	_check(vparts[0] == "n=42:Long d=2.5:Double s=text:String v=Vector2(x=1.0, y=-1.0):Vector2 l=[1, 2, 3]:ArrayList self=true missing=fallback",
		"W", "Kotlin read back %s" % variant)
	_check(variant.ends_with(" tween=5.0") and not variant.contains("uid_len=0 "), "W", "the static calls answered %s" % variant)
	var vholder = host.get_node_or_null("ProbeVariantHolder")
	_check(vholder != null and vholder.get_meta("n") == 42 and vholder.get_meta("v") == Vector2(1, -1)
			and vholder.get_meta("l") == [1, 2, 3] and vholder.get_meta("o") == vholder, "W",
		"the engine's metadata reads %s" % (str(vholder.get_meta_list()) if vholder else "no holder"))
	_check(_ledger("W"), "W", "the variant case escaped to the boundary")

	# X (P2-9): singletons as Kotlin objects, the scene tree, a CharacterBody2D moving, a shape, a Node3D, and a
	# resource loaded through ResourceLoader for an owner. The OS name is compared with GDScript's own answer.
	var single := str(store.call("api_singletons"))
	print("API_SINGLETONS=", single)
	_check(single == ("scale=0.75 frames_ok=true editor=false os=%s ticks_ok=true action=true/false nodes_ok=true root=root" % OS.get_name())
			+ " floor=false collided=false velocity=Vector2(x=30.0, y=0.0) shape=Vector2(x=8.0, y=4.0) spatial=Vector3(x=1.0, y=2.0, z=3.0) icon=true/true/true",
		"X", "Kotlin answered %s" % single)
	_check(Engine.time_scale == 1.0, "X", "the time scale was not restored: %s" % Engine.time_scale)
	var spatial = host.get_node_or_null("ProbeSpatial")
	_check(spatial is Node3D and spatial.position == Vector3(1, 2, 3), "X", "the engine's Node3D reads %s" % str(spatial))
	_check(_ledger("X"), "X", "the singleton case escaped to the boundary")

	# X2 (P5-40): Performance / PhysicsServer2D / RenderingServer from Kotlin, against GDScript's own calls.
	var gd_objects := int(Performance.get_monitor(Performance.OBJECT_COUNT))
	var more := str(store.call("api_more_singletons"))
	print("API_MORE_SINGLETONS=", more, " gdscript_objects=", gd_objects)
	var reported := int(more.get_slice("objects=", 1).get_slice(" ", 0))
	_check(abs(reported - gd_objects) <= 2 and more.ends_with("body=true mode=%d item=true" % PhysicsServer2D.BODY_MODE_KINEMATIC), "X",
		"the singletons answered %s (GDScript counts %d objects)" % [more, gd_objects])

	# X3 (matrix 1.14): TranslationServer / PhysicsServer3D / NavigationServer2D from Kotlin, against GDScript.
	var servers := str(store.call("api_server_singletons"))
	print("API_SERVER_SINGLETONS=", servers)
	# NavigationServer2D queues its commands until its next sync, so an immediate read-back is whatever the engine
	# answers then; GDScript runs the identical sequence and the two must agree.
	var gd_map := NavigationServer2D.map_create()
	NavigationServer2D.map_set_cell_size(gd_map, 4.0)
	NavigationServer2D.map_set_active(gd_map, true)
	var gd_nav := "cell=%s active=%s" % [str(NavigationServer2D.map_get_cell_size(gd_map)), str(NavigationServer2D.map_is_active(gd_map))]
	NavigationServer2D.free_rid(gd_map)
	_check(servers == "locale=%s echo=kotlin-untranslated body=true mode=%d map=true %s"
			% [TranslationServer.get_locale(), PhysicsServer3D.BODY_MODE_RIGID, gd_nav], "X",
		"the server singletons answered %s (GDScript's navigation read: %s)" % [servers, gd_nav])

	# X4 (P5-104, matrix 1.14): Geometry2D / ClassDB / ResourceUID / NavigationServer3D / Marshalls / ThemeDB / XRServer
	# / CameraServer / IP / EngineDebugger from Kotlin, every value against GDScript's answer to the same calls.
	var runtime := str(store.call("api_runtime_singletons"))
	print("API_RUNTIME_SINGLETONS=", runtime)
	var square := PackedVector2Array([Vector2(0, 0), Vector2(4, 0), Vector2(4, 4), Vector2(0, 4)])
	var gd_map3 := NavigationServer3D.map_create()
	NavigationServer3D.map_set_cell_size(gd_map3, 0.5)
	var gd_cell3 := NavigationServer3D.map_get_cell_size(gd_map3)
	NavigationServer3D.free_rid(gd_map3)
	var gd_b64 := Marshalls.utf8_to_base64("kotlin")
	var gd_more := "inside=%s outside=%s node=%s bogus=%s uid=%d nav3d=%s b64=%s back=%s font=%d scale=%s xr=%d monitoring=%s addresses=%d debugger=%s" % [
		str(Geometry2D.is_point_in_polygon(Vector2(1, 1), square)), str(Geometry2D.is_point_in_polygon(Vector2(9, 1), square)),
		str(ClassDB.class_exists("Node")), str(ClassDB.class_exists("NoSuchKotlinClass")), ResourceUID.text_to_id("uid://not_a_uid"),
		str(gd_cell3), gd_b64, Marshalls.base64_to_utf8(gd_b64), ThemeDB.fallback_font_size, str(XRServer.world_scale),
		XRServer.get_interface_count(), str(CameraServer.monitoring_feeds), IP.get_local_addresses().size(), str(EngineDebugger.is_active())]
	_check(runtime == gd_more and runtime.begins_with("inside=true outside=false node=true bogus=false "), "X",
		"the P5-104 singletons answered %s, GDScript %s" % [runtime, gd_more])

	# X5 (P5-117, matrix 1.14): WorkerThreadPool.add_task with a Kotlin Callable — run once on a pool thread, waited OK.
	var pool := str(store.call("api_worker_pool"))
	print("API_WORKER_POOL=", pool)
	_check(pool == "runs=1 waited=true off_main=true released=true", "X", "the worker pool answered %s" % pool)

	# X6 (P5-128, matrix 1.2/1.3): newly generated game classes from Kotlin, against GDScript's identical calls.
	var game := str(store.call("api_game_classes"))
	print("API_GAME_CLASSES=", game)
	var gd_image := Image.create(4, 2, false, Image.FORMAT_RGBA8)
	gd_image.fill(Color(0, 1, 0, 1))
	var gd_curve := Curve2D.new()
	gd_curve.add_point(Vector2(0, 0))
	gd_curve.add_point(Vector2(3, 4))
	var gd_ray := RayCast2D.new()
	var gd_game := "pixel=%s tex=%d curve=%s gradient=%s style=%s line=2 ray=%s/10.0 marker=2.5 agent=12.0" % [
		str(gd_image.get_pixel(1, 1).g), ImageTexture.create_from_image(gd_image).get_width(), str(gd_curve.get_baked_length()),
		str(Gradient.new().sample(0.5).r), str(0.75), str(gd_ray.target_position.y)]
	gd_ray.free()
	_check(game == gd_game, "X", "the P5-128 classes answered %s, GDScript %s" % [game, gd_game])

	# X7 (P5-136, matrix 1.2/1.3): classes of the bulk batch from Kotlin, against GDScript's identical calls.
	var bulk := str(store.call("api_bulk_classes"))
	print("API_BULK_CLASSES=", bulk)
	var gd_noise := FastNoiseLite.new()
	gd_noise.seed = 7
	var gd_astar := AStar2D.new()
	gd_astar.add_point(1, Vector2(0, 0))
	gd_astar.add_point(2, Vector2(1, 0))
	gd_astar.add_point(3, Vector2(2, 0))
	gd_astar.connect_points(1, 2)
	gd_astar.connect_points(2, 3)
	var gd_path: Array = Array(gd_astar.get_id_path(1, 3)).map(func(i): return str(i))
	var gd_bulk := "noise=%s path=%s group=%s json=%s lines=3 arm=4.5 decal=3.0 bones=2" % [
		str(roundi(gd_noise.get_noise_2d(1.5, 2.5) * 1e6)), "+".join(gd_path), RegEx.create_from_string("(\\d+)-(\\w+)").search("id 42-answer").get_string(2),
		JSON.stringify({"k": 1})]
	_check(bulk == gd_bulk, "X", "the bulk-batch classes answered %s, GDScript %s" % [bulk, gd_bulk])

	# X8 (P5-137): container arguments of generated members, against GDScript's identical calls.
	var containers := str(store.call("api_container_arguments"))
	print("API_CONTAINER_ARGUMENTS=", containers)
	var gd_containers := "unix=%d excluded=1/true prefixes=2 text=via callv" % Time.get_unix_time_from_datetime_dict(
		{"year": 2026, "month": 11, "day": 6, "hour": 12, "minute": 0, "second": 0})
	_check(containers == gd_containers, "X", "the container arguments answered %s, GDScript %s" % [containers, gd_containers])

	# X9 (P5-144): container properties written from Kotlin and read back by GDScript's own getters, a Dictionary
	# GDScript wrote read from Kotlin, a read-only Dictionary, a refused non-String key, and a wrongly typed element
	# compared with the same write from GDScript.
	var c_label := Label.new()
	var c_control := Control.new()
	var c_query := PhysicsRayQueryParameters2D.new()
	var c_code := CodeEdit.new()
	add_child(c_label)
	add_child(c_control)
	add_child(c_code)
	c_code.auto_brace_completion_pairs = {"(": ")", "[": "]"}
	var c_body := PhysicsServer2D.body_create()
	var c_props := str(store.call("api_container_properties", c_label.get_instance_id(), c_control.get_instance_id(),
		c_query.get_instance_id(), c_code.get_instance_id(), c_body))
	print("API_CONTAINER_PROPERTIES=", c_props)
	_check(c_props == "options=[en, 3] nodes=[../Peer, Child] exclude=1/true pairs_before=(,[ pairs_after=<> refused=true names=num=2,word=1",
		"X", "the container properties answered %s" % c_props)
	_check(c_label.structured_text_bidi_override_options == ["en", 3], "X", "GDScript reads the bidi options as %s" % str(c_label.structured_text_bidi_override_options))
	_check(c_control.accessibility_controls_nodes == [NodePath("../Peer"), NodePath("Child")], "X", "GDScript reads the nodes as %s" % str(c_control.accessibility_controls_nodes))
	_check(c_query.exclude == [c_body], "X", "GDScript reads the exclusions as %s" % str(c_query.exclude))
	_check(c_code.auto_brace_completion_pairs == {"<": ">"}, "X", "GDScript reads the pairs as %s (the refused write must not have landed)" % str(c_code.auto_brace_completion_pairs))
	var wrong := str(store.call("api_container_wrong_element", c_query.get_instance_id()))
	var gd_query := PhysicsRayQueryParameters2D.new()
	gd_query.exclude = [c_body]
	gd_query.set("exclude", ["not-a-rid"])
	print("API_CONTAINER_WRONG kotlin=", wrong, " gdscript=", gd_query.exclude)
	_check(wrong == "exclude=%d" % gd_query.exclude.size(), "X",
		"a wrongly typed element: Kotlin %s, GDScript %s" % [wrong, str(gd_query.exclude)])
	PhysicsServer2D.free_rid(c_body)
	for node in [c_label, c_control, c_code]:
		node.free()

	# X10 (P5-145): reference counted properties through the generated accessors — set, owned read, clear with null —
	# checked by the engine's own getters, and a weakref showing the texture dies once the sprite lets go of it.
	var r_sprite := Sprite2D.new()
	var r_mesh := MeshInstance3D.new()
	add_child(r_sprite)
	add_child(r_mesh)
	var r_answer := str(store.call("api_refcounted_properties", r_sprite.get_instance_id(), r_mesh.get_instance_id()))
	print("API_REFCOUNTED_PROPERTIES=", r_answer)
	_check(r_answer == "texture=8x4 owns=true same=true mesh_set=true mesh_cleared=true", "X", "the refcounted accessors answered %s" % r_answer)
	_check(r_sprite.texture is PlaceholderTexture2D and r_sprite.texture.get_size() == Vector2(8, 4) and r_mesh.mesh == null,
		"X", "GDScript reads texture %s and mesh %s" % [str(r_sprite.texture), str(r_mesh.mesh)])
	var r_weak: WeakRef = weakref(r_sprite.texture)
	var r_cleared := str(store.call("api_refcounted_clear", r_sprite.get_instance_id()))
	await get_tree().process_frame
	print("API_REFCOUNTED_CLEAR=", r_cleared, " texture=", r_sprite.texture, " weak=", r_weak.get_ref())
	_check(r_cleared == "cleared=true" and r_sprite.texture == null and r_weak.get_ref() == null, "X",
		"clearing from Kotlin left texture %s, weakref %s" % [str(r_sprite.texture), str(r_weak.get_ref())])
	r_sprite.free()
	r_mesh.free()

	# X11 (P5-150): typed arrays of reference counted elements — written, owned reads released, replaced, cleared — read
	# back by GDScript, with the replaced and cleared elements gone (nothing on the Kotlin side kept them), a refused
	# write leaving the array as it was, and a wrongly classed element refusing the whole owned read with no lease left.
	var a_font := FontVariation.new()
	var a_shortcut := Shortcut.new()
	var a_before := _probe()
	var a_answer := str(store.call("api_refcounted_arrays", a_font.get_instance_id(), a_shortcut.get_instance_id()))
	var a_after := _probe()
	x11_dead_named = _value(a_after, "obj_gone=") - _value(a_before, "obj_gone=")
	x11_refused = _value(a_after, "api_call_refused=") - _value(a_before, "api_call_refused=")
	_check(x11_dead_named == 1.0 and x11_refused == 1.0, "X", "the refused write moved obj_gone by %s and api_call_refused by %s, not 1 each" % [x11_dead_named, x11_refused])
	print("API_REFCOUNTED_ARRAYS=", a_answer)
	var a_ids := a_answer.get_slice("ids=", 1).get_slice(" ", 0).split(",")
	await get_tree().process_frame
	_check(a_answer.begins_with("fallbacks=true replaced=true ") and a_answer.ends_with(" keys=[%d, %d] refused_write=true kept=[%d, %d]" % [KEY_A, KEY_B, KEY_A, KEY_B]),
		"X", "the refcounted arrays answered %s" % a_answer)
	_check(a_font.fallbacks.size() == 1 and a_font.fallbacks[0].get_instance_id() == int(a_ids[2]) and not is_instance_id_valid(int(a_ids[0]))
			and not is_instance_id_valid(int(a_ids[1])), "X", "after the replacement GDScript reads %s (first two alive: %s/%s)"
			% [str(a_font.fallbacks), is_instance_id_valid(int(a_ids[0])), is_instance_id_valid(int(a_ids[1]))])
	_check(a_shortcut.events.size() == 2 and a_shortcut.events[0].keycode == KEY_A and a_shortcut.events[1].keycode == KEY_B,
		"X", "GDScript reads the events as %s" % str(a_shortcut.events))
	var a_cleared := str(store.call("api_refcounted_arrays_clear", a_font.get_instance_id()))
	await get_tree().process_frame
	_check(a_cleared == "cleared=0" and a_font.fallbacks.is_empty() and not is_instance_id_valid(int(a_ids[2])), "X",
		"clearing answered %s, GDScript reads %s, last element alive=%s" % [a_cleared, str(a_font.fallbacks), is_instance_id_valid(int(a_ids[2]))])
	var a_key := InputEventKey.new()
	a_shortcut.events = [a_key, Resource.new()]
	var a_refs_before := a_key.get_reference_count()
	var a_wrong := str(store.call("api_refcounted_arrays_wrong", a_shortcut.get_instance_id()))
	print("API_REFCOUNTED_ARRAYS_WRONG=", a_wrong, " refs=", a_refs_before, "->", a_key.get_reference_count())
	_check(a_wrong == "refused=true named=true" and a_key.get_reference_count() == a_refs_before, "X",
		"a wrongly classed element answered %s and left the first element's references at %d (was %d)" % [a_wrong, a_key.get_reference_count(), a_refs_before])

	# X12 (P5-155): Object and Callable answers under an owner — present, empty, expired, held, replaced, released —
	# each compared with the engine's own state, and the held-Callable and owned-reference ledgers balanced afterwards.
	var o_wall := StaticBody2D.new()
	o_wall.position = Vector2(100, 0)
	var o_wall_shape := CollisionShape2D.new()
	var o_rect := RectangleShape2D.new()
	o_rect.size = Vector2(20, 100)
	o_wall_shape.shape = o_rect
	o_wall.add_child(o_wall_shape)
	add_child(o_wall)
	var o_ray := RayCast2D.new()
	o_ray.target_position = Vector2(300, 0)
	add_child(o_ray)
	var o_body := StaticBody2D.new()
	add_child(o_body)
	var o_resource := Resource.new()
	var o_owner_id := o_body.create_shape_owner(o_resource)
	for i in 3:
		await get_tree().physics_frame
	var o_ledger_before := _probe()
	var o_refs_before := o_resource.get_reference_count()
	var o_answer := str(store.call("api_object_returns", o_ray.get_instance_id(), o_wall.get_instance_id(), o_body.get_instance_id(), o_owner_id))
	print("API_OBJECT_RETURNS=", o_answer, " resource_refs=", o_refs_before, "->", o_resource.get_reference_count())
	_check(o_answer == "hit=true singleton=true owner_owned=true owner_released=true" and o_resource.get_reference_count() == o_refs_before,
		"X", "the Object answers read %s (resource references %d -> %d)" % [o_answer, o_refs_before, o_resource.get_reference_count()])
	o_wall.free()
	for i in 3:
		await get_tree().physics_frame
	var o_expired := str(store.call("api_object_expired", o_ray.get_instance_id()))
	print("API_OBJECT_EXPIRED=", o_expired, " engine=", o_ray.get_collider())
	_check(o_expired == "stale_refused=true now=null" and o_ray.get_collider() == null, "X", "after the collider was freed Kotlin read %s" % o_expired)
	var c_spawner := MultiplayerSpawner.new()
	add_child(c_spawner)
	var c_calls := []
	var c_empty := str(store.call("api_callable_returns", c_spawner.get_instance_id(), 0))
	c_spawner.spawn_function = func(data): c_calls.append("old:%s" % data)
	var c_held := str(store.call("api_callable_returns", c_spawner.get_instance_id(), 1))
	c_spawner.spawn_function = func(data): c_calls.append("new:%s" % data)
	var c_replaced := str(store.call("api_callable_returns", c_spawner.get_instance_id(), 2))
	var c_target := Node.new()
	c_spawner.spawn_function = Callable(c_target, "get_name")
	var c_kept := str(store.call("api_callable_returns", c_spawner.get_instance_id(), 3))
	c_target.free()
	var c_expired := str(store.call("api_callable_returns", c_spawner.get_instance_id(), 4))
	var o_ledger_after := _probe()
	print("API_CALLABLE_RETURNS=", c_empty, " | ", c_held, " | ", c_replaced, " | ", c_kept, " | ", c_expired, " calls=", c_calls)
	_check(c_empty == "empty=true" and c_held == "held=true ran=true valid=true" and c_replaced == "old_ran=true new_ran=true fresh_released=true"
			and c_kept == "kept=true" and c_expired == "expired_valid=false released=true again=false", "X",
		"the Callable answers read %s | %s | %s | %s | %s" % [c_empty, c_held, c_replaced, c_kept, c_expired])
	_check(c_calls == ["old:21", "old:5", "new:5"], "X", "the held and fresh copies called %s" % str(c_calls))
	for key in ["cb_held_live=", "owned_live="]:
		_check(_value(o_ledger_after, key) == _value(o_ledger_before, key), "X", "%s moved %s -> %s across X12" % [key, _value(o_ledger_before, key), _value(o_ledger_after, key)])
	o_ray.free()
	o_body.free()
	c_spawner.free()

	# X13 (P5-156): vararg binds from Kotlin, compared with the engine's state and with GDScript's own call errors.
	var v_label := Label.new()
	var v_holder := Node.new()
	for i in 3:
		v_holder.add_child(Node.new())
	add_child(v_label)
	add_child(v_holder)
	var v_group := []
	for i in 2:
		var member := Label.new()
		member.add_to_group("kotlin_x13")
		add_child(member)
		v_group.append(member)
	var v_answer := str(store.call("api_vararg", v_label.get_instance_id(), v_holder.get_instance_id()))
	print("API_VARARG=", v_answer)
	_check(v_answer.begins_with("read=via vararg children=3 now=via vararg made=[3, \"four\"] ") or v_answer.begins_with("read=via vararg children=3 now=via vararg made=[3, four] "),
		"X", "the vararg calls answered %s" % v_answer)
	# The two failing calls answer the engine's own call errors (GDExtensionCallErrorType: INVALID_METHOD = 1,
	# TOO_FEW_ARGUMENTS = 4); the engine agrees there is no such method, and the reference counted `new()` answer is
	# refused by name while it is alive (P5-156 moved that check inside the call).
	# On a release template the short call is not attempted (the engine's inner arity check is DEBUG-only: it would trap,
	# for GDScript as for Kotlin), so it answers `R`.
	var v_short := "4" if OS.is_debug_build() else "R"
	_check(v_answer.ends_with(" unknown=1 short=%s ref_refused=true" % v_short) and not v_label.has_method("no_such_method"), "X",
		"the failing vararg calls answered %s" % v_answer)
	await get_tree().process_frame
	_check(v_label.text == "deferred" and v_group.all(func(m): return m.text == "grouped"), "X",
		"after a frame the deferred and grouped calls left %s / %s" % [v_label.text, str(v_group.map(func(m): return m.text))])
	v_label.free()
	v_holder.free()
	for member in v_group:
		member.free()

	# X14 (P5-164): editor API outside the editor — refused by name, exactly once. Recorded beside it: whether the engine
	# names an editor singleton here (a tools build running a game does, with no object behind it — the Kotlin object
	# resolved id 0) and whether the classes are registered at all (a tools build yes, an export template no).
	var e_before := _probe()
	var e_answer := str(store.call("api_editor_boundary"))
	var e_after := _probe()
	print("API_EDITOR_BOUNDARY=", e_answer, " has_singleton=", Engine.has_singleton("EditorInterface"), " class_registered=",
		ClassDB.class_exists("EditorInterface"), " editor_hint=", Engine.is_editor_hint(), " refused_count=",
		_value(e_after, "api_editor_refused=") - _value(e_before, "api_editor_refused="))
	_check(e_answer == "singleton=0 refused=true" and _value(e_after, "api_editor_refused=") - _value(e_before, "api_editor_refused=") == 1.0
			and not Engine.is_editor_hint(),
		"X", "the editor surface outside the editor answered %s" % e_answer)

	var grid_editor_absent: bool = store.call("api_grid_map_editor_boundary") == true
	var grid_replace_absent: bool = store.call("api_grid_map_replace_boundary") == true
	print("API_GRID_MAP_EDITOR_BOUNDARY absent=", grid_editor_absent, " replace_refused=", grid_replace_absent)
	_check(grid_editor_absent, "X", "GridMap editor lookup exposed a plugin to a game process")
	_check(grid_replace_absent, "X", "GridMap replacement did not refuse a game process by name")

	# P5-343 — other native plugins in the same process, judged only by the engine's own bookkeeping: the manager lists
	# the extension manifests it loaded — a project's own GDExtensions sit in that same list — each path once
	# (gdextension_manager.cpp:157 keys the map by path, :243-249 reads the keys back), and asking for a path it already
	# lists is answered before the library is opened (:135-137). GDScript reads the same list and repeats the same
	# request through its own call on the singleton, so neither side is trusting the other's private registry.
	var coexist := str(store.call("api_extension_coexistence"))
	# Resolved dynamically rather than by name: an export template built without extension support has no such
	# singleton, and a GDScript that cannot even parse would take this whole probe file down with it.
	var gd_manager: Object = Engine.get_singleton("GDExtensionManager") if Engine.has_singleton("GDExtensionManager") else null
	var gd_paths = []
	if gd_manager != null:
		gd_paths = gd_manager.call("get_loaded_extensions")
	var gd_ours := ""
	for gd_loaded in gd_paths:
		if gd_loaded.ends_with("godot_kotlin.gdextension"):
			gd_ours = gd_loaded
	# LOAD_STATUS_ALREADY_LOADED, the dump's own integer for it (core/extension/gdextension_manager.h).
	var already := 2
	var gd_repeat := -1
	if gd_ours != "":
		gd_repeat = int(gd_manager.call("load_extension", gd_ours))
	print("API_EXTENSION_COEXISTENCE=", coexist, " gd_count=", gd_paths.size(), " gd_ours=", gd_ours != "",
		" gd_repeat=", gd_repeat)
	_check(coexist.contains("clean=true") and int(_value(coexist, "count=")) == gd_paths.size()
			and (_token(coexist, "ours=") == "true") == (gd_ours != "")
			and int(_value(coexist, "repeat=")) == gd_repeat and gd_repeat == (already if gd_ours != "" else -1)
			and int(_value(coexist, "others=")) == gd_paths.size() - (1 if gd_ours != "" else 0)
			and Engine.has_singleton("GDExtensionManager") != coexist.contains("no-manager=true"),
		"X", "extension coexistence answered %s with gd_count=%d gd_ours=%s gd_repeat=%d" % [coexist, gd_paths.size(), str(gd_ours != ""), gd_repeat])

	var static_before := _value(_probe(), "api_editor_refused=")
	var static_refused: Variant = store.call("api_editor_static_boundary")
	_check(static_refused == true and _value(_probe(), "api_editor_refused=") == static_before + 1, "X",
		"editor static call must be refused outside an editor session")

	# X15 (P5-169): the Kotlin EditorPlugin outside the editor. The plugin script loads (it is in the registry) and the
	# engine knows its base; whether EditorPlugin exists depends on the binary, and Kotlin's calls are refused either way.
	var p_script = load("res://scripts/kotlin_plugin_probe.kt")
	var p_class := ClassDB.class_exists("EditorPlugin")
	var p_target := Node.new()
	add_child(p_target)
	var p_before := _probe()
	var p_answer := str(store.call("api_plugin_boundary", p_target.get_instance_id()))
	var p_refused := _value(_probe(), "api_editor_refused=") - _value(p_before, "api_editor_refused=")
	var p_can := ClassDB.can_instantiate("EditorPlugin") if p_class else false  # asking about an unregistered class prints an engine error
	print("API_PLUGIN_BOUNDARY=", p_answer, " script_loaded=", p_script != null, " base=", p_script.get_instance_base_type() if p_script != null else "-",
		" class_registered=", p_class, " engine_can_instantiate=", p_can, " refused_count=", p_refused)
	_check(p_script != null and p_script.get_instance_base_type() == &"EditorPlugin", "X", "the plugin script did not load with its base: %s" % str(p_script))
	# P5-171/172/174/177/178/181/188/189/197/198/201/202 — the other Kotlin editor plugins and the objects they register load with their editor bases too.
	for pair in [["kotlin_main_screen_probe.kt", &"EditorPlugin"], ["kotlin_inspector_host.kt", &"EditorPlugin"], ["kotlin_inspector_probe.kt", &"EditorInspectorPlugin"], ["kotlin_pipeline_host.kt", &"EditorPlugin"], ["kotlin_import_plugin.kt", &"EditorImportPlugin"], ["kotlin_export_plugin.kt", &"EditorExportPlugin"], ["kotlin_custom_export_platform_host.kt", &"EditorPlugin"], ["kotlin_custom_export_platform.kt", &"EditorExportPlatformExtension"], ["kotlin_gizmo_host.kt", &"EditorPlugin"], ["kotlin_gizmo_plugin.kt", &"EditorNode3DGizmoPlugin"], ["kotlin_debugger_host.kt", &"EditorPlugin"], ["kotlin_debugger_plugin.kt", &"EditorDebuggerPlugin"], ["kotlin_translation_host.kt", &"EditorPlugin"], ["kotlin_translation_parser.kt", &"EditorTranslationParserPlugin"], ["kotlin_scene_importer_host.kt", &"EditorPlugin"], ["kotlin_scene_importer.kt", &"EditorSceneFormatImporter"], ["kotlin_converter_host.kt", &"EditorPlugin"], ["kotlin_resource_converter.kt", &"EditorResourceConversionPlugin"], ["kotlin_preview_generator.kt", &"EditorResourcePreviewGenerator"], ["kotlin_post_import_host.kt", &"EditorPlugin"], ["kotlin_post_import_plugin.kt", &"EditorScenePostImportPlugin"], ["kotlin_post_import_script.kt", &"EditorScenePostImport"], ["kotlin_context_menu_host.kt", &"EditorPlugin"], ["kotlin_context_menu.kt", &"EditorContextMenuPlugin"], ["kotlin_editor_script.kt", &"EditorScript"], ["kotlin_syntax_highlighter_host.kt", &"EditorPlugin"], ["kotlin_syntax_highlighter.kt", &"EditorSyntaxHighlighter"], ["kotlin_tooltip_host.kt", &"EditorPlugin"], ["kotlin_tooltip.kt", &"EditorResourceTooltipPlugin"]]:
		var other_script = load("res://scripts/" + pair[0])
		_check(other_script != null and other_script.get_instance_base_type() == pair[1], "X", "%s did not load with base %s" % [pair[0], pair[1]])
	_check(p_answer == "call_refused=true" and p_refused == 1.0 and not p_can, "X",
		"the EditorPlugin boundary answered %s (refusals %s, engine can_instantiate %s)" % [p_answer, p_refused, p_can])
	for editor_class in [&"EditorSyntaxHighlighter", &"ScriptEditor", &"EditorResourcePreview", &"EditorResourcePreviewGenerator"]:
		var registered := ClassDB.class_exists(editor_class)
		_check(registered == p_class and (not registered or not ClassDB.can_instantiate(editor_class)), "X",
			"%s must have the same editor-only class boundary as EditorPlugin" % editor_class)
	for editor_class in [&"EditorExportPlatform", &"EditorExportPreset", &"EditorExportPlatformExtension",
			&"ScriptEditorBase", &"GDScriptSyntaxHighlighter", &"EditorInspector", &"EditorProperty", &"EditorFileDialog",
			&"EditorResourcePicker", &"EditorCommandPalette", &"ScriptCreateDialog", &"EditorFeatureProfile", &"EditorSpinSlider"]:
		_check(ClassDB.class_exists(editor_class) == p_class, "X", "%s must remain editor-only" % editor_class)
	p_target.free()

	_indexed_properties_and_engine_constraints()
	await _property_channel()
	await _accessor_types()
	await _accessor_methods()
	await _canvas_item_members()
	await _refcounted_properties()
	await _unknown_class_properties()
	await _array_key_dictionary()
	await _physics_server_registration()
	_packed_engine_rows()
	_typed_array_engine_rows()
	_typed_engine_dictionaries()
	await _typed_array_elements()
	await _typed_array_containers()
	await _typed_array_shape()
	_graph_connections()
	_mesh_lod_virtual()
	await _owned_mesh_after_clear()
	await _owned_signal_tweener()

	# Y (P2-14): generated enum constants, each compared with the engine's own named constant.
	var consts := str(store.call("api_enum_constants"))
	print("API_ENUMS_NAMED=", consts)
	_check(consts == "side_right=%d key_a=%d key_0=%d mouse_left=%d focus_all=%d preset_full=%d process_always=%d cache_ignore=%d error_ok=%d ok_is_zero=true kotlin_error=still kotlin.Error"
			% [SIDE_RIGHT, KEY_A, KEY_0, MOUSE_BUTTON_LEFT, Control.FOCUS_ALL, Control.PRESET_FULL_RECT, Node.PROCESS_MODE_ALWAYS,
				ResourceLoader.CACHE_MODE_IGNORE, OK], "Y", "Kotlin's constants read %s" % consts)

	# Y2 (P5-29): typed enums — bitfield operations and a typed property write, against GDScript's own constants.
	var typed_label := Label.new()
	add_child(typed_label)
	var typed := str(store.call("api_typed_enums", typed_label.get_instance_id()))
	print("API_ENUMS_TYPED=", typed)
	_check(typed == "mask=%d has_left=true has_middle=false and=%d side=%d equal=true align_back=true"
			% [MOUSE_BUTTON_MASK_LEFT | MOUSE_BUTTON_MASK_RIGHT, MOUSE_BUTTON_MASK_RIGHT, SIDE_BOTTOM], "Y", "the typed enums read %s" % typed)
	_check(typed_label.horizontal_alignment == HORIZONTAL_ALIGNMENT_RIGHT, "Y", "the typed write reached the engine as %d" % typed_label.horizontal_alignment)
	typed_label.free()

	# Y3 (matrix 1.12): an enum of a class outside the generated surface (TextServer) is typed in Kotlin.
	var foreign_label := Label.new()
	add_child(foreign_label)
	var foreign := str(store.call("api_foreign_enums", foreign_label.get_instance_id()))
	print("API_ENUMS_FOREIGN=", foreign)
	_check(foreign == "autowrap=%d typed=true overrun=%d" % [TextServer.AUTOWRAP_WORD_SMART, TextServer.OVERRUN_TRIM_ELLIPSIS], "Y",
		"the foreign enums read %s" % foreign)
	_check(foreign_label.autowrap_mode == TextServer.AUTOWRAP_WORD_SMART and foreign_label.text_overrun_behavior == TextServer.OVERRUN_TRIM_ELLIPSIS,
		"Y", "the typed writes reached the engine as %d / %d" % [foreign_label.autowrap_mode, foreign_label.text_overrun_behavior])
	foreign_label.free()

	# Z (P2-15): RID — the id Kotlin reads is the engine's for the same node, survives a Variant, and round-trips
	# through a script method parameter and return.
	var rid_text := str(store.call("api_rid"))
	print("API_RID=", rid_text)
	var rid_label = host.get_node_or_null("ProbeRidLabel")
	var engine_rid: RID = rid_label.get_canvas_item() if rid_label else RID()
	_check(rid_text == "valid=true id=%d meta_same=true" % engine_rid.get_id(), "Z", "Kotlin read %s, the engine's id is %d" % [rid_text, engine_rid.get_id()])
	var echoed = store.call("api_rid_echo", engine_rid)
	_check(typeof(echoed) == TYPE_RID and echoed == engine_rid, "Z", "the RID echo answered %s" % str(echoed))

	# R (P2-3): a reference counted return from a generated call. `Resource.duplicate(owner)` hands back an owning
	# wrapper — one reference, taken before the engine's returned Variant died — so the copy survives into a later
	# frame, and releasing it is what frees it.
	var before_r := _probe()
	var made := str(store.call("api_duplicate", "dup-source"))
	_check(made == "copy_name=dup-source distinct=true owns=true refs=1", "R", "duplicate answered %s" % made)
	_check(_value(_probe(), "api_owned_return=") - _value(before_r, "api_owned_return=") == 1.0, "R",
		"the owned-return path did not run exactly once: %s" % _probe())
	await get_tree().process_frame
	await get_tree().process_frame
	var later := str(store.call("api_duplicate_later"))
	_check(later == "alive=true name=dup-source refs=1", "R", "two frames later the copy reads %s" % later)
	var released := str(store.call("api_duplicate_release"))
	_check(released == "died=true alive=false again=false", "R", "releasing the copy answered %s" % released)
	var after_r := _probe()
	_check(_value(after_r, "owned_open=") - _value(before_r, "owned_open=") ==
			_value(after_r, "owned_released=") - _value(before_r, "owned_released="), "R",
		"the case's owned references did not all close: %s" % after_r)
	_check(_ledger("R"), "R", "the duplicate case escaped to the boundary")

	# L: give everything back and read the ledger at rest.
	for who in ["ProbeTimer", "ProbeLabel", "ProbePanel", "branch", "ProbeWrongTimer", "ProbeObject",
			"ProbeFlagTimer1", "ProbeFlagTimer2", "ProbeSlotLabel", "ProbeSlotTimer", "ProbeMathLabel",
			"ProbeSprite", "ProbeCamera", "ProbeArea", "ProbeButton", "ProbeLayer", "ProbeAudio", "ProbeAnim",
			"ProbeEnumPanel", "ProbePackedPanel", "ProbePackedLabel", "ProbeVariantHolder",
			"ProbeBody", "ProbeSpatial", "ProbeRidLabel"]:
		_free_child(who)
	await get_tree().process_frame
	var tail_before := _probe()
	# Freeing a node must not name a dead object: every child here is still alive when `free()` is called, and a
	# wrapper that read its id *after* the engine destroyed it would land in `obj_gone`.
	# (X11's one deliberate dead-wrapper write is the single accounted exception.)
	_check(_value(tail_before, "obj_gone=") == x11_dead_named, "L",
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
	_check(_value(tail, "obj_gone=") == x11_dead_named, "L",
		"a dead object was named after the host went away: %s" % tail)
	# Nothing in this generated surface has an argument the boundary cannot write, so a refusal *before* the engine
	# is called would mean the table declares a shape the callers do not implement. The assertion is the exact sum of
	# the two deliberate refusals — X11's accessor write and X20's property write, both naming a wrapper whose object
	# is already gone — so any unexpected refusal still fails it. A future type family that lands in the generator
	# without a writer is what would move it.
	_check(_value(tail, "api_call_refused=") == x11_refused + x20_dead_refused, "L", "a generated call refused to write an argument: %s" % tail)
	_check(_value(tail, "owned_open=") == _value(tail, "owned_released=") + _value(tail, "owned_dropped_on_free="),
		"L", "an owned reference never closed: %s" % tail)
	# The two slot cells that must never move, asserted on the tail rather than only per case, so a run that moved
	# one and moved it back cannot pass — the same shape as `boundary=` above. `slot_alloc` is deliberately *not*
	# compared with `slot_destroyed` here: a writer that refuses before it reaches a slot (`variantWriteString`
	# answering false because a constructor proc is missing) leaves storage nothing constructed, and unconstructed
	# storage inside a `memScoped` frame needs no release, so alloc may legitimately outrun destroyed. What must
	# never happen is releasing something that was never constructed, or releasing one slot twice.
	_check(_value(tail, "slot_destroy_skipped=") == 0.0, "L",
		"a Variant slot nothing constructed was released: %s" % tail)
	_check(_value(tail, "slot_destroy_repeat=") == 0.0, "L",
		"a Variant slot was released twice: %s" % tail)
	# The return slot's own cell, on the tail for the same reason: `slot_destroy_skipped` is process-wide, and a
	# refusal that dragged the engine's diagnostic path in with it spends slots of its own, so the cell that says
	# "no generated call ever released an unconstructed return slot" has to be counted over return slots alone.
	_check(_value(tail, "slot_return_unconstructed=") == 0.0, "L",
		"a generated return slot was released unconstructed: %s" % tail)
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

## The six Variant-slot counters, read process-wide. `skipped`, `repeat` and `ret_unconstructed` are the three that
## must stay 0 everywhere; `alloc` and `destroyed` are only comparable as a bracket over a whole block, because one
## `store.call(...)` from GDScript spends on the order of a hundred slots in the dispatch path before `callGenerated`
## carves its one return slot. Per-call attribution is [_slot_call]'s job, taken inside Kotlin.
func _slots(case: String) -> Dictionary:
	var state := _probe()
	# Guarded because `_value` answers -1.0 for a key it cannot find: against a binary built before the ledger
	# existed, every delta below would come out 0.0 and every M assertion would pass without measuring anything.
	_check(state.contains("slot_return_unconstructed="), case,
		"the running binary reports no Variant-slot ledger: %s" % state)
	var snapshot := {
		"alloc": _value(state, "slot_alloc="),
		"destroyed": _value(state, "slot_destroyed="),
		"skipped": _value(state, "slot_destroy_skipped="),
		"repeat": _value(state, "slot_destroy_repeat="),
		"ret": _value(state, "slot_return_carved="),
		"ret_unconstructed": _value(state, "slot_return_unconstructed="),
	}
	print("API_SLOTS ", case, " alloc=", snapshot.alloc, " destroyed=", snapshot.destroyed,
		" skipped=", snapshot.skipped, " repeat=", snapshot.repeat,
		" ret=", snapshot.ret, " ret_unconstructed=", snapshot.ret_unconstructed)
	_check(snapshot.skipped == 0.0, case, "a Variant slot nothing constructed was released: %s" % state)
	_check(snapshot.repeat == 0.0, case, "a Variant slot was released twice: %s" % state)
	_check(snapshot.ret_unconstructed == 0.0, case,
		"a generated return slot was released unconstructed: %s" % state)
	return snapshot

## One measured generated call. `api_store.kt`'s `measured` appends
## ` slots=carved/released/skipped/repeated ret=returnCarved/returnUnconstructed` for the single `EngineCall` it
## wrapped; this checks the four invariants that hold for *every* call, prints the pair as an `API_SLOT_CALL` marker
## for `dev.py` to re-derive, and answers a dictionary holding the six numbers plus the call's own text with the
## suffix stripped so the case can still assert what the call said.
##
## The four invariants are here rather than per case because they are the ones a case could not honestly waive:
## nothing unconstructed was released, nothing was released twice, no return slot was released unconstructed, and
## every slot the call carved it also released. What each case adds on top is its own `ret` — and only where the
## process-wide `carved` is itself pinnable, its `carved` too. `slot_stale_hash` is the case that cannot pin
## `carved`: the engine answers a hash it does not have with an `ERR_PRINT`, `_err_print_error` asks every language
## for its backtrace, and this binding's `debug_*` virtuals carve nine slots of their own getting there. Those nine
## are all constructed and released, and none is a return slot, so `ret=0/0` is the claim and `carved == released`
## is the check that the diagnostic path did not leak.
func _slot_call(case: String, answer: String) -> Dictionary:
	const marker := " slots="
	var missing := {"answer": answer, "carved": -1.0, "released": -1.0, "skipped": -1.0, "repeat": -1.0,
		"ret": -1.0, "ret_unconstructed": -1.0}
	var at := answer.find(marker)
	# Guarded for the same reason `_slots` is: without the suffix there is nothing to compare, and an assertion built
	# on a missing key would pass against an older binary.
	_check(at >= 0, case, "the measured call reported no slot accounting: %s" % answer)
	if at < 0:
		return missing
	var cells := answer.substr(at + marker.length()).split(" ")
	if cells.size() != 2:
		_check(false, case, "the slot accounting is not `slots=… ret=…`: %s" % answer)
		return missing
	var slots := cells[0].split("/")
	var ret := cells[1].substr(len("ret=")).split("/")
	if slots.size() != 4 or ret.size() != 2:
		_check(false, case, "the slot accounting is not four cells and two: %s" % answer)
		return missing
	var measured := {
		"answer": answer.substr(0, at),
		"carved": float(slots[0]),
		"released": float(slots[1]),
		"skipped": float(slots[2]),
		"repeat": float(slots[3]),
		"ret": float(ret[0]),
		"ret_unconstructed": float(ret[1]),
	}
	print("API_SLOT_CALL ", case, " slots=", cells[0], " ret=", ret[0], "/", ret[1], " answer=", measured.answer)
	_check(measured.skipped == 0.0, case, "a Variant slot nothing constructed was released: %s" % answer)
	_check(measured.repeat == 0.0, case, "a Variant slot was released twice: %s" % answer)
	_check(measured.ret_unconstructed == 0.0, case, "a generated return slot was released unconstructed: %s" % answer)
	_check(measured.carved == measured.released, case,
		"one generated call carved %s slots and released %s" % [measured.carved, measured.released])
	return measured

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

# 64-bit ids do not survive `float()`: a World2D instance id loses its low bits (measured: -9223372009608575505
# becomes -9223372009608576000). Ids are compared as the engine's own decimal text instead.
func _token(state: String, key: String) -> String:
	var index := state.find(key)
	if index < 0:
		return ""
	return state.substr(index + key.length()).split(" ")[0]

func _packed_engine_rows() -> void:
	var navigation := NavigationMeshSourceGeometryData2D.new()
	var gltf := GLTFState.new()
	var property := GLTFObjectModelProperty.new()
	var answer: Variant = store.call("api_packed_rows", navigation.get_instance_id(), gltf.get_instance_id(), property.get_instance_id())
	var outlines: Array[PackedVector2Array] = navigation.get_traversable_outlines()
	var buffers: Array[PackedByteArray] = gltf.get_buffers()
	var pointers: Array[PackedStringArray] = property.get_json_pointers()
	var outline := PackedVector2Array([Vector2.ZERO, Vector2(3, 0), Vector2(0, 4)])
	var extra := PackedVector2Array([Vector2(0, 4), Vector2(3, 0), Vector2.ZERO])
	print("API_PACKED_ROWS kotlin=", answer, " outlines=", outlines, " buffers=", buffers, " pointers=", pointers)
	_check(answer == true and outlines == [outline, extra] and buffers == [PackedByteArray([0, 127, 255]), PackedByteArray()]
		and pointers == [PackedStringArray(["nodes", "0"]), PackedStringArray(["materials", "1"])],
		"X", "typed packed arrays disagreed with the engine")

func _typed_array_engine_rows() -> void:
	var mesh := ArrayMesh.new()
	var importer := ImporterMesh.new()
	var ogg := OggPacketSequence.new()
	var answer: Variant = store.call("api_array_rows", mesh.get_instance_id(), importer.get_instance_id(), ogg.get_instance_id())
	var base := PackedVector3Array([Vector3.ZERO, Vector3(2, 0, 0), Vector3(0, 3, 0)])
	var blend := PackedVector3Array([Vector3(0, 3, 0), Vector3(2, 0, 0), Vector3.ZERO])
	var surfaces_ok := false
	if mesh.get_surface_count() == 1 and importer.get_surface_count() == 1:
		surfaces_ok = importer.get_surface_arrays(0)[Mesh.ARRAY_VERTEX] == base \
			and importer.get_surface_blend_shape_arrays(0, 0)[Mesh.ARRAY_VERTEX] == blend \
			and importer.get_surface_name(0) == "Kotlin surface"
	var packets := ogg.get_packet_data()
	var packets_ok := packets == [[PackedByteArray([0, 127, 255])], []] and packets.get_typed_builtin() == TYPE_ARRAY
	var mesh_lods: Array = RenderingServer.mesh_get_surface(mesh.get_rid(), 0).get("lods", [])
	var lods_ok: bool = importer.get_surface_lod_count(0) == 1 and importer.get_surface_lod_size(0, 0) == 2.5 \
		and importer.get_surface_lod_indices(0, 0) == PackedInt32Array([0, 1, 2]) \
		and mesh_lods.size() == 1 and mesh_lods[0]["edge_length"] == 2.5 \
		and mesh_lods[0]["index_data"].size() == 6
	print("API_ARRAY_ROWS kotlin=", answer, " surfaces=", surfaces_ok, " packets=", packets_ok, " lods=", lods_ok)
	_check(answer == true and surfaces_ok and packets_ok and lods_ok, "X", "typed Array rows or mesh LODs disagreed with the engine")

func _typed_engine_dictionaries() -> void:
	var graph := GraphEdit.new()
	var texture := DPITexture.new()
	graph.call("set_type_names", {"bad": "not an integer"})
	var answer: Variant = store.call("api_typed_dictionaries", graph.get_instance_id(), texture.get_instance_id())
	var names := graph.get_type_names()
	var replacements := texture.get_color_map()
	var names_ok := names.get_typed_key_builtin() == TYPE_INT and names.get_typed_value_builtin() == TYPE_STRING \
		and names == {2: "Output", -7: "Input"}
	var colors_ok := replacements.get_typed_key_builtin() == TYPE_COLOR and replacements.get_typed_value_builtin() == TYPE_COLOR \
		and replacements == {Color.RED: Color.BLUE, Color.WHITE: Color.BLACK}
	print("API_TYPED_DICTIONARIES kotlin=", answer, " names=", names_ok, " colors=", colors_ok)
	_check(answer == true and names_ok and colors_ok, "X", "typed dictionary properties disagreed with the engine")
	graph.free()

func _graph_connections() -> void:
	var graph := GraphEdit.new()
	add_child(graph)
	for name in [&"Source", &"Target"]:
		var node := GraphNode.new()
		node.name = name
		node.add_child(Label.new())
		graph.add_child(node)
		node.set_slot(0, true, 0, Color.WHITE, true, 0, Color.WHITE)
	var kotlin: bool = store.call("api_graph_connections", graph.get_instance_id())
	var connected := graph.is_node_connected(&"Source", 0, &"Target", 0)
	var rows := graph.get_connection_list()
	var typed := rows.get_typed_builtin() == TYPE_DICTIONARY
	var keep_alive: bool = rows.size() == 1 and rows[0].keep_alive
	var cleared: bool = store.call("api_clear_graph_connections", graph.get_instance_id())
	cleared = cleared and graph.get_connection_list().is_empty()
	print("API_GRAPH_CONNECTIONS kotlin=", kotlin, " connected=", connected, " typed=", typed,
		" keep_alive=", keep_alive, " cleared=", cleared)
	_check(kotlin and connected and typed and keep_alive and cleared, "X",
		"GraphEdit connection rows must round-trip and reject malformed rows before mutation")
	graph.free()

func _mesh_lod_virtual() -> void:
	var mesh := load("res://scripts/mesh_lods_probe.kt").new() as Mesh
	if mesh == null:
		_check(false, "X", "Kotlin Mesh script did not construct its engine base")
		return
	var mesh_id := mesh.get_instance_id()
	var importer := ImporterMesh.from_mesh(mesh)
	mesh = null
	var released := not is_instance_id_valid(mesh_id)
	var surfaces_ok := importer.get_surface_count() == 1
	var lods_ok := surfaces_ok and importer.get_surface_lod_count(0) == 1 \
		and importer.get_surface_lod_size(0, 0) == 2.5 \
		and importer.get_surface_lod_indices(0, 0) == PackedInt32Array([0, 1, 2])
	print("API_MESH_LOD_VIRTUAL surfaces=", surfaces_ok, " lods=", lods_ok, " released=", released)
	_check(lods_ok and released, "X", "ImporterMesh missed the Kotlin Mesh callback or retained the source")

func _indexed_properties_and_engine_constraints() -> void:
	var camera := Camera2D.new()
	var light := OmniLight3D.new()
	var control := Control.new()
	control.set_script(load("res://scripts/max_size_control.kt"))
	for node in [camera, light, control]:
		add_child(node)
	var answer := str(store.call("api_indexed_properties", camera.get_instance_id(), light.get_instance_id()))
	var engine := "camera=%d/%d light=%s/%s" % [camera.limit_left, camera.limit_right, light.omni_range, light.omni_attenuation]
	print("API_INDEXED kotlin=", answer, " gdscript=", engine)
	_check(answer == "camera=-125/375 light=9.5/0.75" and answer == engine, "X",
		"indexed accessor disagreement: %s / %s" % [answer, engine])
	var native_control := Control.new()
	add_child(native_control)
	var native_limit := native_control.get_combined_maximum_size()
	var kotlin_limit := control.get_combined_maximum_size()
	control.custom_maximum_size = Vector2(35, 100)
	var combined := control.get_combined_maximum_size()
	print("API_MAX_SIZE native=", native_limit, " kotlin=", kotlin_limit, " combined=", combined)
	_check(native_limit == Vector2(-1, -1) and kotlin_limit == Vector2(80, 45) and combined == Vector2(35, 45), "X",
		"Control's engine maximum-size calculation missed the Kotlin override: %s / %s / %s" % [native_limit, kotlin_limit, combined])
	for node in [native_control, control, light, camera]:
		node.free()

func _owned_mesh_after_clear() -> void:
	var holder := MeshInstance3D.new()
	var owner := Node2D.new()
	owner.set_script(store_script)
	add_child(holder)
	add_child(owner)
	holder.mesh = BoxMesh.new()
	var original_id := holder.mesh.get_instance_id()
	var weak: WeakRef = weakref(holder.mesh)
	var before := _value(_probe(), "owned_live=")
	var held := int(owner.call("api_pin_mesh_after_clear", holder.get_instance_id()))
	await get_tree().process_frame
	var alive_after_clear := is_instance_id_valid(original_id) and weak.get_ref() != null
	var live_with_owner := _value(_probe(), "owned_live=")
	owner.free()
	await get_tree().process_frame
	var dead_after_free := not is_instance_id_valid(original_id) and weak.get_ref() == null
	var live_after_free := _value(_probe(), "owned_live=")
	print("API_MESH_OWNER same=", held == original_id, " cleared=", holder.mesh == null, " held=", alive_after_clear,
		" released=", dead_after_free, " ledger=", before, "/", live_with_owner, "/", live_after_free)
	_check(held == original_id and holder.mesh == null and alive_after_clear and dead_after_free
			and live_with_owner == before + 1.0 and live_after_free == before, "X",
		"owned mesh must survive clearing the property and die with the script instance")
	holder.free()

func _owned_signal_tweener() -> void:
	var owner := Node2D.new()
	owner.set_script(store_script)
	add_child(owner)
	var before := _value(_probe(), "owned_live=")
	var tween := create_tween()
	tween.pause()
	var tweener_id := int(owner.call("api_await_tween", tween, tween_gate))
	var completed := [false]
	tween.tween_callback(func(): completed[0] = true)
	tween.custom_step(0.125)
	var awaited: bool = not completed[0]
	tween_gate.emit()
	tween.custom_step(0.125)
	tween.custom_step(0.125)
	var resumed: bool = completed[0]
	tween.kill()
	tween = null
	await get_tree().process_frame
	await get_tree().process_frame
	var pinned := is_instance_id_valid(tweener_id) and _value(_probe(), "owned_live=") == before + 1.0
	owner.free()
	await get_tree().process_frame
	var released := not is_instance_id_valid(tweener_id) and _value(_probe(), "owned_live=") == before
	print("API_SIGNAL_TWEEN awaited=", awaited, " resumed=", resumed, " pinned=", pinned, " released=", released)
	_check(awaited and resumed and pinned and released, "X", "Tween must consume Kotlin's Signal and release its owner-held Tweener")

func _property_channel() -> void:
	# X16 (P5-298): the 35 properties whose accessor the dump names but the engine never published
	# (`extension_api_dump.cpp:1096` hides every non-virtual `_` method). Kotlin reaches them through `Object.get` /
	# `Object.set`; GDScript reads and writes the *same* objects through its own property syntax, which is the same
	# engine channel. Both halves are asserted: the exact Kotlin read-back, and the engine state GDScript sees.
	var pos := Control.new()
	pos.name = "ProbeChannelPos"
	add_child(pos)
	var glob := Control.new()
	glob.name = "ProbeChannelGlobal"
	add_child(glob)
	var anchor := Control.new()
	anchor.name = "ProbeChannelAnchor"
	pos.add_child(anchor)
	var option := OptionButton.new()
	for item in ["a", "b", "c"]:
		option.add_item(item)
	add_child(option)
	var modifier := LimitAngularVelocityModifier3D.new()
	add_child(modifier)
	var timer := Timer.new()
	add_child(timer)
	var reroute := VisualShaderNodeReroute.new()
	var vec4 := VisualShaderNodeVec4Constant.new()
	var translation := Translation.new()
	var mesh2 := MultiMesh.new()
	mesh2.transform_format = MultiMesh.TRANSFORM_2D
	mesh2.mesh = QuadMesh.new()
	# `set_use_colors` refuses a non-zero instance count (multimesh.cpp:339), so the flag goes first.
	mesh2.use_colors = true
	mesh2.use_custom_data = true
	mesh2.instance_count = 2
	var mesh3 := MultiMesh.new()
	mesh3.transform_format = MultiMesh.TRANSFORM_3D
	mesh3.mesh = BoxMesh.new()
	mesh3.instance_count = 1
	var custom := VisualShaderNodeCustom.new()
	var image := Image.create(2, 1, false, Image.FORMAT_RGBA8)
	var loaded := ResourcePreloader.new()
	loaded.add_resource("held", LabelSettings.new())
	var empty := ResourcePreloader.new()
	# MultiMesh keeps instance transforms and colours in the RenderingServer, and headless runs the dummy storage:
	# the setters are empty bodies and the getters answer `Transform2D()` / `Color()`
	# (servers/rendering/dummy/storage/mesh_storage.h:196-199, :207-210). `set_instance_transform_2d` still emits `changed`
	# (multimesh.cpp:268), so the emission count is the renderer-independent proof that the packed array crossed
	# with six elements and the setter looped once per instance.
	var xform2_hits := []
	mesh2.changed.connect(func(): xform2_hits.append(1))
	var before := _probe()
	var answer := str(store.call("api_property_channel", pos.get_instance_id(), glob.get_instance_id(),
		anchor.get_instance_id(), option.get_instance_id(), reroute.get_instance_id()))
	var values := str(store.call("api_property_channel_values", modifier.get_instance_id(), vec4.get_instance_id(),
		translation.get_instance_id(), mesh2.get_instance_id(), mesh3.get_instance_id(), custom.get_instance_id(),
		image.get_instance_id()))
	var refusals := str(store.call("api_property_channel_refusals", timer.get_instance_id(),
		loaded.get_instance_id(), empty.get_instance_id()))
	var after := _probe()
	print("API_PROPERTY_CHANNEL=", answer)
	print("API_PROPERTY_CHANNEL_VALUES=", values)
	print("API_PROPERTY_CHANNEL_REFUSALS=", refusals)
	_check(answer == "anchor_left=0.25 pos=12.5/-3.25 size=140.0/90.0 global=7.0/8.0 layout=1 preset=15 selected=2 port=1",
		"X16", "the channel properties read back %s" % answer)
	_check(pos.anchor_left == 0.25 and pos.position == Vector2(12.5, -3.25) and pos.size == Vector2(140, 90)
			and glob.global_position == Vector2(7, 8) and glob.position == Vector2(7, 8)
			and anchor.layout_mode == 1 and anchor.anchors_preset == 15
			and option.selected == 2 and option.get_item_text(option.selected) == "c" and reroute.port_type == 1,
		"X16", "GDScript disagrees with the channel writes: %s" % str([pos.anchor_left, pos.position, pos.size,
			glob.global_position, anchor.layout_mode, anchor.anchors_preset, option.selected, reroute.port_type]))
	_check(values == "joints=0 v4=1.0,2.0,3.0,4.0 expanded=[0] messages=size=2 hello=bonjour bye=adieu xforms2=6 colors=2 xforms3=4 initialized=true properties=review-channel image_keys=data,format,height,mipmaps,width image_wh=2/1 image_format=RGBA8 image_mipmaps=false image_bytes=8",
		"X16", "the channel values read back %s" % values)
	_check(modifier.joint_count == 0 and vec4.constant_v4 == Vector4(1, 2, 3, 4)
			and vec4.expanded_output_ports == [0] and translation.messages.size() == 2
			and translation.get_message("hello") == "bonjour" and translation.get_message("bye") == "adieu"
			and custom.initialized == true and custom.properties == "review-channel",
		"X16", "GDScript disagrees with the channel values: %s" % str([modifier.joint_count, vec4.constant_v4,
			vec4.expanded_output_ports, translation.messages, custom.initialized, custom.properties]))
	# The packed families: two `changed` emissions prove the 2D array reached `_set_transform_2d_array` with
	# `len / 3 == instance_count` (multimesh.cpp:96-109). The shapes below are `instance_count`-derived, and the
	# component values are not assertable headless — GDScript's own write is discarded by the same dummy storage,
	# which is the control that separates "the binding lost it" from "the engine does not store it here".
	_check(xform2_hits.size() == 2 and mesh2.transform_2d_array.size() == 6 and mesh2.color_array.size() == 2
			and mesh3.transform_array.size() == 4,
		"X16", "the packed channel writes answered %s" % str([xform2_hits.size(),
			mesh2.transform_2d_array.size(), mesh2.color_array.size(), mesh3.transform_array.size()]))
	if OS.get_cmdline_user_args().has("--require-rendering-device"):
		_check(RenderingServer.get_rendering_device() != null, "X16", "GPU acceptance requires a RenderingDevice")
	if RenderingServer.get_current_rendering_method() == "dummy" or DisplayServer.get_name() == "headless" and RenderingServer.get_rendering_device() == null:
		mesh2.set_instance_transform_2d(1, Transform2D(0.0, Vector2(-2, 3)))
		mesh2.set_instance_color(0, Color(1, 0, 0, 1))
		mesh3.set_instance_transform(0, Transform3D(Basis(), Vector3(4, 5, 6)))
		_check(mesh2.get_instance_transform_2d(1) == Transform2D() and mesh2.get_instance_color(0) == Color()
				and mesh3.get_instance_transform(0) == Transform3D(),
			"X16", "the dummy storage kept a value GDScript wrote itself: %s" % str([mesh2.get_instance_transform_2d(1),
				mesh2.get_instance_color(0), mesh3.get_instance_transform(0)]))
	else:
		var transforms_ok := mesh2.get_instance_transform_2d(0) == Transform2D(0.0, Vector2(5, 6)) and mesh2.get_instance_transform_2d(1) == Transform2D(0.0, Vector2(-2, 3)) and mesh3.get_instance_transform(0) == Transform3D(Basis(), Vector3(4, 5, 6))
		var colors_ok := mesh2.get_instance_color(0).is_equal_approx(Color.RED) and mesh2.get_instance_color(1).is_equal_approx(Color.GREEN)
		var custom_ok := mesh2.get_instance_custom_data(0).is_equal_approx(Color(0.25, 0.5, 0.75, 1)) and mesh2.get_instance_custom_data(1).is_equal_approx(Color(1, 0, 0.5, 0.25))
		_check(transforms_ok and colors_ok and custom_ok, "X16", "MultiMesh lost an authored instance component")
		print("MULTIMESH_RENDERER_READBACK transforms=", transforms_ok, " colors=", colors_ok, " custom=", custom_ok)
	# The Dictionary pair is the control for the key rule, not for the channel: `Image.data` goes through the same
	# `Object.get` triple and the same reader and answers String keys (image.cpp:3495), while `_get_messages` builds
	# `[msgctxt, msgid]` Array keys (translation.cpp:63). P5-303 gave that one property a named opt-in read
	# (EngineCall.arrayKeyDictionary) that carries the Array keys as Kotlin Lists; the String-key control is unchanged.
	# GDScript still sees Array keys here, and the Kotlin read above now agrees instead of being refused.
	_check(image.data["width"] == 2 and image.data["height"] == 1 and image.data["format"] == "RGBA8"
			and image.data["data"].size() == 8 and translation.messages.keys()[0] is Array,
		"X16", "the Dictionary control disagrees: %s" % str([image.data, translation.messages.keys()]))
	# The empty preloader is the control for the element refusal: the same property, the same channel, no RefCounted
	# inside — so a refusal that fired for the property rather than its element would fail here.
	_check(refusals.contains("is not a Control") and refusals.contains("RefCounted inside a Variant")
			and refusals.ends_with("empty=2/0") and not refusals.contains("UNEXPECTED"),
		"X16", "the channel refusals answered %s" % refusals)
	_check(_value(after, "obj_gone=") == _value(before, "obj_gone=")
			and _value(after, "api_call_refused=") == _value(before, "api_call_refused=")
			and _value(after, "boundary=") == 0.0,
		"X16", "a channel refusal moved the ledger: %s" % after)
	timer.free()
	option.free()
	modifier.free()
	glob.free()
	pos.free()
	reroute = null
	vec4 = null
	translation = null
	mesh2 = null
	mesh3 = null
	custom = null
	image = null
	# `ResourcePreloader` is a Node (engine-resourcepreloader.kt:24), so nulling the reference would leak it and the
	# LabelSettings it holds; it is out of the tree, so `free()` is the release.
	loaded.free()
	empty.free()
	await get_tree().process_frame

func _accessor_types() -> void:
	# X17 (P5-299): the 56 properties whose dump declaration disagrees with their own accessor. C# takes the type
	# from the accessor (`modules/mono/editor/bindings_generator.cpp:2732`), and the engine really does ship
	# contradictory declarations — `servers/xr/xr_pose.cpp:51` says STRING for `transform` while `:86` answers
	# Transform3D, `servers/rendering/storage/render_scene_buffers.cpp:67` says BOOL for `fsr_sharpness` while
	# `render_scene_buffers.h:81` is a float. Kotlin writes each one through the new property spelling; GDScript
	# reads the *same* objects through its own property syntax, which reaches the same MethodBind.
	var control := Control.new()
	var window := get_tree().root
	var sprite2 := AnimatedSprite2D.new()
	var sprite3 := AnimatedSprite3D.new()
	var bone := BoneAttachment3D.new()
	var spring := SpringBoneCollision3D.new()
	var touch := TouchScreenButton.new()
	var input := VisualShaderNodeInput.new()
	var names_a := str(store.call("api_accessor_names_a", control.get_instance_id(), window.get_instance_id(),
		sprite2.get_instance_id(), sprite3.get_instance_id(), bone.get_instance_id(), spring.get_instance_id(),
		touch.get_instance_id(), input.get_instance_id()))
	print("API_ACCESSOR_NAMES_A=", names_a)
	_check(names_a == "variation=ProbeVariation window=ProbeWindowVariation autoplay2=probe_anim autoplay3=probe_anim3 bone=ProbeBone spring=ProbeSpringBone action=probe_action input=probe_input accessors=true",
		"X17", "the name properties read back %s" % names_a)
	_check(control.theme_type_variation == &"ProbeVariation" and window.theme_type_variation == &"ProbeWindowVariation"
			and sprite2.autoplay == "probe_anim" and sprite3.autoplay == "probe_anim3"
			and bone.bone_name == "ProbeBone" and spring.bone_name == "ProbeSpringBone"
			and touch.action == "probe_action" and input.input_name == "probe_input",
		"X17", "GDScript disagrees with the name writes: %s" % str([control.theme_type_variation,
			window.theme_type_variation, sprite2.autoplay, sprite3.autoplay, bone.bone_name, spring.bone_name,
			touch.action, input.input_name]))
	var float_param := VisualShaderNodeFloatParameter.new()
	var param_ref := VisualShaderNodeParameterRef.new()
	var varying := VisualShaderNodeVaryingGetter.new()
	var nav_mesh := NavigationMesh.new()
	var nav_poly := NavigationPolygon.new()
	var marker := OpenXRMarkerTracker.new()
	var xr_node := XRNode3D.new()
	var pose := XRPose.new()
	var names_b := str(store.call("api_accessor_names_b", float_param.get_instance_id(), param_ref.get_instance_id(),
		varying.get_instance_id(), nav_mesh.get_instance_id(), nav_poly.get_instance_id(), marker.get_instance_id(),
		xr_node.get_instance_id(), pose.get_instance_id()))
	print("API_ACCESSOR_NAMES_B=", names_b)
	_check(names_b == "float=probe_float ref=probe_ref varying=probe_varying navmesh=probe_source navpoly=probe_geometry marker=probe_marker bounds=2.5/3.5 pose=probe_pose tracker=probe_tracker posename=probe_pose_name xform=4.0,5.0,6.0 diag=1.0,2.0,3.0 linear=1.0,2.0,3.0 angular=4.0,5.0,6.0 accessors=true",
		"X17", "the XR and navigation properties read back %s" % names_b)
	_check(float_param.parameter_name == "probe_float" and param_ref.parameter_name == "probe_ref"
			and varying.varying_name == "probe_varying" and nav_mesh.geometry_source_group_name == &"probe_source"
			and nav_poly.source_geometry_group_name == &"probe_geometry" and marker.name == &"probe_marker"
			and marker.bounds_size == Vector2(2.5, 3.5) and xr_node.pose == &"probe_pose"
			and xr_node.tracker == &"probe_tracker" and pose.name == &"probe_pose_name"
			and pose.transform == Transform3D(Basis(Vector3(1, 0, 0), Vector3(0, 2, 0), Vector3(0, 0, 3)), Vector3(4, 5, 6))
			and pose.linear_velocity == Vector3(1, 2, 3) and pose.angular_velocity == Vector3(4, 5, 6),
		"X17", "GDScript disagrees with the XR writes: %s" % str([float_param.parameter_name, marker.name,
			marker.bounds_size, xr_node.pose, pose.name, pose.transform, pose.linear_velocity, pose.angular_velocity]))
	var xr_camera := XRCamera3D.new()
	var xr_body := XRBodyModifier3D.new()
	var xr_face := XRFaceModifier3D.new()
	var xr_hand := XRHandModifier3D.new()
	var plane := OpenXRPlaneTracker.new()
	var names_c := str(store.call("api_accessor_names_c", xr_camera.get_instance_id(), xr_body.get_instance_id(),
		xr_face.get_instance_id(), xr_hand.get_instance_id(), plane.get_instance_id()))
	print("API_ACCESSOR_NAMES_C=", names_c)
	_check(names_c == "head=probe_head body=probe_body face=probe_face hand=probe_hand plane=6.5/7.5 accessors=true",
		"X17", "the remaining XR names read back %s" % names_c)
	_check(xr_camera.tracker == &"probe_head" and xr_body.body_tracker == &"probe_body"
			and xr_face.face_tracker == &"probe_face" and xr_hand.hand_tracker == &"probe_hand"
			and plane.bounds_size == Vector2(6.5, 7.5),
		"X17", "GDScript disagrees with the remaining XR names: %s" % str([xr_camera.tracker, xr_body.body_tracker,
			xr_face.face_tracker, xr_hand.hand_tracker, plane.bounds_size]))
	var pitch := AudioEffectPitchShift.new()
	var socket := WebSocketPeer.new()
	var config := RenderSceneBuffersConfiguration.new()
	var scalars := str(store.call("api_accessor_scalars", pitch.get_instance_id(), socket.get_instance_id(),
		config.get_instance_id()))
	print("API_ACCESSOR_SCALARS=", scalars)
	_check(scalars == "oversampling=8 heartbeat=2.5 sharpness=0.5 bias=1.5 origin=7.0,8.0,9.0 restored=true accessors=true",
		"X17", "the scalar properties read back %s" % scalars)
	# `oversampling` is declared float and answered int, `heartbeat_interval` the other way round, and both
	# RenderSceneBuffersConfiguration values are declared BOOL while the accessors are float. GDScript sees the
	# accessor's type too, which is the control that the declaration — not the binding — is what disagrees.
	# 8 rather than 3: set_oversampling refuses anything below 4 (audio_effect_pitch_shift.cpp:335).
	_check(pitch.oversampling == 8 and socket.heartbeat_interval == 2.5 and config.fsr_sharpness == 0.5
			and config.texture_mipmap_bias == 1.5 and typeof(config.fsr_sharpness) == TYPE_FLOAT
			and typeof(pitch.oversampling) == TYPE_INT,
		"X17", "GDScript disagrees with the scalar writes: %s" % str([pitch.oversampling, socket.heartbeat_interval,
			config.fsr_sharpness, config.texture_mipmap_bias, typeof(config.fsr_sharpness)]))
	# The fifth scalar is a singleton property: Kotlin wrote it and restored it, GDScript does the same round trip
	# on the same singleton so the accessor's Transform3D answer is observed through both spellings. The value goes
	# through a Variant local because GDScript's analyzer types the property from the declaration, which says
	# VECTOR3 (xr_server.cpp:70) while the accessors answer Transform3D (:157, :170) — the same disagreement Kotlin
	# resolves by taking the accessor's type. The property syntax is still what reads and writes it.
	var previous_origin: Variant = XRServer.world_origin
	var written_origin: Variant = Transform3D(Basis(), Vector3(7, 8, 9))
	XRServer.world_origin = written_origin
	_check(XRServer.world_origin == written_origin,
		"X17", "GDScript could not write XRServer.world_origin: %s" % str(XRServer.world_origin))
	XRServer.world_origin = previous_origin
	_check(XRServer.world_origin == previous_origin, "X17", "GDScript could not restore XRServer.world_origin")
	var code := CodeEdit.new()
	var state := GLTFState.new()
	var skeleton := GLTFSkeleton.new()
	var skin := GLTFSkin.new()
	var model := GLTFObjectModelProperty.new()
	var ogg := OggPacketSequence.new()
	var containers_a := str(store.call("api_accessor_containers_a", code.get_instance_id(), state.get_instance_id(),
		skeleton.get_instance_id(), skin.get_instance_id(), model.get_instance_id(), ogg.get_instance_id()))
	print("API_ACCESSOR_CONTAINERS_A=", containers_a)
	_check(containers_a == "prefixes=true comments=true strings=true indent=true guidelines=[80, 120] buffers=true names=[nodes/0, meshes/1] animations=[idle, walk] skeleton=[bone/0] binds=true pointers=true paths=true packets=true name_refused=ERROR ArrayList has no Variant spelling on this boundary guideline_refused=ERROR ArrayList has no Variant spelling on this boundary kept=true accessors=true",
		"X17", "the container properties read back %s" % containers_a)
	# The read-back order is the engine's, not the write order: `_add_delimiter` keeps delimiters sorted by
	# descending start-key length (code_edit.cpp:3708-3723), so "#" then "//" answers ["//", "#"] and the two
	# quote delimiters answer ["'", "\""]. The two prefix lists are HashSet<char32_t> (code_edit.h:70, :254).
	_check(code.code_completion_prefixes == [".", "("] and code.delimiter_comments == ["//", "#"]
			and code.delimiter_strings == ["'", "\""] and code.indent_automatic_prefixes == [":", "{"]
			and code.line_length_guidelines == [80, 120]
			and state.buffers == [PackedByteArray([0, 127, 255]), PackedByteArray()]
			and state.unique_names == ["nodes/0", "meshes/1"] and state.unique_animation_names == ["idle", "walk"]
			and skeleton.unique_names == ["bone/0"]
			and skin.inverse_binds == [Transform3D(Basis(), Vector3(1, 2, 3))]
			and model.json_pointers == [PackedStringArray(["nodes", "0"]), PackedStringArray(["materials", "1"])]
			and model.node_paths == [NodePath("nodes/0")]
			and ogg.packet_data == [[PackedByteArray([0, 127, 255])], []],
		"X17", "GDScript disagrees with the container writes: %s" % str([code.code_completion_prefixes,
			code.delimiter_comments, code.delimiter_strings, code.indent_automatic_prefixes,
			code.line_length_guidelines, state.buffers, state.unique_names, state.unique_animation_names,
			skeleton.unique_names, skin.inverse_binds, model.json_pointers, model.node_paths, ogg.packet_data]))
	var source2 := NavigationMeshSourceGeometryData2D.new()
	var source3 := NavigationMeshSourceGeometryData3D.new()
	var params2 := PhysicsTestMotionParameters2D.new()
	var params3 := PhysicsTestMotionParameters3D.new()
	var regex := RegEx.create_from_string("(\\w+) (\\w+)")
	var regex_match := regex.search("hello world")
	var convex := ConvexPolygonShape3D.new()
	var containers_b := str(store.call("api_accessor_containers_b", source2.get_instance_id(),
		source3.get_instance_id(), params2.get_instance_id(), params3.get_instance_id(), regex_match.get_instance_id(),
		convex.get_instance_id()))
	print("API_ACCESSOR_CONTAINERS_B=", containers_b)
	_check(containers_b == "traversable=true obstruction=true vertices=[1.0, 2.0, 3.0, 4.0, 5.0, 6.0] exclude2=[11, 22] exclude3=[33] strings=[hello world, hello, world] points=true accessors=true",
		"X17", "the remaining containers read back %s" % containers_b)
	var outline := PackedVector2Array([Vector2(0, 0), Vector2(3, 0), Vector2(0, 4)])
	var reversed := PackedVector2Array([Vector2(0, 4), Vector2(3, 0), Vector2(0, 0)])
	_check(source2.traversable_outlines == [outline] and source2.obstruction_outlines == [reversed]
			and source3.vertices == PackedFloat32Array([1, 2, 3, 4, 5, 6])
			and params2.exclude_objects == [11, 22] and params3.exclude_objects == [33]
			and regex_match.strings == PackedStringArray(["hello world", "hello", "world"])
			and convex.points == PackedVector3Array([Vector3(0, 0, 0), Vector3(2, 0, 0), Vector3(0, 3, 0), Vector3(0, 0, 4)]),
		"X17", "GDScript disagrees with the remaining containers: %s" % str([source2.traversable_outlines,
			source3.vertices, params2.exclude_objects, regex_match.strings, convex.points]))
	var camera := Camera2D.new()
	var layer := CanvasLayer.new()
	var viewport := SubViewport.new()
	# UPDATE_WHEN_VISIBLE would make set_layer_viewport WARN_PRINT_ONCE (openxr_composition_layer.cpp:361).
	# The property is `render_target_update_mode`; `update_mode` is the accessor's name, not the property's.
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var plain := Node.new()
	var context_control := Control.new()
	var quad := OpenXRCompositionLayerQuad.new()
	var objects := str(store.call("api_accessor_objects", camera.get_instance_id(), layer.get_instance_id(),
		viewport.get_instance_id(), plain.get_instance_id(), get_tree().get_instance_id(),
		context_control.get_instance_id(), quad.get_instance_id()))
	print("API_ACCESSOR_OBJECTS=", objects)
	_check(objects == "camera=true layer=true plain=true root=true root_title=true context=true context_cleared=true quad=true quad_cleared=true accessors=true",
		"X17", "the object properties read back %s" % objects)
	# The accessor says `Node`, so Kotlin accepts a plain Node and the engine's own cast stores null
	# (camera_2d.cpp:821). GDScript performs the identical assignment as the control: the widened static type is
	# the accessor's, not the declaration's `Viewport`.
	camera.custom_viewport = plain
	# The two `Object` declarations narrow instead: the accessors answer Node and SubViewport, so GDScript can
	# assign the same objects Kotlin did and read the same cleared null back.
	context_control.shortcut_context = plain
	quad.layer_viewport = viewport
	_check(camera.custom_viewport == null and layer.custom_viewport == viewport
			and get_tree().root is Window and get_tree().root == get_tree().get_root()
			and context_control.shortcut_context == plain and quad.layer_viewport == viewport,
		"X17", "GDScript disagrees with the object writes: %s" % str([camera.custom_viewport,
			layer.custom_viewport, get_tree().root, context_control.shortcut_context, quad.layer_viewport]))
	context_control.shortcut_context = null
	quad.layer_viewport = null
	_check(context_control.shortcut_context == null and quad.layer_viewport == null,
		"X17", "GDScript could not clear the two Object-declared properties")
	_check(_value(_probe(), "boundary=") == 0.0, "X17", "an accessor-type refusal moved the ledger")
	control.free()
	sprite2.free()
	sprite3.free()
	bone.free()
	spring.free()
	touch.free()
	xr_node.free()
	xr_camera.free()
	xr_body.free()
	xr_face.free()
	xr_hand.free()
	code.free()
	camera.free()
	layer.free()
	quad.free()
	context_control.free()
	viewport.free()
	plain.free()
	input = null
	float_param = null
	param_ref = null
	varying = null
	nav_mesh = null
	nav_poly = null
	marker = null
	pose = null
	plane = null
	pitch = null
	socket = null
	config = null
	state = null
	skeleton = null
	skin = null
	model = null
	ogg = null
	source2 = null
	source3 = null
	params2 = null
	params3 = null
	regex_match = null
	regex = null
	convex = null
	await get_tree().process_frame

# X18 (P5-300): the accessor method spellings the generated property used to swallow. Each Kotlin driver writes
# through one spelling and reads through the other; this side then reads the *same* objects through GDScript, so a
# method that reached a different store than the property cannot pass. Before the generator change every one of these
# `store.call` targets fails to compile with `Unresolved reference 'getText'` and siblings.
func _accessor_methods() -> void:
	var label := Label.new()
	var timer := Timer.new()
	var plain := Node.new()
	var scalars := str(store.call("api_accessor_methods_scalars", label.get_instance_id(),
		timer.get_instance_id(), plain.get_instance_id()))
	print("API_ACCESSOR_METHODS_SCALARS=", scalars)
	_check(scalars == "text=true align=true wait=true one=true priority=true mode=true",
		"X18", "the scalar accessor methods read back %s" % scalars)
	_check(label.text == "property" and label.horizontal_alignment == HORIZONTAL_ALIGNMENT_CENTER
			and timer.wait_time == 3.5 and timer.one_shot == false
			and plain.process_priority == 9 and plain.process_mode == Node.PROCESS_MODE_ALWAYS,
		"X18", "GDScript disagrees with the scalar writes: %s" % str([label.text, label.horizontal_alignment,
			timer.wait_time, timer.one_shot, plain.process_priority, plain.process_mode]))
	var node2 := Node2D.new()
	var node3 := Node3D.new()
	var sprite := Sprite2D.new()
	# Sprite2D::set_frame_coords (scene/2d/sprite_2d.cpp:312-317) is ERR_FAIL_INDEX against hframes/vframes, which
	# default to 1, so the coords the driver writes need a real frame grid or the whole call is refused.
	sprite.hframes = 8
	sprite.vframes = 8
	var layer := CanvasLayer.new()
	# CanvasItem's modulate is reached through a Control: the hand-written Node2D wrapper extends Node, not
	# CanvasItem, so Sprite2D cannot see it (a separate gap, recorded in TODO).
	var canvas_control := Control.new()
	var math := str(store.call("api_accessor_methods_math", node2.get_instance_id(), node3.get_instance_id(),
		sprite.get_instance_id(), layer.get_instance_id(), canvas_control.get_instance_id()))
	print("API_ACCESSOR_METHODS_MATH=", math)
	_check(math == "scale=true position=true transform=true modulate=true rect=true coords=true layer=true",
		"X18", "the math accessor methods read back %s" % math)
	# set_transform ran last, so the position the driver read mid-way is no longer the stored one.
	_check(node2.global_scale == Vector2(4, 5) and node3.transform == Transform3D()
			and node3.position == Vector3() and canvas_control.modulate == Color(1, 0, 0, 0.5)
			and sprite.region_rect == Rect2(5, 6, 7, 8) and sprite.frame_coords == Vector2i(4, 5)
			and layer.transform == Transform2D(),
		"X18", "GDScript disagrees with the math writes: %s" % str([node2.global_scale, node3.transform,
			canvas_control.modulate, sprite.region_rect, sprite.frame_coords, layer.transform]))
	var control := Control.new()
	var player := AudioStreamPlayer.new()
	var world := get_viewport().find_world_2d()
	_check(world != null, "X18", "the viewport has no World2D to read canvas from")
	var resource := Resource.new()
	# AudioStreamPlayerInternal::get_bus (scene/audio/audio_stream_player_internal.cpp:335-343) resolves the stored
	# name against AudioServer's bus list and answers Master when it is absent, so "Music" has to be a real bus.
	var music_bus := AudioServer.bus_count
	AudioServer.add_bus(music_bus)
	AudioServer.set_bus_name(music_bus, "Music")
	var names := str(store.call("api_accessor_methods_names", control.get_instance_id(), player.get_instance_id(),
		world.get_instance_id(), world.canvas.get_id(), resource.get_instance_id()))
	print("API_ACCESSOR_METHODS_NAMES=", names)
	_check(names == "path=true bus=true canvas=true name=true",
		"X18", "the name accessor methods read back %s" % names)
	_check(control.focus_next == NodePath("../other") and player.bus == &"Music"
			and world.canvas == world.get_canvas() and resource.resource_name == "property"
			and resource.get_name() == "property",
		"X18", "GDScript disagrees with the name writes: %s" % str([control.focus_next, player.bus,
			world.canvas, resource.resource_name]))
	AudioServer.remove_bus(music_bus)
	var line := Line2D.new()
	var state := GLTFState.new()
	var wav := AudioStreamWAV.new()
	var params := PhysicsRayQueryParameters2D.new()
	var polygon := Polygon2D.new()
	var rid_a := RenderingServer.canvas_create()
	var rid_b := RenderingServer.canvas_create()
	params.exclude = [rid_a, rid_b]
	polygon.polygons = [PackedInt32Array([0, 1, 2]), PackedInt32Array([3, 4, 5])]
	var owner_parent := Node.new()
	var owned := Node.new()
	add_child(owner_parent)
	owner_parent.add_child(owned)
	owned.owner = owner_parent
	var containers := str(store.call("api_accessor_methods_containers", line.get_instance_id(),
		state.get_instance_id(), wav.get_instance_id(), params.get_instance_id(), polygon.get_instance_id(),
		owned.get_instance_id(), owner_parent.get_instance_id()))
	print("API_ACCESSOR_METHODS_CONTAINERS=", containers)
	# The refusal cause is pinned, not the runtime class name: variantSArg (PackedMarshalling.kt:133) names the
	# container it was handed after signalArgument gave up on the element (SignalArguments.kt:202/211).
	var tags_refused := containers.substr(containers.find("tags_refused=") + 13,
		containers.find(" polygons_refused=") - containers.find("tags_refused=") - 13)
	var polygons_refused := containers.substr(containers.find("polygons_refused=") + 17,
		containers.find(" kept=") - containers.find("polygons_refused=") - 17)
	_check(tags_refused.begins_with("ERROR ") and tags_refused.ends_with("has no Variant spelling on this boundary")
			and polygons_refused == "ERROR ArrayList has no Variant spelling on this boundary"
			and containers.ends_with("kept=true")
			and containers.begins_with("points=true roots=true tags=true exclude=true polygons=true owner=true"),
		"X18", "the container accessor methods read back %s" % containers)
	_check(line.points == PackedVector2Array([Vector2(5, 6)]) and state.root_nodes == PackedInt32Array([3])
			and wav.tags == {"title": "property"} and params.exclude == [rid_a, rid_b]
			and polygon.polygons == [PackedInt32Array([0, 1, 2]), PackedInt32Array([3, 4, 5])]
			and owned.owner == owner_parent and owned.get_owner() == owner_parent,
		"X18", "GDScript disagrees with the container writes: %s" % str([line.points, state.root_nodes,
			wav.tags, params.exclude, polygon.polygons, owned.owner]))
	_check(_value(_probe(), "boundary=") == 0.0, "X18", "an accessor-method refusal moved the ledger")
	owner_parent.remove_child(owned)
	remove_child(owner_parent)
	owned.free()
	owner_parent.free()
	if rid_a.is_valid():
		RenderingServer.free_rid(rid_a)
	if rid_b.is_valid():
		RenderingServer.free_rid(rid_b)
	label.free()
	timer.free()
	plain.free()
	node2.free()
	node3.free()
	sprite.free()
	layer.free()
	canvas_control.free()
	control.free()
	player.free()
	resource = null
	line.free()
	state = null
	wav = null
	params = null
	polygon.free()
	await get_tree().process_frame

# X19 (P5-312): CanvasItem's 108 generated members, reached through a Marker2D — a Node2D descendant that adds no
# behaviour of its own. While the hand-written Node2D wrapper extended Node instead of CanvasItem, every Kotlin
# spelling the four drivers below use was `Unresolved reference`, and so were the 32 `draw_*` calls in
# canvas_draw_store.kt. The marker hangs under a pivot at (100, 200) so the local and global origins differ, and the
# transforms and input points are compared as *numbers* GDScript read from the same object, never as formatted text.
func _canvas_item_members() -> void:
	var pivot := Node2D.new()
	pivot.position = Vector2(100, 200)
	add_child(pivot)
	var marker := Marker2D.new()
	pivot.add_child(marker)
	var sibling := Marker2D.new()
	pivot.add_child(sibling)
	var flags := str(store.call("api_canvas_item_flags", marker.get_instance_id()))
	print("API_CANVAS_ITEM_FLAGS=", flags)
	_check(flags == "visible=true behind=true top=true parent_material=true ysort=true z_relative=true z=true mask=true layer=true bits=true",
		"X19", "the CanvasItem flag pairs read back %s" % flags)
	_check(marker.visible and not marker.show_behind_parent and not marker.top_level
			and not marker.use_parent_material and not marker.y_sort_enabled and marker.z_as_relative
			and marker.z_index == 9 and marker.light_mask == 10 and marker.visibility_layer == 12,
		"X19", "GDScript disagrees with the flag writes: %s" % str([marker.visible, marker.show_behind_parent,
			marker.top_level, marker.use_parent_material, marker.y_sort_enabled, marker.z_as_relative,
			marker.z_index, marker.light_mask, marker.visibility_layer]))
	var paint := str(store.call("api_canvas_item_paint", marker.get_instance_id()))
	print("API_CANVAS_ITEM_PAINT=", paint)
	_check(paint.begins_with("modulate=true self=true filter=true repeat=true clip=true oversampling=true world=true canvas=true item=true viewport_rect=true shader=true shader_cleared=true material=true")
			and paint.contains("shader_refused=ERROR ")
			and paint.contains("has no Variant spelling on this boundary")
			and _token(paint, "shader_read=") == "0.5",
		"X19", "the CanvasItem paint pairs read back %s" % paint)
	_check(marker.modulate == Color(1, 0, 0, 0.5) and marker.self_modulate == Color(0.5, 0.625, 0.75, 0.875)
			and marker.texture_filter == CanvasItem.TEXTURE_FILTER_LINEAR
			and marker.texture_repeat == CanvasItem.TEXTURE_REPEAT_ENABLED
			and marker.clip_children == CanvasItem.CLIP_CHILDREN_ONLY
			and marker.oversampling_with_scale == CanvasItem.OVERSAMPLING_WITH_SCALE_ENABLED
			and marker.material == null,
		"X19", "GDScript disagrees with the paint writes: %s" % str([marker.modulate, marker.self_modulate,
			marker.texture_filter, marker.texture_repeat, marker.clip_children, marker.oversampling_with_scale]))
	# The driver cleared the parameter, so NIL here is the cleared state, not a renderer that cannot store one:
	# GDScript writes its own value and must read it back, which is what proves the CPU-side uniform map is live.
	_check(marker.get_instance_shader_parameter(&"probe_amount") == null,
		"X19", "GDScript reads a shader parameter the Kotlin side cleared: %s" % paint)
	marker.set_instance_shader_parameter(&"probe_amount", 0.25)
	_check(marker.get_instance_shader_parameter(&"probe_amount") == 0.25,
		"X19", "the RenderingServer did not store GDScript's own shader parameter")
	marker.set_instance_shader_parameter(&"probe_amount", null)
	_check(_token(paint, "canvas_id=") == str(marker.get_canvas().get_id())
			and _token(paint, "item_id=") == str(marker.get_canvas_item().get_id())
			and _token(paint, "world_id=") == str(get_viewport().find_world_2d().get_instance_id()),
		"X19", "the RIDs and World2D Kotlin read are not the engine's own: %s" % paint)
	marker.position = Vector2(11, 13)
	var transforms_read := [marker.get_transform(), marker.get_global_transform(), marker.get_canvas_transform(),
		marker.get_viewport_transform(), marker.get_screen_transform(), marker.get_global_transform_with_canvas()]
	var expected := []
	for t in transforms_read:
		expected.append_array([t.x.x, t.x.y, t.y.x, t.y.y, t.origin.x, t.origin.y])
	var transforms := str(store.call("api_canvas_item_transforms", marker.get_instance_id(),
		pivot.get_instance_id(), expected))
	print("API_CANVAS_ITEM_TRANSFORMS=", transforms)
	_check(transforms == "expected=36 same=true local=true global=true parent_canvas=true notify=true",
		"X19", "the CanvasItem transforms read back %s" % transforms)
	_check(marker.position == Vector2(11, 13) and marker.global_position == Vector2(111, 213),
		"X19", "GDScript disagrees with the transform write: %s" % str([marker.position, marker.global_position]))
	var layer := CanvasLayer.new()
	add_child(layer)
	var layered := Marker2D.new()
	layer.add_child(layered)
	var event := InputEventMouseButton.new()
	event.position = Vector2(31, 37)
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = true
	var local_point := marker.make_canvas_position_local(Vector2(17, 23))
	var global_mouse := marker.get_global_mouse_position()
	var local_mouse := marker.get_local_mouse_position()
	var xformed := marker.make_input_local(event)
	var call_expected := [local_point.x, local_point.y, global_mouse.x, global_mouse.y,
		local_mouse.x, local_mouse.y, xformed.position.x, xformed.position.y]
	var calls := str(store.call("api_canvas_item_calls", marker.get_instance_id(), layered.get_instance_id(),
		layer.get_instance_id(), event.get_instance_id(), call_expected))
	print("API_CANVAS_ITEM_CALLS=", calls)
	_check(calls == "hidden=true shown=true expected=8 same=true xformed=true layer=true no_layer=true",
		"X19", "the CanvasItem calls read back %s" % calls)
	_check(marker.get_index() == 1 and sibling.get_index() == 0,
		"X19", "move_to_front did not reorder: %s" % str([marker.get_index(), sibling.get_index()]))
	# The 32 draw_* calls need a real draw context: ERR_DRAW_GUARD (scene/main/canvas_item.cpp:56) refuses them
	# anywhere else, and drawing is only set around NOTIFICATION_DRAW (:155-178).
	var draw_node := Node2D.new()
	draw_node.set_script(load("res://scripts/canvas_draw_store.kt"))
	add_child(draw_node)
	var font := ThemeDB.fallback_font
	var image := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	image.fill(Color(1, 1, 1, 1))
	var texture := ImageTexture.create_from_image(image)
	var mesh := QuadMesh.new()
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_2D
	multimesh.mesh = mesh
	multimesh.instance_count = 1
	var style_box := StyleBoxFlat.new()
	draw_node.call("kotlin_draw_resources", font.get_instance_id(), texture.get_instance_id(),
		mesh.get_instance_id(), multimesh.get_instance_id(), style_box.get_instance_id())
	draw_node.queue_redraw()
	for i in 5:
		await get_tree().process_frame
	var report := str(draw_node.call("kotlin_state"))
	print("API_CANVAS_ITEM_DRAW=", report)
	_check(report.begins_with("script=CanvasDrawStore ") and _value(report, "draws=") >= 1.0
			and _value(report, "painted=") == _value(report, "draws="),
		"X19", "the 32 draw_* calls did not all run: %s" % report)
	_check(_value(_probe(), "boundary=") == 0.0, "X19", "a CanvasItem refusal moved the ledger")
	remove_child(draw_node)
	draw_node.free()
	remove_child(layer)
	layer.free()
	remove_child(pivot)
	pivot.free()
	font = null
	image = null
	texture = null
	mesh = null
	multimesh = null
	style_box = null
	event = null
	xformed = null
	await get_tree().process_frame

# X20 (P5-301): reference counted properties through *property syntax*. The generator refused all 372 of them until
# an ambient owner existed: a property read is a return value, and the getter's Variant is the only reference the
# engine hands this side, so `collider.shape` had nowhere to put the lease and every spelling was `Unresolved
# reference`. Each case crosses two channels that share nothing but the engine object — property syntax against the
# generated accessor — and the shape case adds a third: GDScript writes the rectangle itself before the call, so
# neither Kotlin write can account for what Kotlin reads back.
func _refcounted_properties() -> void:
	var collider := CollisionShape2D.new()
	add_child(collider)
	var rectangle := RectangleShape2D.new()
	var circle := CircleShape2D.new()
	collider.shape = rectangle
	var shape := str(store.call("api_refcounted_shape", collider.get_instance_id(),
		rectangle.get_instance_id(), circle.get_instance_id()))
	print("API_REFCOUNTED_SHAPE=", shape)
	_check(shape == "gdscript=true write=true read=true owns=true accessor_clear=true cleared=true",
		"X20", "the CollisionShape2D.shape property channels read back %s" % shape)
	_check(collider.shape == null, "X20", "GDScript disagrees with the shape clear")

	var sprite := Sprite2D.new()
	add_child(sprite)
	var label := Label.new()
	add_child(label)
	var image := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	image.fill(Color(1, 1, 1, 1))
	var texture := ImageTexture.create_from_image(image)
	var settings := LabelSettings.new()
	var material := ShaderMaterial.new()
	var paint := str(store.call("api_refcounted_paint", sprite.get_instance_id(), label.get_instance_id(),
		texture.get_instance_id(), settings.get_instance_id(), material.get_instance_id()))
	print("API_REFCOUNTED_PAINT=", paint)
	_check(paint == "texture=true settings=true material=true cleared=true",
		"X20", "the texture/label_settings/material property channels read back %s" % paint)
	# `material` is CanvasItem's, reached through a Sprite2D: the inheritance P5-312 restored has to carry the
	# property spelling too, not only the method spelling.
	_check(sprite.texture == null and label.label_settings == null and sprite.material == null,
		"X20", "GDScript disagrees with the paint clears: %s" % str([sprite.texture, label.label_settings,
			sprite.material]))

	var holder := MeshInstance3D.new()
	add_child(holder)
	var path := Path2D.new()
	add_child(path)
	var line := Line2D.new()
	add_child(line)
	var marker := Marker2D.new()
	add_child(marker)
	var mesh := BoxMesh.new()
	var curve := Curve2D.new()
	var gradient := Gradient.new()
	var scene := str(store.call("api_refcounted_scene", holder.get_instance_id(), path.get_instance_id(),
		line.get_instance_id(), marker.get_instance_id(), mesh.get_instance_id(), curve.get_instance_id(),
		gradient.get_instance_id()))
	print("API_REFCOUNTED_SCENE=", scene)
	# `multiplayer` is the read-only pair of the 372: no setter in the dump, so the engine's own SceneTree answer is
	# what it has to equal, compared as decimal text because a 64-bit id does not survive float().
	_check(scene.begins_with("mesh=true curve=true gradient=true multiplayer=")
			and _token(scene, "multiplayer=") == str(marker.multiplayer.get_instance_id())
			and scene.contains(" multiplayer_owns=true ") and scene.ends_with(" cleared=true"),
		"X20", "the mesh/curve/gradient/multiplayer property channels read back %s" % scene)
	_check(holder.mesh == null and path.curve == null and line.gradient == null,
		"X20", "GDScript disagrees with the scene clears")

	var shortcut := Shortcut.new()
	var first := InputEventKey.new()
	var second := InputEventKey.new()
	second.keycode = KEY_B
	var events := str(store.call("api_refcounted_events", shortcut.get_instance_id(),
		first.get_instance_id(), second.get_instance_id()))
	print("API_REFCOUNTED_EVENTS=", events)
	_check(events == "read=true owns=true write=true cleared=true",
		"X20", "the Shortcut.events element leases read back %s" % events)
	_check(shortcut.events.is_empty(), "X20", "GDScript disagrees with the events clear")

	# The lease outliving the engine's own property, and dying with the script instance that took it. The shape is
	# created inline so no GDScript local holds a reference: after the clear the Kotlin lease is the only one left.
	var lease_owner := Node2D.new()
	lease_owner.set_script(store_script)
	add_child(lease_owner)
	var lease_collider := CollisionShape2D.new()
	add_child(lease_collider)
	lease_collider.shape = RectangleShape2D.new()
	var lease_id := lease_collider.shape.get_instance_id()
	var weak: WeakRef = weakref(lease_collider.shape)
	var before := _value(_probe(), "owned_live=")
	var held := int(lease_owner.call("api_pin_shape_after_clear", lease_collider.get_instance_id()))
	await get_tree().process_frame
	var alive_after_clear := is_instance_id_valid(lease_id) and weak.get_ref() != null
	var live_with_owner := _value(_probe(), "owned_live=")
	lease_owner.free()
	await get_tree().process_frame
	var dead_after_free := not is_instance_id_valid(lease_id) and weak.get_ref() == null
	var live_after_free := _value(_probe(), "owned_live=")
	print("API_REFCOUNTED_LEASE same=", held == lease_id, " cleared=", lease_collider.shape == null,
		" held=", alive_after_clear, " released=", dead_after_free,
		" ledger=", before, "/", live_with_owner, "/", live_after_free)
	_check(held == lease_id and lease_collider.shape == null and alive_after_clear and dead_after_free
			and live_with_owner == before + 1.0 and live_after_free == before, "X20",
		"a property-read lease must survive clearing the property and die with the script instance")

	# The bounded capability: during construction the engine has not registered the instance yet, so there is no
	# owner to take a lease for and the read must refuse by name. The instance still attaches.
	var ctor_node := Node2D.new()
	ctor_node.set_script(load("res://scripts/refcounted_ctor_store.kt"))
	add_child(ctor_node)
	var ctor := str(ctor_node.call("kotlin_state"))
	print("API_REFCOUNTED_CTOR=", ctor)
	_check(ctor.begins_with("script=RefcountedCtorStore ctor=ERROR ")
			and ctor.contains("no script instance is running"),
		"X20", "a construction-time property read must refuse by name: %s" % ctor)
	_check(_value(_probe(), "boundary=") == 0.0, "X20", "a property refusal moved the ledger")

	# The whole-call refusal on a property write. The Kotlin side casts the wrapper while its object is alive and
	# only then drops the last reference, so the refusal comes from the write itself and not from an earlier class
	# test — a negative that failed at the cast would prove nothing about the property channel.
	# This is a *deliberate* refusal, so it is accounted for like X11's: the tail pin below asserts the total equals
	# the sum of the deliberate ones, and any unexpected refusal still fails it.
	collider.shape = rectangle
	var dead_before := _value(_probe(), "api_call_refused=")
	var dead_write := str(store.call("api_refcounted_dead_write", collider.get_instance_id()))
	x20_dead_refused = _value(_probe(), "api_call_refused=") - dead_before
	print("API_REFCOUNTED_DEAD_WRITE=", dead_write, " refused=", x20_dead_refused)
	_check(dead_write == "ERROR Godot could not call CollisionShape2D.set_shape: argument 0 (OBJECT) cannot be written",
		"X20", "a dead-wrapper property write must refuse by name: %s" % dead_write)
	_check(collider.shape == rectangle, "X20", "the refused property write changed the slot")
	_check(x20_dead_refused == 1.0, "X20",
		"the refused write did not count exactly one api_call_refused: %s" % x20_dead_refused)
	_check(_value(_probe(), "boundary=") == 0.0, "X20", "a property write refusal moved the ledger")

	# Save and reload. The value Kotlin wrote through property syntax has to survive the engine's own serializer, and
	# Kotlin has to read it back through property syntax on the reloaded instance — a different object. `pack` only
	# keeps children whose owner is set, so the collider is owned by the parent before packing.
	var saved_parent := Node2D.new()
	var saved_collider := CollisionShape2D.new()
	saved_parent.add_child(saved_collider)
	saved_collider.owner = saved_parent
	add_child(saved_parent)
	var written := str(store.call("api_refcounted_write_shape", saved_collider.get_instance_id(), 2.5))
	var packed := PackedScene.new()
	var pack_error := packed.pack(saved_parent)
	var save_path := "user://p5301_shape_roundtrip.tscn"
	var save_error := ResourceSaver.save(packed, save_path)
	remove_child(saved_parent)
	saved_parent.free()
	await get_tree().process_frame
	var reloaded_parent = ResourceLoader.load(save_path, "", ResourceLoader.CACHE_MODE_IGNORE).instantiate()
	add_child(reloaded_parent)
	var reloaded_collider := reloaded_parent.get_child(0) as CollisionShape2D
	var read_back := str(store.call("api_refcounted_read_shape", reloaded_collider.get_instance_id()))
	print("API_REFCOUNTED_ROUNDTRIP=", written, " pack=", pack_error, " save=", save_error, " read=", read_back)
	_check(written == "written=true" and pack_error == OK and save_error == OK
			and read_back == "circle=true radius=2.5 owns=true",
		"X20", "the property write did not survive save and reload: %s" % read_back)
	_check(reloaded_collider.shape is CircleShape2D and reloaded_collider.shape.radius == 2.5,
		"X20", "GDScript disagrees with the reloaded shape: %s" % str(reloaded_collider.shape))
	remove_child(reloaded_parent)
	reloaded_parent.free()
	DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	await get_tree().process_frame

	remove_child(ctor_node)
	ctor_node.free()
	remove_child(lease_collider)
	lease_collider.free()
	remove_child(marker)
	marker.free()
	remove_child(line)
	line.free()
	remove_child(path)
	path.free()
	remove_child(holder)
	holder.free()
	remove_child(label)
	label.free()
	remove_child(sprite)
	sprite.free()
	remove_child(collider)
	collider.free()
	rectangle = null
	circle = null
	image = null
	texture = null
	settings = null
	material = null
	mesh = null
	curve = null
	gradient = null
	shortcut = null
	first = null
	second = null
	await get_tree().process_frame

	# X21 (P5-301) — the user-code boundaries that are not an ordinary method call. `instance_state` recomputes the
	# state string from the class side, and the property reconcile reads each reference bearing export back through
	# the author's getter *after* the dispatch has returned. Neither is an ordinary call, so neither inherits its
	# mount, and a reference counted property read inside them has no instance to take a lease for.
	var owner_script := load("res://scripts/owner_boundary_store.kt")
	var owner_node := Node2D.new()
	owner_node.set_script(owner_script)
	add_child(owner_node)
	var owner_collider := CollisionShape2D.new()
	add_child(owner_collider)
	owner_collider.shape = RectangleShape2D.new()
	var owner_before := _value(_probe(), "owned_live=")
	var armed := str(owner_node.call("kotlin_arm", owner_collider.get_instance_id()))
	var listened := str(owner_node.call("kotlin_listen"))
	# The positive control: the same property, the same instance, read from an ordinary call, which is mounted.
	var direct := str(owner_node.call("kotlin_read_now"))
	# The emission runs the closure (mounted) and then the closure channel's reconcile; the call's own reconcile
	# follows it. Both reconciles are outside the mount.
	var pinged := str(owner_node.call("kotlin_ping", 7))
	# Fired by the engine with no script call around it. Inside `kotlin_ping` the call's own mount is still ambient
	# when the closure returns, so a nested emission cannot show whether the closure channel mounts an owner for
	# its own reconcile — the outer mount answers for it. This one leaves nothing ambient.
	owner_node.emit_signal("kotlin_ping", 9)
	var owner_state := str(owner_script.instance_state(owner_node.get_instance_id()))
	var owner_called := str(owner_script.call("instance_state", owner_node.get_instance_id()))
	print("API_OWNER_BOUNDARY armed=", armed, " listened=", listened, " direct=", direct, " ping=", pinged)
	print("API_OWNER_STATE=", owner_state)
	_check(direct == "direct:shape=owned", "X21",
		"the mounted control read did not own its lease: %s" % direct)
	_check(owner_state == owner_called, "X21", "the two instance_state channels disagree")
	# Without this the case could pass vacuously: `reconcile` returns early on an empty property list, so a getter
	# that never ran would show no refusal at all.
	_check(_token(owner_state, "getterRuns=") != "0", "X21",
		"the reconcile never read the export back, so the case proves nothing: %s" % owner_state)
	_check(_token(owner_state, "closureRuns=") == "2", "X21",
		"the closure did not run once nested and once engine-fired: %s" % owner_state)
	_check(owner_state.contains("snapshot=shape=owned") and not owner_state.contains("ERROR"),
		"X21", "an unmounted boundary refused a read the instance owns: %s" % owner_state)
	_check(_value(_probe(), "boundary=") == 0.0, "X21", "a boundary refusal was counted")
	remove_child(owner_node)
	owner_node.free()
	await get_tree().process_frame
	var owner_after := _value(_probe(), "owned_live=")
	print("API_OWNER_LEDGER=", owner_before, "/", owner_after)
	_check(owner_after == owner_before, "X21", "the leases did not die with the script instance")
	remove_child(owner_collider)
	owner_collider.free()
	await get_tree().process_frame

	# X25 (P5-301R) — the OpenXR reference-counted list accessors on the engine's own classes. P5-301 changed six
	# getters from zero-arg `List<Any?>` to `getX(owner): List<Wrapper?>` and narrowed six setters to `List<Wrapper>`;
	# the compatible path is the property spelling (ambient owner). This exercises OpenXRActionSet.actions both ways
	# and the typed setter, then refuses a foreign owner by name — the same ownedRefList channel X20 proves on Shortcut.
	var xr_set := OpenXRActionSet.new()
	var xr_action := OpenXRAction.new()
	var xr_before := _value(_probe(), "owned_live=")
	var xr := str(store.call("api_openxr_accessors", xr_set.get_instance_id(), xr_action.get_instance_id()))
	print("API_OPENXR_ACCESSORS=", xr)
	_check(xr == "empty=true prop=true owns=true method=true cleared=true refused=true", "X25",
		"the OpenXR list accessors read back %s" % xr)
	_check(_value(_probe(), "owned_live=") == xr_before, "X25", "the OpenXR read leases did not return to baseline")
	_check(_value(_probe(), "boundary=") == 0.0, "X25", "an OpenXR refusal moved the boundary ledger")
	_check(xr_set.actions.is_empty(), "X25", "GDScript disagrees with the OpenXR actions clear")
	xr_action = null
	xr_set = null
	await get_tree().process_frame

# X22 (P5-302): the two unknown-class answers through *property syntax* — Callable (MultiplayerSpawner.spawn_function,
# SceneMultiplayer.auth_callback) and Object (a ray result's collider, 2D and 3D). X12 proved the accessor spelling;
# this proves the property spelling P5-302 generates takes the same owned channel, dual-channel with GDScript on the
# same objects: the empty / held / replaced / host-death / released Callable states, the hit / no-hit collider, and the
# wrong-class whole-call refusal. The held-copy and owned-reference ledgers must balance afterwards.
func _unknown_class_properties() -> void:
	var x22_spawner := MultiplayerSpawner.new()
	var x22_multiplayer := SceneMultiplayer.new()
	add_child(x22_spawner)
	var x22_calls := []
	var x22_ledger_before := _probe()
	var x22_empty := str(store.call("api_callable_property_read", x22_spawner.get_instance_id(), x22_multiplayer.get_instance_id(), 0))
	# The engine stores these closures; the retained copy Kotlin reads through the property runs them.
	x22_spawner.spawn_function = func(data): x22_calls.append("spawn:%s" % data)
	x22_multiplayer.auth_callback = func(peer_id, data): x22_calls.append("auth:%s:%s" % [peer_id, data])
	var x22_held := str(store.call("api_callable_property_read", x22_spawner.get_instance_id(), x22_multiplayer.get_instance_id(), 1))
	x22_spawner.spawn_function = func(data): x22_calls.append("spawn2:%s" % data)
	x22_multiplayer.auth_callback = func(peer_id, data): x22_calls.append("auth2:%s:%s" % [peer_id, data])
	var x22_replaced := str(store.call("api_callable_property_read", x22_spawner.get_instance_id(), x22_multiplayer.get_instance_id(), 2))
	# Write side: Kotlin clears and restores through property syntax; GDScript then calls the restored callable natively.
	var x22_write := str(store.call("api_callable_property_write", x22_spawner.get_instance_id(), x22_multiplayer.get_instance_id()))
	x22_spawner.spawn_function.call(99)
	x22_multiplayer.auth_callback.call(1, 99)
	# Host-death: a callable bound to a node that is then freed reads invalid and gives its hold back.
	var x22_target := Node.new()
	x22_spawner.spawn_function = Callable(x22_target, "get_name")
	x22_multiplayer.auth_callback = Callable(x22_target, "get_name")
	var x22_kept := str(store.call("api_callable_property_read", x22_spawner.get_instance_id(), x22_multiplayer.get_instance_id(), 3))
	x22_target.free()
	var x22_expired := str(store.call("api_callable_property_read", x22_spawner.get_instance_id(), x22_multiplayer.get_instance_id(), 4))
	var x22_ledger_after := _probe()
	print("API_CALLABLE_PROPERTY=", x22_empty, " | ", x22_held, " | ", x22_replaced, " | ", x22_write, " | ", x22_kept, " | ", x22_expired, " calls=", x22_calls)
	_check(x22_empty == "empty=true", "X22", "the empty Callable properties read %s" % x22_empty)
	_check(x22_held == "spawn_held=true auth_held=true spawn_ran=true auth_ran=true valid=true", "X22",
		"the held Callable properties read %s" % x22_held)
	_check(x22_replaced == "old_spawn=true new_spawn=true old_auth=true new_auth=true fresh_released=true", "X22",
		"the replaced Callable properties read %s" % x22_replaced)
	_check(x22_write == "cleared=true restored=true", "X22", "the Callable property write read %s" % x22_write)
	_check(x22_kept == "kept=true", "X22", "the host-bound Callable properties read %s" % x22_kept)
	_check(x22_expired == "expired_valid=false released=true again=false", "X22", "the expired Callable properties read %s" % x22_expired)
	_check(x22_calls == ["spawn:21", "auth:1:21", "spawn:5", "spawn2:5", "auth:1:5", "auth2:1:5", "spawn2:99", "auth2:1:99"],
		"X22", "the property copies and the native restore called %s" % str(x22_calls))
	for key in ["cb_held_live=", "owned_live="]:
		_check(_value(x22_ledger_after, key) == _value(x22_ledger_before, key), "X22",
			"%s moved %s -> %s across the Callable properties" % [key, _value(x22_ledger_before, key), _value(x22_ledger_after, key)])
	x22_spawner.free()
	x22_multiplayer = null

	# Collider 2D: a real ray query that hits a StaticBody2D, the collider read back through property syntax as the
	# right class (a node, id-only), and a no-hit query answering NIL — each compared with GDScript on the same result.
	var x22_wall := StaticBody2D.new()
	x22_wall.position = Vector2(100, 0)
	var x22_wall_shape := CollisionShape2D.new()
	var x22_rect := RectangleShape2D.new()
	x22_rect.size = Vector2(20, 100)
	x22_wall_shape.shape = x22_rect
	x22_wall.add_child(x22_wall_shape)
	add_child(x22_wall)
	for i in 3:
		await get_tree().physics_frame
	var x22_space := get_viewport().find_world_2d().direct_space_state
	var x22_params := PhysicsRayQueryParameters2D.create(Vector2(0, 0), Vector2(300, 0))
	var x22_result := PhysicsIntersectRayResult2D.new()
	var x22_hit := str(store.call("api_collider_property", x22_space.get_instance_id(), x22_params.get_instance_id(), x22_result.get_instance_id(), x22_wall.get_instance_id()))
	var x22_native_collider = x22_result.collider
	var x22_miss_params := PhysicsRayQueryParameters2D.create(Vector2(0, 0), Vector2(0, 300))
	var x22_miss_result := PhysicsIntersectRayResult2D.new()
	var x22_miss := str(store.call("api_collider_property_miss", x22_space.get_instance_id(), x22_miss_params.get_instance_id(), x22_miss_result.get_instance_id()))
	print("API_COLLIDER_PROPERTY=", x22_hit, " miss=", x22_miss, " native=", x22_native_collider)
	_check(x22_hit == "hit=true collider=true", "X22", "the 2D collider property read %s" % x22_hit)
	_check(x22_native_collider == x22_wall, "X22", "GDScript disagrees with the 2D collider: %s" % str(x22_native_collider))
	_check(x22_miss == "hit=false nil=true", "X22", "the 2D no-hit collider property read %s" % x22_miss)
	_check(x22_miss_result.collider == null, "X22", "GDScript disagrees with the 2D no-hit collider")

	# Collider 3D: a dedicated SubViewport owns a World3D so the query is self-contained, the same generated shape.
	var x22_viewport := SubViewport.new()
	x22_viewport.own_world_3d = true
	add_child(x22_viewport)
	var x22_wall3 := StaticBody3D.new()
	x22_wall3.position = Vector3(100, 0, 0)
	var x22_shape3 := CollisionShape3D.new()
	var x22_box := BoxShape3D.new()
	x22_box.size = Vector3(20, 100, 100)
	x22_shape3.shape = x22_box
	x22_wall3.add_child(x22_shape3)
	x22_viewport.add_child(x22_wall3)
	for i in 3:
		await get_tree().physics_frame
	var x22_space3 := x22_viewport.find_world_3d().direct_space_state
	var x22_params3 := PhysicsRayQueryParameters3D.create(Vector3(0, 0, 0), Vector3(300, 0, 0))
	var x22_result3 := PhysicsIntersectRayResult3D.new()
	var x22_hit3 := str(store.call("api_collider_property3d", x22_space3.get_instance_id(), x22_params3.get_instance_id(), x22_result3.get_instance_id(), x22_wall3.get_instance_id()))
	var x22_native3 = x22_result3.collider
	var x22_miss_params3 := PhysicsRayQueryParameters3D.create(Vector3(0, 0, 0), Vector3(0, 300, 0))
	var x22_miss_result3 := PhysicsIntersectRayResult3D.new()
	var x22_miss3 := str(store.call("api_collider_property3d_miss", x22_space3.get_instance_id(), x22_miss_params3.get_instance_id(), x22_miss_result3.get_instance_id()))
	print("API_COLLIDER_PROPERTY3D=", x22_hit3, " miss=", x22_miss3, " native=", x22_native3)
	_check(x22_hit3 == "hit=true collider=true", "X22", "the 3D collider property read %s" % x22_hit3)
	_check(x22_native3 == x22_wall3, "X22", "GDScript disagrees with the 3D collider: %s" % str(x22_native3))
	_check(x22_miss3 == "hit=false nil=true", "X22", "the 3D no-hit collider property read %s" % x22_miss3)
	_check(x22_miss_result3.collider == null, "X22", "GDScript disagrees with the 3D no-hit collider")

	# Wrong-class whole-call refusal: a wrapper pointed at an ordinary node, read through the collider property, is
	# refused by name at the receiver cast — caught inside the Kotlin function, so the boundary ledger stays at 0.
	var x22_plain := Node.new()
	var x22_wrong := str(store.call("api_collider_property_wrong", x22_plain.get_instance_id()))
	print("API_COLLIDER_PROPERTY_WRONG=", x22_wrong)
	_check(x22_wrong == "refused=true named=true", "X22", "the wrong-class collider property read %s" % x22_wrong)
	_check(_value(_probe(), "boundary=") == 0.0, "X22", "a property refusal moved the boundary ledger")
	x22_plain.free()
	x22_wall.free()
	x22_viewport.remove_child(x22_wall3)
	x22_wall3.free()
	remove_child(x22_viewport)
	x22_viewport.free()
	x22_params = null
	x22_result = null
	x22_miss_params = null
	x22_miss_result = null
	x22_params3 = null
	x22_result3 = null
	x22_miss_params3 = null
	x22_miss_result3 = null
	await get_tree().process_frame

# X23 (P5-303): the one Dictionary property whose engine answer keys are Arrays — `Translation.messages` builds
# `[msgctxt, msgid]` keys (translation.cpp:63) and an Array of translated strings per value. GDScript writes
# multi-context Array keys (the same msgid under two contexts), Kotlin reads them back through the named opt-in
# (EngineCall.arrayKeyDictionary), and GDScript independently reads the same object. Then the empty dictionary and a
# wrong-type key write, refused whole by the unchanged write path (SignalArguments.kt:210 still requires String keys).
func _array_key_dictionary() -> void:
	var x23_tr := Translation.new()
	x23_tr.messages = {["ctx1", "shared"]: ["翻译1"], ["ctx2", "shared"]: ["翻译2"]}
	_check(x23_tr.messages.size() == 2 and x23_tr.messages.keys()[0] is Array,
		"X23", "the multi-context setup wrote %s" % str(x23_tr.messages))
	var x23_read := str(store.call("api_array_key_dictionary", x23_tr.get_instance_id()))
	print("API_ARRAY_KEY_DICTIONARY=", x23_read)
	_check(x23_read == "size=2 rows=ctx1|shared=>翻译1;ctx2|shared=>翻译2 ctx1=翻译1 key_is_list=true",
		"X23", "the Array-key Dictionary read %s" % x23_read)
	# GDScript independently reads the same object through the engine's own get_message (StringName context), and
	# confirms the keys really are two-element Arrays. A direct `messages[["ctx1", "shared"]]` lookup is not used:
	# the engine's key Array holds StringName elements, which a GDScript String-literal Array does not equal.
	var x23_keys := x23_tr.messages.keys()
	_check(x23_tr.messages.size() == 2
			and x23_keys[0] is Array and x23_keys[0].size() == 2
			and x23_tr.get_message("shared", "ctx1") == "翻译1"
			and x23_tr.get_message("shared", "ctx2") == "翻译2",
		"X23", "GDScript disagrees with the multi-context read: %s" % str(x23_tr.messages))
	# Edges: the empty dictionary round-trips, and a wrong-type key write is refused whole with the prior value intact.
	var x23_edges := str(store.call("api_array_key_dictionary_edges", x23_tr.get_instance_id()))
	var x23_after := _probe()
	print("API_ARRAY_KEY_DICTIONARY_EDGES=", x23_edges)
	_check(x23_edges == "empty=size=0 setup=ok wrong=ERROR HashMap has no Variant spelling on this boundary kept=kept",
		"X23", "the Array-key Dictionary edges read %s" % x23_edges)
	# GDScript independently confirms the refused write left the prior value intact (the keep entry survived).
	_check(x23_tr.messages.size() == 1 and x23_tr.get_message("keep") == "kept",
		"X23", "GDScript disagrees with the kept value: %s" % str(x23_tr.messages))
	_check(_value(x23_after, "boundary=") == 0.0,
		"X23", "an Array-key refusal moved the boundary ledger: %s" % x23_after)
	# Translation is a Resource (RefCounted): nulling the reference is the release, not free().
	x23_tr = null
	await get_tree().process_frame

# P5-304 — the creation callback a custom physics server registration stores. The engine calls it only from
# PhysicsServer2DManager::new_server / new_default_server (physics_server_2d_manager.cpp:142/154), which run once at
# startup (Main::start, main.cpp:3893) before any script; neither is script-bound (_bind_methods binds only
# register_server / set_default_server, :94-95). So a runtime registration can never fire it in-process.
func _p5304_make_server() -> Object:
	p5304_created = true
	return PhysicsServer2DExtension.new()

# X24 (P5-304) — proves the custom-server registration -> callback -> unregistration path is untriggerable in the
# headless single-process scope, the TODO's named-refusal alternative for the PhysicsServer2D/3DExtension chain.
# Registration stores the callable (the archived duplicate-name ERR_FAIL_COND in p5304-registration-probe.log is the
# storage proof; set_default_server here succeeds only for a stored name, ERR_FAIL_COND(id == -1) otherwise). The
# callback fires neither on register nor on set_default ("no callback after disable"), the active PhysicsServer2D stays
# the startup default, and no unregister API exists. This is an engine-scope limit C# shares, not a binding gap.
func _physics_server_registration() -> void:
	p5304_created = false
	PhysicsServer2DManager.register_server("P5304KotlinProbe", _p5304_make_server)
	var fired_register: bool = p5304_created
	PhysicsServer2DManager.set_default_server("P5304KotlinProbe", 1000)
	var fired_default: bool = p5304_created
	var rid: RID = PhysicsServer2D.body_create()
	var active_ok: bool = rid.is_valid()
	PhysicsServer2D.free_rid(rid)
	print("API_PHYSICS_SERVER_REGISTER fired_on_register=%s fired_on_default=%s active_ok=%s"
			% [fired_register, fired_default, active_ok])
	_check(not fired_register and not fired_default, "X24",
		"the creation callback fired in-process: register=%s default=%s" % [fired_register, fired_default])
	_check(active_ok, "X24", "the active PhysicsServer2D is not the startup default")
	_check(_value(_probe(), "boundary=") == 0.0, "X24", "the registration probe moved the boundary ledger")

# X25 (P5-332): a typed-array answer carries its element type. C# emits Godot.Collections.Array<T> for every
# typedarray::T the dump declares; the Kotlin surface erased all 166 of them to List<Any?>, so each caller had to
# cast every element. The Kotlin cells declare the element type and cast nothing — against the erased surface that
# is 23 compile errors, archived in p5332-red-build.log. These three drivers are the runtime half: GDScript builds
# the same objects, reads them back through its own typed arrays, and compares.
func _typed_array_elements() -> void:
	var x25_code := CodeEdit.new()
	x25_code.code_completion_prefixes = PackedStringArray([".", "("])
	x25_code.line_length_guidelines = PackedInt32Array([80, 120])
	add_child(x25_code)
	var x25_control := Control.new()
	x25_control.accessibility_controls_nodes = [NodePath("../Peer"), NodePath("Child")]
	add_child(x25_control)
	var x25_library := MeshLibrary.new()
	x25_library.create_item(0)
	x25_library.set_item_mesh(0, BoxMesh.new())
	var x25_grid := GridMap.new()
	x25_grid.mesh_library = x25_library
	add_child(x25_grid)
	x25_grid.set_cell_item(Vector3i(1, 0, 2), 0)
	var x25_camera := Camera3D.new()
	add_child(x25_camera)
	await get_tree().process_frame
	var x25_answer := str(store.call("api_typed_array_elements", x25_code.get_instance_id(),
		x25_control.get_instance_id(), x25_grid.get_instance_id(), x25_camera.get_instance_id()))
	print("API_TYPED_ARRAY_ELEMENTS=", x25_answer)
	# GDScript's own typed arrays, rendered the same way — an independent read of the same engine answers.
	var x25_cells_text := ""
	for cell in x25_grid.get_used_cells():
		x25_cells_text += "%d:%d:%d," % [cell.x, cell.y, cell.z]
	var x25_line_text := ""
	for point in Geometry2D.bresenham_line(Vector2i(0, 0), Vector2i(3, 1)):
		x25_line_text += "%d:%d," % [point.x, point.y]
	var x25_expected := ("prefixes=true guidelines=true nodes=true dict=true cells=%s cells_by_item=true"
		+ " frustum=%d line=%s projections=%d cutouts=%d") % [
			x25_cells_text.trim_suffix(","), x25_camera.get_frustum().size(), x25_line_text.trim_suffix(","),
			XRServer.get_camera_projections(&"", 1.0, 0.1, 100.0).size(), DisplayServer.get_display_cutouts().size()]
	_check(x25_answer == x25_expected, "X25",
		"the typed element answers read %s, GDScript expects %s" % [x25_answer, x25_expected])
	# The element type is the engine's own declaration, not a guess: GDScript asks the same arrays what they hold.
	_check(x25_grid.get_used_cells().get_typed_builtin() == TYPE_VECTOR3I
			and Geometry2D.bresenham_line(Vector2i(0, 0), Vector2i(3, 1)).get_typed_builtin() == TYPE_VECTOR2I
			and x25_camera.get_frustum().get_typed_builtin() == TYPE_PLANE
			and x25_control.accessibility_controls_nodes.get_typed_builtin() == TYPE_NODE_PATH,
		"X25", "the engine's own element declarations disagree with the typed reads")
	_check(_value(_probe(), "boundary=") == 0.0, "X25", "a typed element read moved the boundary ledger")
	x25_code.free()
	x25_control.free()
	x25_grid.free()
	x25_camera.free()
	x25_library = null
	await get_tree().process_frame

# X25 containers: a Dictionary element (String keys), a Transform3D element, and the three row shapes — packed
# String, packed Byte and untyped Array. GDScript writes every value, Kotlin reads it back through the element type.
func _typed_array_containers() -> void:
	var x25_body := PhysicsServer2D.body_create()
	var x25_query := PhysicsRayQueryParameters2D.create(Vector2.ZERO, Vector2(10, 0))
	x25_query.exclude = [x25_body]
	var x25_skin := GLTFSkin.new()
	x25_skin.inverse_binds = [Transform3D(Basis.IDENTITY, Vector3(1, 2, 3))]
	var x25_model := GLTFObjectModelProperty.new()
	x25_model.json_pointers = [PackedStringArray(["nodes", "0"]), PackedStringArray(["materials", "1"])]
	var x25_state := GLTFState.new()
	x25_state.buffers = [PackedByteArray([0, 127, 255]), PackedByteArray()]
	var x25_ogg := OggPacketSequence.new()
	x25_ogg.packet_data = [[PackedByteArray([0, 127, 255])], []]
	var x25_answer := str(store.call("api_typed_array_containers", x25_query.get_instance_id(),
		x25_skin.get_instance_id(), x25_model.get_instance_id(), x25_state.get_instance_id(),
		x25_ogg.get_instance_id()))
	print("API_TYPED_ARRAY_CONTAINERS=", x25_answer)
	var x25_square := PackedVector2Array([Vector2(0, 0), Vector2(4, 0), Vector2(4, 4), Vector2(0, 4)])
	var x25_shifted := PackedVector2Array([Vector2(2, 2), Vector2(6, 2), Vector2(6, 6), Vector2(2, 6)])
	var x25_clipped := Geometry2D.intersect_polygons(x25_square, x25_shifted)
	var x25_clipped_row := x25_clipped[0].size() if x25_clipped.size() > 0 else -1
	var x25_expected := "exclude=true binds=true pointers=true buffers=true packets=true clipped=%d/%d" % [
		x25_clipped.size(), x25_clipped_row]
	_check(x25_answer == x25_expected, "X25",
		"the typed container answers read %s, GDScript expects %s" % [x25_answer, x25_expected])
	_check(x25_query.exclude.get_typed_builtin() == TYPE_RID
			and x25_skin.inverse_binds.get_typed_builtin() == TYPE_TRANSFORM3D
			and x25_model.json_pointers.get_typed_builtin() == TYPE_PACKED_STRING_ARRAY
			and x25_state.buffers.get_typed_builtin() == TYPE_PACKED_BYTE_ARRAY
			and x25_ogg.packet_data.get_typed_builtin() == TYPE_ARRAY
			and x25_clipped.get_typed_builtin() == TYPE_PACKED_VECTOR2_ARRAY,
		"X25", "the engine's own container element declarations disagree with the typed reads")
	_check(_value(_probe(), "boundary=") == 0.0, "X25", "a typed container read moved the boundary ledger")
	PhysicsServer2D.free_rid(x25_body)
	x25_query = null
	x25_skin = null
	x25_model = null
	x25_state = null
	x25_ogg = null
	await get_tree().process_frame

# X25 contacts: collide_shape answers the contact points themselves. A circle overlapping the 2D wall and a sphere
# overlapping the 3D wall, each in its own world; GDScript counts the same contacts through its own typed array.
func _typed_array_shape() -> void:
	var x25_wall := StaticBody2D.new()
	var x25_wall_shape := CollisionShape2D.new()
	var x25_rect := RectangleShape2D.new()
	x25_rect.size = Vector2(20, 100)
	x25_wall_shape.shape = x25_rect
	x25_wall.add_child(x25_wall_shape)
	x25_wall.position = Vector2(30, 0)
	add_child(x25_wall)
	var x25_circle := CircleShape2D.new()
	x25_circle.radius = 10.0
	var x25_params := PhysicsShapeQueryParameters2D.new()
	x25_params.shape = x25_circle
	x25_params.transform = Transform2D(0.0, Vector2(30, 0))
	var x25_viewport := SubViewport.new()
	x25_viewport.own_world_3d = true
	add_child(x25_viewport)
	var x25_wall3 := StaticBody3D.new()
	x25_wall3.position = Vector3(30, 0, 0)
	var x25_shape3 := CollisionShape3D.new()
	var x25_box := BoxShape3D.new()
	x25_box.size = Vector3(20, 100, 100)
	x25_shape3.shape = x25_box
	x25_wall3.add_child(x25_shape3)
	x25_viewport.add_child(x25_wall3)
	var x25_sphere := SphereShape3D.new()
	x25_sphere.radius = 10.0
	var x25_params3 := PhysicsShapeQueryParameters3D.new()
	x25_params3.shape = x25_sphere
	x25_params3.transform = Transform3D(Basis.IDENTITY, Vector3(30, 0, 0))
	for i in 3:
		await get_tree().physics_frame
	var x25_space := get_viewport().find_world_2d().direct_space_state
	var x25_space3 := x25_viewport.find_world_3d().direct_space_state
	var x25_answer := str(store.call("api_typed_array_shape", x25_space.get_instance_id(),
		x25_params.get_instance_id(), x25_space3.get_instance_id(), x25_params3.get_instance_id()))
	print("API_TYPED_ARRAY_SHAPE=", x25_answer)
	var x25_contacts := x25_space.collide_shape(x25_params)
	var x25_contacts3 := x25_space3.collide_shape(x25_params3)
	var x25_expected := "contacts2=%d contacts3=%d finite2=true finite3=true" % [
		x25_contacts.size(), x25_contacts3.size()]
	_check(x25_answer == x25_expected, "X25",
		"the typed contact answers read %s, GDScript expects %s" % [x25_answer, x25_expected])
	_check(x25_contacts.size() > 0 and x25_contacts3.size() > 0
			and x25_contacts.get_typed_builtin() == TYPE_VECTOR2
			and x25_contacts3.get_typed_builtin() == TYPE_VECTOR3,
		"X25", "the contact arrays are empty or not the element type the dump declares")
	_check(_value(_probe(), "boundary=") == 0.0, "X25", "a typed contact read moved the boundary ledger")
	x25_wall.free()
	x25_viewport.remove_child(x25_wall3)
	x25_wall3.free()
	remove_child(x25_viewport)
	x25_viewport.free()
	x25_params = null
	x25_params3 = null
	x25_circle = null
	x25_sphere = null
	await get_tree().process_frame

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("API_FAIL ", case, ": ", detail)
