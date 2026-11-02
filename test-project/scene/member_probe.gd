extends Node

# B2 acceptance: the attribute channel's second answer — `obj.method_name` on a Kotlin script.
#
# `store.kotlin_hello` in GDScript is one GET_NAMED opcode, which for an OBJECT Variant is `Object::get`, which asks
# the script instance and stops the moment the answer is false. The engine's own "this name is a method, here is a
# `Callable`" branch is inside the *native* getter, for ClassDB members, so an extension script gets no method
# fallback from the engine at all. Each group below measures one consequence of answering that lookup here:
#
#  * **B/C** read a zero-argument and a two-argument method as attributes. The handle has to be valid, name itself,
#    point at the scripted object, and report the arity the published method list says — `get_argument_count()` is
#    what the Connections panel's bind-arguments control is built from, and it reaches this binding through
#    `ScriptInstanceExtension::get_method_argument_count`, whose answer used to be "not valid, 0".
#  * **D** hands the handle back *into* Kotlin as a declared `Callable` parameter and calls it from inside the
#    script, which is the store-a-callback shape a game actually writes.
#  * **E** is the signal half of the same lookup: `store.kotlin_pinged` must be a real `Signal` the driver can
#    `connect()` to a *method attribute*, with no `connect(String, String)` spelling anywhere.
#  * **F** is what must not change: a declared property still answers text, a native property still answers its
#    value, and a native method still comes back from the native path rather than from us — including its arity,
#    which the script instance now has to *decline* so that ClassDB answers it.
#  * **G** is the refusal: a name that is neither property, method nor signal produces no handle on any counter.
#  * **H** is the refusal *through* a handle — wrong arity, wrong type — where the ledger, not the printed wording,
#    says the body never ran.
#  * **I** is the editor's own read: `Object::get_method_list()` merges the script instance's list
#    (core/object/object.cpp:689-692) and the panel fills its method tree from that
#    (editor/scene/connections_dialog.cpp:407), so the entry, its argument names and its signal declaration are the
#    measurable part of #18. **The machine read is not the GUI**: the panel's listing and its connect button still
#    have to be clicked (#18 stays open until then).
#  * **J** keeps the method handle, the signal handle and the handler across two `process_frame` awaits, then calls
#    and connects through them — a handle that only lives for its own frame cannot be stored in a field, which is
#    what every game does with one.
#  * **K** frees the scripted node while the handles are alive. `Callable` resolves its object through `ObjectDB` at
#    call time (core/variant/callable.cpp:60-67), so the standard answer is *invalid* and a refusal, not a crash and
#    not a Kotlin-side keep; `Signal::connect` on a dead object answers an `Error` (callable.cpp:541-543).
#  * **L** mounts a **second Kotlin script** under the same method name on a live node and calls the handle taken
#    before the swap: the handle is an `(object, name)` pair, so it runs the new body. After `set_script(null)` the
#    same handle is the engine's own "nonexistent function" refusal and the attribute answers nothing.
#  * **M** passes the two tail arguments the Connections panel offers — `Callable.bind(2, 40)` wrapped in the
#    engine's bind-callable, and `CONNECT_PERSIST`, which has to survive into `get_signal_connection_list`.

const STORE_PATH := "res://scripts/member_store.kt"

var failures := 0
var store_script = null
var store = null
var host = null

func _ready() -> void:
	print("MEMBER_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = ResourceLoader.load(STORE_PATH)
	_check(store_script != null and store_script.get_class() == "KotlinScript", "A",
		"member_store.kt loaded as %s" % ("null" if store_script == null else store_script.get_class()))
	if store_script == null:
		_finish()
		return

	# Two owners, one script: a scripted `Resource` and a `Node2D`, so the native member path is in the room.
	store = Resource.new()
	store.set_script(store_script)
	host = Node2D.new()
	host.name = "host"
	host.set_script(store_script)
	add_child(host)

	var head := _probe()
	print("MEMBER_HEAD_STATE=", head)
	_check(_value(head, "instances_alive=") == 2.0, "A", "the two scripted owners did not both attach: %s" % head)
	_check(_value(head, "method_get_fail=") == 0.0, "A", "a handle failed to form before the first case: %s" % head)
	_check(_value(head, "signal_get_fail=") == 0.0, "A", "a signal failed to form before the first case: %s" % head)
	_check(_value(head, "boundary=") == 0.0, "A", "a boundary fault happened before the test started: %s" % head)

	# B: the attribute form of a zero-argument method.
	#
	# Every engine-visible read happens before the ledger snapshot below it: an assertion that calls
	# `get_argument_count()` twice (once to test, once to print) is two answers, and a delta measured against a
	# snapshot taken in the middle of the case would report half of them. The answers go into locals instead.
	var before_b := _probe()
	var hello: Variant = store.kotlin_hello
	var answer_b: Variant = hello.call()
	var arity_b = hello.get_argument_count()
	var state_b := str(store.call("kotlin_state"))
	var after_b := _probe()
	print("MEMBER_METHOD_STATE=", after_b, " ", state_b)
	_check(typeof(hello) == TYPE_CALLABLE, "B", "store.kotlin_hello answered %s (%s)" % [str(hello), typeof(hello)])
	_check(hello.is_valid(), "B", "the handle for a declared method is not valid: %s" % state_b)
	_check(hello.get_method() == &"kotlin_hello", "B", "the handle names %s" % str(hello.get_method()))
	_check(hello.get_object() == store, "B", "the handle's object is not the scripted resource")
	_check(int(arity_b) == 0, "B", "the handle reports %s arguments" % str(arity_b))
	_check(str(answer_b) == "hello", "B", "calling the handle answered %s" % str(answer_b))
	_check(hello == Callable(store, "kotlin_hello"), "B", "the attribute handle and the constructed one differ: %s" % str(hello))
	_check(_delta(before_b, after_b, "method_get_ok=") == 1.0, "B",
		"%d handles formed for one attribute read: %s" % [_delta(before_b, after_b, "method_get_ok="), after_b])
	_check(_delta(before_b, after_b, "prop_miss=") == 1.0, "B", "the lookup did not miss the property table first")
	_check(_delta(before_b, after_b, "arity_ok=") == 1.0, "B",
		"%d arity answers for one question, expected 1: %s" % [_delta(before_b, after_b, "arity_ok="), after_b])
	_check(_field(state_b, "calls=") == "1", "B", "the body ran %s times, expected once: %s" % [_field(state_b, "calls="), state_b])

	# C: two arguments, and the arity the published list carries.
	var before_c := _probe()
	var add: Variant = store.kotlin_add
	var sum_c: Variant = add.call(2, 40)
	var arity_c = add.get_argument_count()
	var after_c := _probe()
	print("MEMBER_ARITY_STATE=", after_c)
	_check(typeof(add) == TYPE_CALLABLE, "C", "store.kotlin_add answered %s" % str(add))
	_check(int(arity_c) == 2, "C", "the handle reports %s arguments" % str(arity_c))
	_check(int(sum_c) == 42, "C", "calling with two arguments answered %s" % str(sum_c))
	_check(_delta(before_c, after_c, "method_get_ok=") == 1.0, "C",
		"%d handles formed, expected 1: %s" % [_delta(before_c, after_c, "method_get_ok="), after_c])
	_check(_delta(before_c, after_c, "method_get_fail=") == 0.0, "C", "a declared method refused to form a handle")
	_check(_delta(before_c, after_c, "arity_ok=") == 1.0, "C",
		"%d arity answers from the script table, expected 1: %s" % [_delta(before_c, after_c, "arity_ok="), after_c])
	_check(_delta(before_c, after_c, "arity_miss=") == 0.0, "C", "a declared method answered invalid arity")

	# D: the handle crosses back into Kotlin as a declared `Callable` and is called from there.
	var before_d := _probe()
	var doubled: Variant = store.kotlin_doubled
	var described := str(store.call("kotlin_describe", doubled))
	var invoked := str(store.call("kotlin_invoke", doubled, 21))
	var after_d := _probe()
	print("MEMBER_HANDLE_BACK=", described, " ", invoked, " ", after_d)
	_check(described == "valid=true borrowed=true", "D", "the script saw the handle as %s" % described)
	_check(invoked == "called=true saw=42", "D", "calling it from inside Kotlin answered %s" % invoked)
	# Four reads, not two: `kotlin_describe` takes the handle, `kotlin_invoke` takes the handle and the amount, and
	# the body's own `handle.call(amount)` runs `kotlin_doubled`, whose int argument is read a third and fourth time.
	_check(_delta(before_d, after_d, "arg_reads=") == 4.0, "D",
		"%d arguments were read, expected 4: %s" % [_delta(before_d, after_d, "arg_reads="), after_d])
	_check(_delta(before_d, after_d, "method_get_ok=") == 1.0, "D",
		"%d handles formed, expected 1: %s" % [_delta(before_d, after_d, "method_get_ok="), after_d])

	# E: the signal half of the same lookup — a real `Signal`, connected to a method attribute.
	#
	# `Signal.connect` answers an `Error` (OK = 0), so the pass is `== OK`; `Signal.disconnect` answers **void** in
	# Godot 4, so the measurable answer is the engine's own `is_connected` reading after the call, never a truthy
	# return value. Both spellings are the engine's, not this binding's: core/variant/callable.cpp:541-559.
	var before_e := _probe()
	var pinged: Variant = store.kotlin_pinged
	var on_ping: Variant = store.kotlin_on_ping
	var connected = pinged.connect(on_ping)
	store.emit_signal("kotlin_pinged", 7)
	var state_e := str(store.call("kotlin_state"))
	pinged.disconnect(on_ping)
	var still_connected = pinged.is_connected(on_ping)
	var after_e := _probe()
	print("MEMBER_SIGNAL_STATE=", after_e, " ", state_e)
	_check(typeof(pinged) == TYPE_SIGNAL, "E", "store.kotlin_pinged answered %s (%s)" % [str(pinged), typeof(pinged)])
	_check(pinged.get_name() == &"kotlin_pinged", "E", "the signal is named %s" % str(pinged.get_name()))
	_check(pinged.get_object() == store, "E", "the signal's object is not the scripted resource")
	_check(typeof(on_ping) == TYPE_CALLABLE, "E", "store.kotlin_on_ping answered %s" % str(on_ping))
	_check(int(connected) == OK, "E", "connecting a Kotlin signal to a Kotlin method handle answered %s" % str(connected))
	_check(state_e.contains("pings=1"), "E", "the attribute-connected handler did not arrive: %s" % state_e)
	_check(state_e.contains("ping=7"), "E", "the handler saw a different argument: %s" % state_e)
	_check(not still_connected, "E", "the connection outlived disconnect")
	_check(_delta(before_e, after_e, "signal_get_ok=") == 1.0, "E",
		"%d signal handles formed for one attribute read" % _delta(before_e, after_e, "signal_get_ok="))
	_check(_delta(before_e, after_e, "method_get_ok=") == 1.0, "E",
		"%d method handles formed, expected the handler only" % _delta(before_e, after_e, "method_get_ok="))
	_check(_delta(before_e, after_e, "arg_reads=") == 1.0, "E",
		"the handler read %d arguments, expected 1" % _delta(before_e, after_e, "arg_reads="))
	_check(_delta(before_e, after_e, "signal_get_fail=") == 0.0, "E", "a declared signal refused to form")

	# F: what must not change. The property channel answers text, and the native channel answers the node.
	var before_f := _probe()
	var label_value: Variant = store.label
	host.position = Vector2(3, 4)
	var position_value: Variant = host.position
	var native_handle: Variant = host.get_child
	var native_arity: Variant = native_handle.get_argument_count()
	var host_hello: Variant = host.kotlin_hello
	var state_f := str(store.call("kotlin_state"))
	var after_f := _probe()
	print("MEMBER_SHADOW_STATE=", after_f, " ", str(host.position))
	_check(typeof(label_value) == TYPE_STRING and str(label_value) == "memberstore", "F",
		"a declared property answered %s (%s)" % [str(label_value), typeof(label_value)])
	_check(position_value == Vector2(3, 4), "F", "a native property was shadowed: %s" % str(position_value))
	_check(typeof(native_handle) == TYPE_CALLABLE and native_handle.get_method() == &"get_child", "F",
		"a native method came back as %s" % str(native_handle))
	# `host` carries a Kotlin script, so the arity question reaches this binding before ClassDB does. Answering it
	# with a real count for a name we do not declare would report `get_child` as a zero-argument method; the
	# published native entry is the number the engine's own answer has to match.
	var native_entry: Array = _published_args(host.get_method_list(), "get_child")
	_check(int(native_arity) == native_entry.size(), "F",
		"get_child reported %d arguments, its ClassDB entry publishes %d" % [int(native_arity), native_entry.size()])
	_check(_delta(before_f, after_f, "arity_miss=") == 1.0, "F",
		"%d invalid-arity answers, expected the one native question: %s" % [_delta(before_f, after_f, "arity_miss="), after_f])
	_check(host_hello.get_object() == host, "F", "the node instance's handle pointed elsewhere: %s" % str(host_hello))
	_check(_delta(before_f, after_f, "method_get_fail=") == 0.0, "F", "a handle this batch can form was refused")
	_check(_field(state_f, "label=") == "memberstore", "F", "the script's own label read %s" % _field(state_f, "label="))

	# G: a name that is nothing at all answers nil on every channel and touches no handle counter.
	var before_g := _probe()
	var missing = store.get("kotlin_nosuch")
	var has_missing = store.has_method("kotlin_nosuch")
	var by_string := str(store.get("label"))
	var after_g := _probe()
	print("MEMBER_MISS_STATE=", after_g)
	_check(missing == null, "G", "an undeclared name answered %s" % str(missing))
	_check(not has_missing, "G", "has_method answered true for kotlin_nosuch")
	_check(by_string == "memberstore", "G", "get(\"label\") answered %s" % by_string)
	_check(_delta(before_g, after_g, "method_get_ok=") == 0.0, "G", "an undeclared name formed a handle")
	_check(_delta(before_g, after_g, "signal_get_ok=") == 0.0, "G", "an undeclared name formed a signal")

	# H: refusals through a handle. Each bad call is in its own frame, because an engine refusal aborts the caller.
	var calls_h := _field(str(store.call("kotlin_state")), "calls=")
	var before_h := _probe()
	var hello_again: Variant = store.kotlin_hello
	var add_again: Variant = store.kotlin_add
	var too_many = _one_arg(hello_again)
	var wrong_type = _text_arg(add_again)
	var after_h := _probe()
	print("MEMBER_REFUSAL_STATE=", after_h)
	_check(too_many == null, "H", "a zero-argument handle accepted an argument: %s" % str(too_many))
	_check(wrong_type == null, "H", "a StringName was accepted where the declaration says int: %s" % str(wrong_type))
	_check(_delta(before_h, after_h, "err_too_many=") == 1.0, "H",
		"%d arity refusals, expected 1: %s" % [_delta(before_h, after_h, "err_too_many="), after_h])
	_check(_delta(before_h, after_h, "err_invalid_argument=") == 1.0, "H",
		"%d type refusals, expected 1: %s" % [_delta(before_h, after_h, "err_invalid_argument="), after_h])
	_check(_field(str(store.call("kotlin_state")), "calls=") == calls_h, "H", "a refused handle call ran the body")

	# I: the read the editor itself performs — the merged method list carries the entry and its argument names.
	var listed: Variant = _method(host.get_method_list(), "kotlin_add")
	var declared_args: Array = _published_args(host.get_method_list(), "kotlin_add")
	var listed_hello: Variant = _method(host.get_method_list(), "kotlin_hello")
	var listed_signal: Variant = _method(store.get_signal_list(), "kotlin_pinged")
	print("MEMBER_EDITOR_LIST=", str(declared_args), " hello=", str(listed_hello != null),
		" signal=", str(listed_signal != null))
	_check(listed != null, "I", "kotlin_add is not in Object.get_method_list()")
	_check(declared_args.size() == 2, "I", "the panel would offer %d bind arguments" % declared_args.size())
	if declared_args.size() == 2:
		_check(int(declared_args[0]["type"]) == TYPE_INT and str(declared_args[0]["name"]) == "left", "I",
			"the first argument published as %s" % str(declared_args[0]))
	_check(listed_hello != null, "I", "kotlin_hello is not in the merged method list")
	_check(listed_signal != null, "I", "kotlin_pinged is not in Object.get_signal_list()")

	# J: a handle has to outlive the frame that produced it — that is the whole point of storing one in a field.
	# Nothing here is a Kotlin-side keep: the driver holds the engine's `(object, method)` Variant across two frames.
	var before_j := _probe()
	var held: Variant = store.kotlin_doubled
	var held_signal: Variant = store.kotlin_pinged
	var held_handler: Variant = store.kotlin_on_ping
	await get_tree().process_frame
	await get_tree().process_frame
	var framed_j: Variant = held.call(5)
	var joined = held_signal.connect(held_handler)
	store.emit_signal("kotlin_pinged", 11)
	var state_j := str(store.call("kotlin_state"))
	held_signal.disconnect(held_handler)
	var still_j = held_signal.is_connected(held_handler)
	var after_j := _probe()
	print("MEMBER_CROSS_FRAME=", str(framed_j), " ", state_j, " ", after_j)
	_check(held.is_valid(), "J", "the method handle expired with the frame that made it")
	_check(held.get_object() == store, "J", "the held handle no longer points at the scripted resource")
	_check(str(framed_j) == "doubled=10", "J", "a held handle answered %s" % str(framed_j))
	_check(held_signal.get_object() == store, "J", "the held signal lost its object")
	_check(int(joined) == OK, "J", "connecting after two frames answered %s" % str(joined))
	_check(state_j.contains("pings=2"), "J", "the cross-frame connection did not arrive: %s" % state_j)
	_check(state_j.contains("ping=11"), "J", "the cross-frame emission carried %s" % state_j)
	_check(not still_j, "J", "the cross-frame connection outlived its disconnect")
	_check(_delta(before_j, after_j, "method_get_ok=") == 2.0, "J",
		"%d method handles formed, expected the target and the handler: %s" % [_delta(before_j, after_j, "method_get_ok="), after_j])
	_check(_delta(before_j, after_j, "signal_get_ok=") == 1.0, "J", "the held signal was not formed once")

	# K: the host dies while the handle lives. Godot's answer for an `(object, method)` pair whose object is gone is
	# an *invalid* callable that refuses at call time (core/variant/callable.cpp:60-67 resolves through ObjectDB),
	# and a signal whose object is gone answers `ERR_UNCONFIGURED` (callable.cpp:541-543). Either way nothing of
	# ours is consulted — which is the half that has to be measured, not assumed.
	var doomed = Node2D.new()
	doomed.name = "doomed"
	var before_k := _probe()
	doomed.set_script(store_script)
	add_child(doomed)
	var doomed_handle: Variant = doomed.kotlin_hello
	var doomed_signal: Variant = doomed.kotlin_pinged
	doomed.free()
	await get_tree().process_frame
	await get_tree().process_frame
	var valid_k = doomed_handle.is_valid()
	var object_k: Variant = doomed_handle.get_object()
	var called_k = _call0(doomed_handle)
	var persist_k = doomed_signal.connect(held_handler)
	var after_k := _probe()
	print("MEMBER_DEAD_HOST=", str(valid_k), " object=", str(object_k), " ", after_k)
	_check(not valid_k, "K", "a handle whose object was freed still reports itself valid")
	_check(object_k == null, "K", "the dead handle answered an object: %s" % str(object_k))
	_check(called_k == null, "K", "calling a dead object's method answered %s" % str(called_k))
	_check(int(persist_k) != OK, "K", "connecting a signal on a freed object answered OK: %s" % str(persist_k))
	_check(_delta(before_k, after_k, "method_get_ok=") == 1.0, "K",
		"%d handles formed for the doomed node's one attribute read" % _delta(before_k, after_k, "method_get_ok="))
	_check(_delta(before_k, after_k, "signal_get_ok=") == 1.0, "K",
		"%d signals formed for the doomed node's one attribute read" % _delta(before_k, after_k, "signal_get_ok="))
	# The dead object is gone from the ledger too: its instance was released with it, none stayed alive, and no live
	# object was ever named dead.
	_check(_delta(before_k, after_k, "instance_create=") == 1.0, "K",
		"%d script instances created for one mounted node: %s" % [_delta(before_k, after_k, "instance_create="), after_k])
	_check(_delta(before_k, after_k, "instance_free=") == 1.0, "K",
		"%d script instances released when the node was freed: %s" % [_delta(before_k, after_k, "instance_free="), after_k])
	_check(_delta(before_k, after_k, "instances_alive=") == 0.0, "K",
		"a script instance outlived the node it was mounted on: %s" % after_k)
	_check(_delta(before_k, after_k, "obj_gone=") == 0.0, "K", "the binding called a live object gone: %s" % after_k)
	doomed_handle = null
	doomed_signal = null
	doomed = null

	# L: the same name under a different script. `swapped.kotlin_hello` is the engine's `(object, "kotlin_hello")`, so
	# the call resolves against whatever instance the object carries at *call* time — a handle is not a captured
	# closure. `MemberStoreB.kotlin_hello` answers differently on purpose, and after `set_script(null)` the name
	# resolves to no instance at all, which is the engine's ordinary refusal rather than a Kotlin-side guess.
	var script_b = ResourceLoader.load("res://scripts/member_store_b.kt")
	_check(script_b != null, "L", "member_store_b.kt did not load")
	if script_b == null:
		_finish()
		return
	var swapped = Node2D.new()
	swapped.name = "swapped"
	var before_l := _probe()
	swapped.set_script(store_script)
	add_child(swapped)
	var swap_handle: Variant = swapped.kotlin_hello
	var answer_l0: Variant = swap_handle.call()
	swapped.set_script(script_b)
	var answer_l1: Variant = swap_handle.call()
	var fresh_l: Variant = swapped.kotlin_hello
	var answer_l2: Variant = fresh_l.call()
	var state_l := str(fresh_l.get_method())
	var script_l: Variant = swapped.get_script()
	swapped.set_script(null)
	var answer_l3 = _call0(swap_handle)
	var attribute_l: Variant = swapped.get("kotlin_hello")
	var after_l := _probe()
	print("MEMBER_SWAP_STATE=", str(answer_l0), " ", str(answer_l1), " ", str(answer_l2), " script=", str(script_l),
		" refused=", str(answer_l3), " attribute=", str(attribute_l), " ", after_l)
	_check(str(answer_l0) == "hello", "L", "the node's own script answered %s" % str(answer_l0))
	_check(str(answer_l1) == "hello-from-b", "L",
		"the handle kept the old instance instead of resolving the name: %s" % str(answer_l1))
	_check(str(answer_l2) == "hello-from-b", "L", "a handle formed after the swap answered %s" % str(answer_l2))
	_check(state_l == &"kotlin_hello", "L", "the swapped handle names %s" % state_l)
	_check(script_l == script_b, "L", "set_script did not change the mounted script: %s" % str(script_l))
	_check(answer_l3 == null, "L", "a handle still resolved after the script was removed: %s" % str(answer_l3))
	_check(attribute_l == null, "L", "a scriptless node answered an attribute for a Kotlin method: %s" % str(attribute_l))
	_check(_delta(before_l, after_l, "method_get_ok=") == 2.0, "L",
		"%d handles formed, expected the pre-swap and post-swap reads: %s" % [_delta(before_l, after_l, "method_get_ok="), after_l])
	# Two mounts and two releases on one object: each `set_script` put a new instance on it and the engine released
	# the one that was there, and `set_script(null)` left it with none. Nothing keeps a script the node no longer
	# uses, and nothing leaks an instance the swap made redundant.
	_check(_delta(before_l, after_l, "instance_create=") == 2.0, "L",
		"%d instances mounted, expected MemberStore then MemberStoreB: %s" %
		[_delta(before_l, after_l, "instance_create="), after_l])
	_check(_delta(before_l, after_l, "instance_free=") == 2.0, "L",
		"%d instances released, expected the swapped-out one and the removed one: %s" %
		[_delta(before_l, after_l, "instance_free="), after_l])
	_check(_delta(before_l, after_l, "instances_alive=") == 0.0, "L",
		"the swap left a script instance behind: %s" % after_l)
	_check(_value(after_l, "instances_alive=") == 2.0, "L",
		"only the resource and the host should still carry an instance: %s" % after_l)
	swap_handle = null
	fresh_l = null
	script_b = null
	swapped.free()
	swapped = null

	# M: the two tail arguments the Connections panel passes — `Callable.bind(…)`, which wraps our callable in the
	# engine's own bind callable and calls it with the bound arguments prepended, and the CONNECT_PERSIST flag,
	# which the engine records in the connection it publishes.
	var before_m := _probe()
	var bound: Variant = store.kotlin_add.bind(2, 40)
	var answer_m0: Variant = bound.call()
	var persist_connected = pinged.connect(on_ping, Object.CONNECT_PERSIST)
	var listed_m: Array = store.get_signal_connection_list("kotlin_pinged")
	store.emit_signal("kotlin_pinged", 3)
	var state_m := str(store.call("kotlin_state"))
	pinged.disconnect(on_ping)
	var after_m := _probe()
	print("MEMBER_BIND_STATE=", str(answer_m0), " connections=", str(listed_m), " ", state_m, " ", after_m)
	_check(bound.is_valid(), "M", "a bound Kotlin callable is not valid")
	_check(int(answer_m0) == 42, "M", "bind(2, 40) then call() answered %s" % str(answer_m0))
	_check(int(persist_connected) == OK, "M", "connecting with CONNECT_PERSIST answered %s" % str(persist_connected))
	_check(listed_m.size() == 1, "M", "the engine lists %d connections for one connect: %s" % [listed_m.size(), str(listed_m)])
	if listed_m.size() == 1:
		_check(int(listed_m[0]["flags"]) & Object.CONNECT_PERSIST != 0, "M",
			"the published connection lost its flag: %s" % str(listed_m[0]))
	_check(state_m.contains("pings=3") and state_m.contains("ping=3"), "M",
		"the persisted connection did not arrive: %s" % state_m)
	_check(_delta(before_m, after_m, "method_get_ok=") == 1.0, "M",
		"%d handles formed, expected the bound method only: %s" % [_delta(before_m, after_m, "method_get_ok="), after_m])
	bound = null

	# O: give everything back and read the ledger at rest.
	pinged = null
	on_ping = null
	hello = null
	add = null
	doubled = null
	host_hello = null
	native_handle = null
	held = null
	held_signal = null
	held_handler = null
	bound = null
	store = null
	store_script = null
	script_l = null
	host.free()
	host = null
	await get_tree().process_frame
	await get_tree().process_frame
	var tail := _probe()
	print("MEMBER_TAIL_STATE=", tail)
	_check(_value(tail, "instances_alive=") == 0.0, "O", "script instances outlived their owners: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "O", "a Script reference was left held: %s" % tail)
	_check(_value(tail, "method_get_fail=") == 0.0, "O", "a declared method never produced a handle: %s" % tail)
	_check(_value(tail, "signal_get_fail=") == 0.0, "O", "a declared signal never produced a handle: %s" % tail)
	_check(_value(tail, "boundary=") == 0.0, "O", "a Kotlin fault reached the boundary: %s" % tail)
	_check(_value(tail, "name_fail=") == 0.0, "O", "a name write was refused: %s" % tail)
	_check(_value(tail, "sig_arg_refused=") == 0.0, "O", "an emission argument was refused: %s" % tail)
	_check(_value(tail, "obj_gone=") == 0.0, "O", "a live object was named gone: %s" % tail)
	_check(_value(tail, "conn_live=") == _value(tail, "conn_handout_live="), "O", "a connection outlived the scene: %s" % tail)
	_finish()

func _finish() -> void:
	print("MEMBER_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "member_probe", failures)

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _field(text: String, key: String) -> String:
	var index := text.find(key)
	if index < 0:
		return "-1"
	var rest := text.substr(index + key.length())
	var stop := rest.find(" ")
	return rest if stop < 0 else rest.substr(0, stop)

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

# A missing entry is an empty list, not a crash: the assertion that reads this reports the count as 0 rather than
# aborting the frame that is trying to measure it.
func _published_args(list: Array, name: String) -> Array:
	var entry: Variant = _method(list, name)
	return [] if entry == null else entry["args"]

# One bad call per frame: the engine prints the refusal *and* aborts the function that raised it.
func _one_arg(handle: Callable) -> Variant:
	return handle.call(1)

func _text_arg(handle: Callable) -> Variant:
	return handle.call(&"text", 2)

# A zero-argument call through a handle that no longer resolves — to a dead object or onto a node whose script was
# removed. Both are engine refusals that abort the calling frame, so each one gets its own frame here.
func _call0(handle: Callable) -> Variant:
	return handle.call()

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("MEMBER_FAIL ", case, ": ", detail)
