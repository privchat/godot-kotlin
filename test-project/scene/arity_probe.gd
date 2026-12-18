extends Node

# B5c/#52 acceptance: default arguments and arity overloads, measured at the call site.
#
# A default argument is *two* mechanisms here, and a driver that only checks the returned value cannot tell them
# apart:
#
#  * the **metadata** half — the values published in the class's method list, which the Inspector, the docs and
#    `Object.get_method_list()` read (groups D and E);
#  * the **substitution** half — the value the generated entry writes when the caller stops early. Nothing on the
#    engine side does this for a script instance: `ScriptInstanceExtension::callp` forwards `p_args/p_argcount`
#    unchanged, so a table that published defaults but never read `frame.hasArgument(i)` would answer every short
#    call with `TOO_FEW_ARGUMENTS`. That is why `defaults_applied` is a ledger cell of its own: the count of
#    *accepted* calls that arrived short of the entry's width is the only direct evidence the branch ran.
#
# An overload set is the same argument in reverse. The engine dispatches on a name plus a count, so two same-name
# entries are legal exactly while their `requiredCount..argumentCount` windows are disjoint — group F calls one
# name at three counts, group G calls a pair whose second window exists only because of a default, and group H
# crosses two files with it. Where a name-keyed channel has no count to ask with, it can only answer for one entry,
# and says so through `arity_ambiguous` (group F).
#
# `Expected N argument(s)` in the engine's own error line is asserted by `dev.py`'s per-scene error whitelist, which
# reads the run log. The numbers follow `gdscript_vm.cpp:526-534`: a short call answers the window's start, a long
# one its end, so an off-by-one here fails that check rather than this one.
#
# The refusal channels differ, and the ledger has to know which one ran. `store.call(name, ...)` asks this class for
# a method named "call" first (core/object/object.cpp:880 forwards *any* name the caller gave), gets
# `INVALID_METHOD`, falls to ClassDB, and only then reaches the real name — so an `Object::call` refusal moves
# `err_invalid_method` and the arity cell together, while a direct call or a `Callable` moves the arity cell alone.
# `Object::callv` keeps its inner `CallError` in a local (core/object/object.cpp:843-848), so through that channel
# the ledger and the NIL answer are the only observable evidence.
#
# Refusing a *declaration* that cannot be honoured (a default in the middle of a list, an object or container
# default, a computed default, a `@Signal` default, two same-name entries whose windows overlap, two files naming
# one class) is `dev.py verify-generator`'s job; nothing below asks the runtime to reject what generation already
# refused.
#
# Every case below calls the engine **once** and keeps the answer in a local: `_check()` evaluates its detail
# argument eagerly, so a detail string that calls `store.call(...)` would run the method twice and move the ledger
# the batch is reading.

const STORE_PATH := "res://scripts/arity_store.kt"
const CHILD_PATH := "res://scripts/arity_child.kt"
const BASE_PATH := "res://scripts/arity_base.kt"

# name → [required arguments, declared width, the published defaults]. `arity_window` is looked up by width, so the
# row is the two-parameter entry rather than whichever name matched first.
const DEFAULT_SHAPES := {
	"arity_default_sum": [1, 2, [5]],
	"arity_let_sum": [1, 3, [5, 10]],
	"arity_greet": [0, 2, ["hi", "!"]],
	"arity_negative": [0, 3, [-2, "-", false]],
	"arity_mixed": [1, 3, ["x", true]],
	"arity_float": [0, 2, [1.5, 2]],
	"arity_window": [1, 2, [2]],
	"arity_nil_probe": [1, 2, [1]],
}

var failures := 0
var store_res = null
var child_res = null
var base_res = null
var store = null
var child = null
var root_base = null

# Every accepted call that arrived short of its entry's width, counted as the cases are written. The tail compares
# this against the runtime's own `defaults_applied` cell; a mismatch means either a substitution that never ran or
# one that ran where the caller supplied every argument.
var omitted_calls := 0

func _ready() -> void:
	print("ARITY_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = ResourceLoader.load(STORE_PATH)
	child_res = ResourceLoader.load(CHILD_PATH)
	base_res = ResourceLoader.load(BASE_PATH)
	_check(store_res != null and child_res != null and base_res != null, "A",
		"one of the three scripts did not load: %s / %s / %s" % [str(store_res), str(child_res), str(base_res)])
	if store_res == null or child_res == null or base_res == null:
		_finish()
		return
	store = _mount(store_res, "ArityStoreNode")
	child = _mount(child_res, "ArityChildNode")
	root_base = _mount(base_res, "ArityBaseNode")
	_check(is_instance_valid(store) and is_instance_valid(child) and is_instance_valid(root_base), "A",
		"a mounted node vanished")
	var root_state := str(root_base.call("kotlin_state"))
	var child_state := str(child.call("kotlin_state"))
	print("ARITY_ROOT_STATE=", root_state)
	print("ARITY_CHILD_STATE=", child_state)
	_check(root_state.contains("script=ArityBase") and not root_state.contains("script=ArityChild"), "A",
		"the root's snapshot names the wrong class: %s" % root_state)
	_check(child_state.begins_with("script=ArityChild script=ArityBase"), "A",
		"the leaf's snapshot does not walk its chain: %s" % child_state)
	var head := _probe()
	print("ARITY_HEAD=", head)
	_check(_value(head, "boundary=") == 0.0, "A", "a boundary fault before the first case: %s" % head)
	# The ABI witness, as an absolute number. This 4.8-beta2 build is single-precision (`real_t=float`), so
	# `CaretInfo` is 40 bytes and the engine's `Variant` is 24 — 3 of this binding's 8-byte longs. The published
	# default block is spaced by that number, and case E reads it back through `Object.get_method_list()`, where a
	# wrong stride answers the neighbouring slot rather than crashing; a build this witness has not measured
	# refuses to register at all (binding/src/nativeMain/kotlin/godot/binding/Entry.kt).
	_check(_value(head, "variant_longs=") == 3.0, "A",
		"the ABI witness published a %d-long Variant; the engine this run loaded is single-precision, so 24 bytes"
			% int(_value(head, "variant_longs=")))

	_defaults()
	_windows()
	_inherited()
	var after_calls := _probe()
	print("ARITY_AFTER_CALLS=", after_calls)
	_check(_value(after_calls, "defaults_applied=") == float(omitted_calls), "B",
		"%d calls arrived short of their entry's width but the ledger reads %d: %s"
			% [omitted_calls, int(_value(after_calls, "defaults_applied=")), after_calls])
	_check(_value(after_calls, "err_too_few=") == 0.0 and _value(after_calls, "err_too_many=") == 0.0, "B",
		"a call the table could answer was refused as an arity error: %s" % after_calls)

	_metadata()
	_object_method_list()
	_overloads()
	_refusals()
	_nil_and_wrong_type()
	_varargs()
	_nullable()

	var tail := _probe()
	print("ARITY_TAIL=", tail)
	_check(_value(tail, "boundary=") == 0.0, "J", "a Kotlin exception escaped: %s" % tail)
	_check(_value(tail, "defaults_applied=") == float(omitted_calls), "J",
		"the substitution cell ended at %d, expected the %d short calls this driver made: %s"
			% [int(_value(tail, "defaults_applied=")), omitted_calls, tail])
	_check(_value(tail, "err_too_few=") == 5.0, "J",
		"the too-few cell reads %d, expected the 4 short calls of case C plus V's one"
			% int(_value(tail, "err_too_few=")))
	_check(_value(tail, "err_too_many=") == 7.0, "J",
		"the too-many cell reads %d, expected the 7 long calls of case C" % int(_value(tail, "err_too_many=")))
	_check(_value(tail, "err_invalid_argument=") == 5.0, "J",
		"the bad-value cell reads %d, expected the 3 refusals of case I plus V's one and N's one"
			% int(_value(tail, "err_invalid_argument=")))
	_check(_value(tail, "conn_open=") == 0.0, "J", "a connection stayed open: %s" % tail)
	_check(_value(tail, "owned_live=") == 0.0, "J", "a property lease is still live: %s" % tail)
	_check(_value(tail, "owned_open=") ==
			_value(tail, "owned_released=") + _value(tail, "owned_dropped_on_free="), "J",
		"the owned-reference ledger is unbalanced: %s" % tail)
	_check(_value(tail, "obj_gone=") == 0.0, "J", "a dead object was read through the boundary: %s" % tail)
	_check(_value(tail, "prop_lease_fail=") == 0.0, "J", "a property lease failed: %s" % tail)
	_finish()

func _mount(script, label: String):
	var node := Node2D.new()
	node.name = label
	node.set_script(script)
	add_child(node)
	return node

# B: a short call reaches the value the declaration names — in the body, not through the engine, which saw no default.
func _defaults() -> void:
	var sum1 = store.call("arity_default_sum", 3)
	omitted_calls += 1
	_check(int(sum1) == 8, "B", "arity_default_sum(3) answered %s, expected 3 + 5" % str(sum1))
	var sum2 = store.call("arity_default_sum", 3, 4)
	_check(int(sum2) == 7, "B", "arity_default_sum(3,4) answered %s, expected 7" % str(sum2))
	var let1 = store.call("arity_let_sum", 1)
	var let2 = store.call("arity_let_sum", 1, 2)
	var let3 = store.call("arity_let_sum", 1, 2, 3)
	omitted_calls += 2
	_check(int(let1) == 16, "B", "arity_let_sum(1) answered %s, expected 1 + 5 + 10" % str(let1))
	_check(int(let2) == 13, "B", "arity_let_sum(1,2) answered %s, expected 1 + 2 + 10" % str(let2))
	_check(int(let3) == 6, "B", "arity_let_sum(1,2,3) answered %s, expected 6" % str(let3))
	var greet0 = store.call("arity_greet")
	var greet1 = store.call("arity_greet", "yo")
	var greet2 = store.call("arity_greet", "yo", "!!")
	omitted_calls += 2
	_check(str(greet0) == "hi!", "B", "arity_greet() answered %s, expected \"hi!\"" % str(greet0))
	_check(str(greet1) == "yo!", "B", "arity_greet(\"yo\") answered %s, expected \"yo!\"" % str(greet1))
	_check(str(greet2) == "yo!!", "B", "arity_greet(\"yo\",\"!!\") answered %s" % str(greet2))
	# A negative integer default, and a String default whose text is itself a minus sign: the two ways a `-` reaches
	# the reader, one of them a sign and the other content.
	var neg0 = store.call("arity_negative")
	var neg1 = store.call("arity_negative", -1)
	var neg2 = store.call("arity_negative", 1, "+")
	var neg3 = store.call("arity_negative", 1, "+", true)
	omitted_calls += 3
	_check(str(neg0) == "step=-2 marker=- on=false", "B", "arity_negative() answered %s" % str(neg0))
	_check(str(neg1) == "step=-1 marker=- on=false", "B", "arity_negative(-1) answered %s" % str(neg1))
	_check(str(neg2) == "step=1 marker=+ on=false", "B", "arity_negative(1,\"+\") answered %s" % str(neg2))
	_check(str(neg3) == "step=1 marker=+ on=true", "B", "arity_negative(1,\"+\",true) answered %s" % str(neg3))
	# One value per accepted family in one list: an INT, a STRING and a BOOL substituted in declaration order.
	var mix1 = store.call("arity_mixed", 2.0)
	var mix2 = store.call("arity_mixed", 2.5, "y")
	var mix3 = store.call("arity_mixed", 2.5, "y", false)
	omitted_calls += 2
	_check(str(mix1) == "scale=2.0 label=x flag=true", "B", "arity_mixed(2.0) answered %s" % str(mix1))
	_check(str(mix2) == "scale=2.5 label=y flag=true", "B", "arity_mixed(2.5,\"y\") answered %s" % str(mix2))
	_check(str(mix3) == "scale=2.5 label=y flag=false", "B", "arity_mixed(2.5,\"y\",false) answered %s" % str(mix3))
	# A FLOAT default beside an INT one: the published array holds two writers of different widths, and the call site
	# reads them back out of the same block.
	var float0 = store.call("arity_float")
	var float1 = store.call("arity_float", 2.0)
	var float2 = store.call("arity_float", 2.0, 3)
	omitted_calls += 2
	_check(str(float0) == "scale=1.5 step=2", "B", "arity_float() answered %s" % str(float0))
	_check(str(float1) == "scale=2.0 step=2", "B", "arity_float(2.0) answered %s" % str(float1))
	_check(str(float2) == "scale=2.0 step=3", "B", "arity_float(2.0,3) answered %s" % str(float2))

# G: a window pair created by a default rather than by three declarations — `()` answers 0..0, `(a, b = 2)` 1..2.
func _windows() -> void:
	var w0 = store.call("arity_window")
	var w1 = store.call("arity_window", 5)
	var w2 = store.call("arity_window", 5, 6)
	omitted_calls += 1
	_check(str(w0) == "window/0", "G", "arity_window() answered %s, expected the zero-argument entry" % str(w0))
	_check(str(w1) == "window/5/2", "G",
		"arity_window(5) answered %s, expected the two-parameter entry with b defaulted" % str(w1))
	_check(str(w2) == "window/5/6", "G", "arity_window(5,6) answered %s" % str(w2))
	var plain = store.call("arity_plain", 3)
	_check(int(plain) == 6, "G",
		"arity_plain(3) answered %s — the control entry, no default and no window" % str(plain))

# H: the leaf's table answers a short call the way the base's declaration describes.
func _inherited() -> void:
	# The override ran (its `+1L`) on the base's default (`b = 7`); neither declaration carries both facts.
	var sum1 = child.call("base_sum", 1)
	var sum2 = child.call("base_sum", 1, 2)
	omitted_calls += 1
	_check(int(sum1) == 9, "H", "child base_sum(1) answered %s, expected 1 + 7 + 1" % str(sum1))
	_check(int(sum2) == 4, "H", "child base_sum(1,2) answered %s, expected 4" % str(sum2))
	var all0 = child.call("base_all_defaults")
	var all1 = child.call("base_all_defaults", 4)
	var all2 = child.call("base_all_defaults", 4, "x", true)
	omitted_calls += 2
	_check(str(all0) == "3/base/quiet", "H", "inherited base_all_defaults() answered %s" % str(all0))
	_check(str(all1) == "4/base/quiet", "H", "inherited base_all_defaults(4) answered %s" % str(all1))
	_check(str(all2) == "4/x/loud", "H", "inherited base_all_defaults(4,\"x\",true) answered %s" % str(all2))
	var win1 = child.call("child_win", 2)
	var win2 = child.call("child_win", 2, "w")
	omitted_calls += 1
	_check(str(win1) == "win/2", "H", "child_win(2) answered %s, expected the local default" % str(win1))
	_check(str(win2) == "w/2", "H", "child_win(2,\"w\") answered %s" % str(win2))
	var call1 = child.call("child_call", 1)
	omitted_calls += 1
	_check(int(call1) == 102, "H", "child_call(1) answered %s, expected base_sum(1, 100) = 102" % str(call1))
	# One name declared in two files at two arities: two windows, two bodies, one merged table.
	var pair0 = child.call("base_pair")
	var pair1 = child.call("base_pair", 4)
	var root_pair = root_base.call("base_pair")
	_check(str(pair0) == "pair/base/0", "H",
		"child base_pair() answered %s, expected the base's zero-argument body" % str(pair0))
	_check(str(pair1) == "pair/child/1/4", "H",
		"child base_pair(4) answered %s, expected the leaf's one-argument body" % str(pair1))
	_check(str(root_pair) == "pair/base/0", "H", "root base_pair() answered %s" % str(root_pair))
	# Virtual dispatch through two inherited defaulted calls in one body: the leaf's base_sum adds 1 each time.
	var root_omitted = root_base.call("base_omitted")
	var child_omitted = child.call("base_omitted")
	_check(int(root_omitted) == 11, "H",
		"root base_omitted() answered %s, expected (1+7) + (1+2)" % str(root_omitted))
	_check(int(child_omitted) == 13, "H",
		"child base_omitted() answered %s, expected the leaf's base_sum to answer both calls" % str(child_omitted))
	var root_sum = root_base.call("base_sum", 1)
	omitted_calls += 1
	_check(int(root_sum) == 8, "H", "root base_sum(1) answered %s, expected 8" % str(root_sum))
	# The merged entry carries the base's metadata; the leaf's table is what the engine reads.
	var merged = _method_at(child_res.get_script_method_list(), "base_sum", 2)
	_check(merged != null, "H", "base_sum's two-parameter entry is missing from the leaf's method list")
	if merged != null:
		var merged_defaults: Array = merged["default_args"]
		_check(merged_defaults.size() == 1 and int(merged_defaults[0]) == 7, "H",
			"the leaf's base_sum published %s as defaults, expected [7]" % str(merged_defaults))
	var merged_all = _method_at(child_res.get_script_method_list(), "base_all_defaults", 3)
	_check(merged_all != null, "H", "base_all_defaults is missing from the leaf's method list")
	if merged_all != null:
		var carried: Array = merged_all["default_args"]
		_check(carried.size() == 3 and int(carried[0]) == 3 and str(carried[1]) == "base" and
				bool(carried[2]) == false, "H",
			"the inherited three defaults read back as %s" % str(carried))

# D: what the Script channel publishes — the same values the call site substituted, in the engine's own field.
func _metadata() -> void:
	var list: Array = store_res.get_script_method_list()
	for name in DEFAULT_SHAPES.keys():
		var shape: Array = DEFAULT_SHAPES[name]
		var entry = _method_at(list, name, int(shape[1]))
		_check(entry != null, "D", "%s at width %d is missing from the Script method list" % [name, int(shape[1])])
		if entry == null:
			continue
		var args: Array = entry["args"]
		var defaults: Array = entry["default_args"]
		var want: Array = shape[2]
		_check(int(args.size()) == int(shape[1]), "D",
			"%s published %d arguments, expected %d" % [name, int(args.size()), int(shape[1])])
		_check(int(defaults.size()) == int(want.size()), "D",
			"%s published %d defaults, expected %d" % [name, int(defaults.size()), int(want.size())])
		# The window, stated the way `MethodBind` states it: the defaults are the trailing run.
		_check(int(args.size()) - int(defaults.size()) == int(shape[0]), "D",
			"%s answers %d..%d, expected %d..%d" % [name, int(args.size()) - int(defaults.size()),
				int(args.size()), int(shape[0]), int(shape[1])])
		for index in want.size():
			if int(index) >= int(defaults.size()):
				continue
			var got = defaults[index]
			_check(got == want[index], "D",
				"%s default %d reads %s, expected %s" % [name, int(index), str(got), str(want[index])])
			_check(typeof(got) == _want_type(want[index]), "D",
				"%s default %d is a %s where the declaration says %s"
					% [name, int(index), type_string(typeof(got)), type_string(_want_type(want[index]))])
		var names := []
		for argument in args:
			names.append(str(argument["name"]))
		_check(names.size() == int(shape[1]), "D", "%s published the parameter names %s" % [name, str(names)])
	# The control: an entry with no defaults publishes an empty list, not a missing or bogus one.
	for name in ["arity_plain", "kotlin_state"]:
		var entry = _method_at(list, name, 0 if name == "kotlin_state" else 1)
		_check(entry != null, "D", "%s is missing from the Script method list" % name)
		if entry != null:
			_check(int(entry["default_args"].size()) == 0, "D",
				"%s published %s as defaults" % [name, str(entry["default_args"])])
	# `arity_window()` is the narrow half of the pair, and it declares no default of its own.
	var narrow = _method_at(list, "arity_window", 0)
	_check(narrow != null, "G", "arity_window's zero-argument entry is missing from the method list")
	if narrow != null:
		_check(int(narrow["default_args"].size()) == 0, "G",
			"arity_window()'s zero-argument entry published %s" % str(narrow["default_args"]))

# E: the other consumer of the same published block. `Object.get_method_list()` reaches us as a
# `GDExtensionMethodInfo` array, and `MethodInfo(const GDExtensionMethodInfo &)` reads `default_arguments` as an
# *inline* Variant array spaced by the engine's own `sizeof(Variant)` — the stride the ABI witness measured in
# case A. A wrong stride does not crash; it reads the neighbouring slot and answers the wrong value or count.
func _object_method_list() -> void:
	var listed: Array = store.get_method_list()
	var mixed = _method(listed, "arity_mixed")
	_check(mixed != null, "E", "arity_mixed is missing from Object.get_method_list()")
	if mixed != null:
		var defaults: Array = mixed["default_args"]
		_check(int(defaults.size()) == 2, "E",
			"the inline array read back %d defaults for arity_mixed, expected 2" % int(defaults.size()))
		if int(defaults.size()) == 2:
			_check(typeof(defaults[0]) == TYPE_STRING and str(defaults[0]) == "x", "E",
				"the first inline default is %s, expected the STRING \"x\"" % str(defaults[0]))
			_check(typeof(defaults[1]) == TYPE_BOOL and bool(defaults[1]) == true, "E",
				"the second inline default is %s, expected the BOOL true" % str(defaults[1]))
		_check(int(mixed["args"].size()) == 3, "E",
			"arity_mixed published %d arguments through the object channel" % int(mixed["args"].size()))
	var greet = _method(listed, "arity_greet")
	_check(greet != null, "E", "arity_greet is missing from the object channel")
	if greet != null:
		var greet_defaults: Array = greet["default_args"]
		_check(int(greet_defaults.size()) == 2, "E",
			"arity_greet read back %d inline defaults, expected 2" % int(greet_defaults.size()))
		if int(greet_defaults.size()) == 2:
			_check(str(greet_defaults[0]) == "hi" and str(greet_defaults[1]) == "!", "E",
				"arity_greet's inline defaults are %s" % str(greet_defaults))
	var negative = _method(listed, "arity_negative")
	_check(negative != null, "E", "arity_negative is missing from the object channel")
	if negative != null:
		var neg_defaults: Array = negative["default_args"]
		_check(int(neg_defaults.size()) == 3, "E", "arity_negative read back %d inline defaults" % int(neg_defaults.size()))
		if int(neg_defaults.size()) == 3:
			_check(int(neg_defaults[0]) == -2, "E", "the negative INT default read back as %s" % str(neg_defaults[0]))
			_check(str(neg_defaults[1]) == "-", "E", "the String \"-\" default read back as %s" % str(neg_defaults[1]))
			_check(bool(neg_defaults[2]) == false, "E", "the false BOOL default read back as %s" % str(neg_defaults[2]))
	# The two-writer block again, through the object channel: a FLOAT slot and an INT slot, adjacent, at the
	# stride the witness set.
	var floatcheck = _method(listed, "arity_float")
	_check(floatcheck != null, "E", "arity_float is missing from the object channel")
	if floatcheck != null:
		var float_defaults: Array = floatcheck["default_args"]
		_check(int(float_defaults.size()) == 2, "E", "arity_float read back %d inline defaults" % int(float_defaults.size()))
		if int(float_defaults.size()) == 2:
			_check(typeof(float_defaults[0]) == TYPE_FLOAT and float(float_defaults[0]) == 1.5, "E",
				"the FLOAT slot of the inline array reads %s (%s)" % [str(float_defaults[0]),
					type_string(typeof(float_defaults[0]))])
			_check(typeof(float_defaults[1]) == TYPE_INT and int(float_defaults[1]) == 2, "E",
				"the INT slot beside it reads %s (%s)" % [str(float_defaults[1]),
					type_string(typeof(float_defaults[1]))])
	var plain = _method(listed, "arity_plain")
	_check(plain != null, "E", "arity_plain is missing from the object channel")
	if plain != null:
		_check(int(plain["default_args"].size()) == 0, "E",
			"a default-free entry published %s through the object channel" % str(plain["default_args"]))

# F: one name, three counts. The dispatch needs the count; a name-keyed channel answers for one entry and says so.
func _overloads() -> void:
	var over0 = store.call("arity_over")
	var over1 = store.call("arity_over", 1)
	var over2 = store.call("arity_over", 1, 2)
	_check(str(over0) == "over/0", "F", "arity_over() answered %s" % str(over0))
	_check(str(over1) == "over/1/1", "F", "arity_over(1) answered %s" % str(over1))
	_check(str(over2) == "over/2/1/2", "F", "arity_over(1,2) answered %s" % str(over2))
	var widths := []
	for entry in store_res.get_script_method_list():
		if str(entry["name"]) == "arity_over":
			widths.append(int(entry["args"].size()))
	widths.sort()
	_check(widths == [0, 1, 2], "F", "the method list holds arity_over at %s, expected [0, 1, 2]" % str(widths))
	var before := _probe()
	var handle: Callable = Callable(store, "arity_over")
	# `Script::get_script_method_argument_count` is keyed by name alone (core/object/script_language.cpp:122-136),
	# so *any* language answering it picks one entry. Ours reports the first and counts the ambiguity.
	var arity := handle.get_argument_count()
	var after := _probe()
	print("ARITY_OVER_COUNT=", arity, " ambiguous=", _value(after, "arity_ambiguous="))
	_check(arity == 0, "F", "the name-keyed arity channel answered %d for arity_over, expected the first entry's 0"
		% int(arity))
	_check(_delta(before, after, "arity_ambiguous=") == 1.0, "F",
		"a name-keyed question about an overload set was not counted: %s" % after)
	var called5 = handle.call(5)
	_check(str(called5) == "over/1/5", "F", "the handle called with 5 answered %s" % str(called5))
	var attribute = store.arity_over
	var called7 = attribute.call(7)
	_check(str(called7) == "over/1/7", "F", "the attribute handle called with 7 answered %s" % str(called7))
	# The same question about a single defaulted declaration is not ambiguous: one entry, one width.
	var before_plain := _probe()
	var sum_handle: Callable = Callable(store, "arity_default_sum")
	var sum_arity := sum_handle.get_argument_count()
	var after_plain := _probe()
	_check(sum_arity == 2, "F",
		"arity_default_sum's handle reports %d arguments; the declared width is 2, defaults included" % int(sum_arity))
	_check(_delta(before_plain, after_plain, "arity_ambiguous=") == 0.0, "F",
		"a single declaration was counted as an ambiguous arity: %s" % after_plain)
	var via_handle = sum_handle.call(3)
	var via_callv = sum_handle.callv([3])
	omitted_calls += 2
	_check(int(via_handle) == 8, "F", "the handle called with one argument answered %s, expected 8" % str(via_handle))
	_check(int(via_callv) == 8, "F", "callv([3]) answered %s, expected 8" % str(via_callv))

# C: a count outside every window under the name is an arity error, not "no such method".
#
# Every refusal runs inside its own `func()`, and that is not a style choice: GDScript's VM leaves the *current
# function* the moment a call errors (`OPCODE_BREAK` -> `goto OPSEXIT`,
# [modules/gdscript/gdscript_vm.cpp:401](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L401)),
# so eleven refusals written one after another in this body execute the first and abandon the other ten. Measured
# that way the ledger read `err_too_few=1 err_too_many=0` and looked like a runtime that refused only short calls;
# the truth was that only the first refusal had ever run. One frame per case is what makes the count mean the case.
func _refusals() -> void:
	_refuse("a call one short of the window start", true, 1, func(): return store.call("arity_default_sum"))
	_refuse("a call short of a two-default parameter list", true, 1, func(): return store.call("arity_mixed"))
	_refuse("a call to a method with no defaults at all", true, 1, func(): return store.call("arity_plain"))
	_refuse("a call past the width of an all-default list", false, 1, func(): return store.call("arity_greet", "a", "b", "c"))
	_refuse("a call past the widest of three overload entries", false, 1, func(): return store.call("arity_over", 1, 2, 3))
	_refuse("a call past both windows of a defaulted pair", false, 1, func(): return store.call("arity_window", 1, 2, 3))
	_refuse("a call past a single-parameter entry", false, 1, func(): return store.call("arity_plain", 1, 2))
	# The same refusals on the two channels that do not route a name through `Object::call`: a GDScript-side
	# attribute call and the `Callable` that `obj.method` yields. They answer the arity error without the extra
	# "no method named call" hop, so `err_invalid_method` must not move — the distinction only holds if the
	# ledger separates an arity refusal from a missing name.
	_refuse("a short direct call", true, 0, func(): return store.arity_mixed())
	_refuse("a long direct call", false, 0, func(): return store.arity_plain(1, 2))
	_refuse("a long call through the Callable a method read yields", false, 0, func(): return store.arity_greet.call("a", "b", "c"))
	# `Object.callv` builds the same `callp` with an Array, and its own wrapper keeps a local `CallError`
	# (core/object/object.cpp:833-849), so the refusal is only observable here through the ledger and through the
	# NIL answer — the engine reports it as "Error calling method from 'callv'", which `dev.py` whitelists.
	_refuse("a long call through callv", false, 1, func(): return store.callv("arity_plain", [1, 2]))
	var after := _probe()
	_check(_value(after, "defaults_applied=") == float(omitted_calls), "C",
		"a refused call substituted a default — the refusal and the substitution are separate decisions: %s" % after)

# [throughCall] is the outer hop the channel adds: `store.call(name, ...)` first asks this class for a method
# literally named "call", which it does not declare, so the case moves `err_invalid_method` by one *and* answers
# the arity error on the inner hop. A direct call or a Callable moves only the arity cell.
func _refuse(label: String, tooFew: bool, throughCall: int, call: Callable) -> void:
	var before := _probe()
	var answer = call.call()
	var after := _probe()
	_check(answer == null, "C", "%s answered %s, expected NIL" % [label, str(answer)])
	var expected := 1.0 if tooFew else 0.0
	_check(_delta(before, after, "err_too_few=") == expected, "C",
		"%s moved err_too_few by %d, expected %d: %s"
			% [label, int(_delta(before, after, "err_too_few=")), int(expected), after])
	_check(_delta(before, after, "err_too_many=") == (0.0 if tooFew else 1.0), "C",
		"%s moved err_too_many by %d, expected %d: %s"
			% [label, int(_delta(before, after, "err_too_many=")), 0 if tooFew else 1, after])
	_check(_delta(before, after, "table_hits=") == 0.0, "C",
		"%s found a body: a count outside every window has no entry to run: %s" % [label, after])
	_check(_delta(before, after, "defaults_applied=") == 0.0, "C",
		"%s substituted a default although no window answers it: %s" % [label, after])
	_check(_delta(before, after, "err_invalid_method=") == float(throughCall), "C",
		"%s moved err_invalid_method by %d, expected the %d hop(s) this channel adds: %s"
			% [label, int(_delta(before, after, "err_invalid_method=")), throughCall, after])

# I: "omitted" and "supplied as nil" are different calls, and a supplied value is still type-checked.
# Each case keeps its own frame for the reason case C documents.
func _nil_and_wrong_type() -> void:
	_refuse_value("NIL in a defaulted slot through Object.call", 1, func(): return store.call("arity_nil_probe", 1, null))
	# The default belongs to an *omitted* argument only: a caller that hands a String where the declaration says
	# INT is refused, not quietly given the literal it left out.
	_refuse_value("a String in an INT slot that also has a default", 1, func(): return store.call("arity_default_sum", 1, "x"))
	# The same refusal on the channel with no outer hop. `gdscript_vm.cpp:1984` adds one to the reported argument
	# index for a "(via call)" miss, so the two lines `dev.py` whitelists name different indexes for one refusal;
	# what this case owns is that the refusal itself does not depend on the channel.
	_refuse_value("NIL in a defaulted slot, called directly", 0, func(): return store.arity_nil_probe(1, null))
	var after := _probe()
	_check(_value(after, "defaults_applied=") == float(omitted_calls), "I",
		"a supplied-but-unusable value fell back to the default: %s" % after)

func _refuse_value(label: String, throughCall: int, call: Callable) -> void:
	var before := _probe()
	var answer = call.call()
	var after := _probe()
	_check(answer == null, "I", "%s answered %s, expected NIL" % [label, str(answer)])
	_check(_delta(before, after, "err_invalid_argument=") == 1.0, "I",
		"%s moved err_invalid_argument by %d, expected 1: %s"
			% [label, int(_delta(before, after, "err_invalid_argument=")), after])
	_check(_delta(before, after, "err_too_few=") == 0.0, "I",
		"%s was reported as too few arguments — the caller supplied the slot, so the width is not the problem: %s"
			% [label, after])
	_check(_delta(before, after, "defaults_applied=") == 0.0, "I",
		"%s fell through to the default instead of refusing the value: %s" % [label, after])
	_check(_delta(before, after, "err_invalid_method=") == float(throughCall), "I",
		"%s moved err_invalid_method by %d, expected the %d hop(s) this channel adds: %s"
			% [label, int(_delta(before, after, "err_invalid_method=")), throughCall, after])

# V (P1-5): standard Kotlin `vararg`. Values prove the collecting loop ran over the caller's whole array (including
# zero extra arguments and a long call); the metadata reads prove the method is published the way GDScript publishes a
# rest parameter — the declared list *without* the vararg, plus METHOD_FLAG_VARARG — on both the Script-level and the
# instance-level list; the two refusals prove a short call still answers too-few and a wrong-shaped *element* is
# refused by its own index without running the body.
func _varargs() -> void:
	var packed_before := _probe()
	_packed_rests()
	_check(_delta(packed_before, _probe(), "table_hits=") == 11.0, "V", "packed tail dispatch count")
	var before := _probe()
	var none = store.call("arity_only_vararg")
	_check(int(none) == 0 and typeof(none) == TYPE_INT, "V", "arity_only_vararg() answered %s, expected 0" % str(none))
	var three = store.call("arity_only_vararg", 1, 2, 3)
	_check(int(three) == 6, "V", "arity_only_vararg(1,2,3) answered %s, expected 6" % str(three))
	var wide = store.call("arity_only_vararg", 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)
	_check(int(wide) == 78, "V", "arity_only_vararg(1..12) answered %s, expected 78" % str(wide))
	var direct = store.arity_only_vararg(40, 2)
	_check(int(direct) == 42, "V", "a direct vararg call answered %s, expected 42" % str(direct))
	var via_callv = store.callv("arity_only_vararg", [5, 5, 5])
	_check(int(via_callv) == 15, "V", "callv with three elements answered %s, expected 15" % str(via_callv))
	var label_only = store.call("arity_required_then_vararg", "x")
	_check(str(label_only) == "x:", "V", "arity_required_then_vararg('x') answered %s, expected 'x:'" % str(label_only))
	var words = store.call("arity_required_then_vararg", "x", "a", &"b")
	_check(str(words) == "x:a,b", "V",
		"arity_required_then_vararg('x','a',&'b') answered %s, expected 'x:a,b'" % str(words))
	var flags = store.call("arity_vararg_flags", true, false, true)
	_check(str(flags) == "true,false,true", "V", "arity_vararg_flags answered %s" % str(flags))
	# INT widens to FLOAT per element, exactly as `doubleArg` widens a scalar parameter.
	var scale = store.call("arity_vararg_scale", 1.5, 2, 0.5)
	_check(typeof(scale) == TYPE_FLOAT and is_equal_approx(float(scale), 4.0), "V",
		"arity_vararg_scale(1.5, 2, 0.5) answered %s, expected 4.0" % str(scale))
	var rest_none = store.call("arity_rest")
	_check(str(rest_none) == "rest/none", "V", "arity_rest() answered %s" % str(rest_none))
	var rest_one = store.call("arity_rest", 1)
	omitted_calls += 1
	_check(str(rest_one) == "rest/1/9/", "V", "arity_rest(1) answered %s, expected the default b=9" % str(rest_one))
	var rest_many = store.call("arity_rest", 1, 2, 3, 4)
	_check(str(rest_many) == "rest/1/2/3,4", "V", "arity_rest(1,2,3,4) answered %s" % str(rest_many))
	var after := _probe()
	_check(_delta(before, after, "err_too_few=") == 0.0 and _delta(before, after, "err_too_many=") == 0.0
			and _delta(before, after, "err_invalid_argument=") == 0.0, "V",
		"an accepted vararg call was refused: %s" % after)
	_check(_delta(before, after, "table_hits=") == 12.0, "V",
		"the twelve accepted vararg calls hit the table %d time(s): %s"
			% [int(_delta(before, after, "table_hits=")), after])
	_check(_value(after, "defaults_applied=") == float(omitted_calls), "V",
		"a vararg call that supplied every declared parameter was counted as a substitution: %s" % after)

	# Metadata, on both channels the engine reads.
	for list_name in ["script", "object"]:
		var list: Array = store_res.get_script_method_list() if list_name == "script" else store.get_method_list()
		var only = _method(list, "arity_only_vararg")
		_check(only != null and int(only["args"].size()) == 0 and (int(only["flags"]) & METHOD_FLAG_VARARG) != 0, "V",
			"%s list publishes arity_only_vararg as %s, expected 0 declared args and METHOD_FLAG_VARARG"
				% [list_name, str(only)])
		var required = _method(list, "arity_required_then_vararg")
		_check(required != null and int(required["args"].size()) == 1
				and int(required["args"][0]["type"]) == TYPE_STRING
				and (int(required["flags"]) & METHOD_FLAG_VARARG) != 0, "V",
			"%s list publishes arity_required_then_vararg as %s, expected one STRING arg plus the flag"
				% [list_name, str(required)])
		var rest = _method_at(list, "arity_rest", 2)
		_check(rest != null and (int(rest["flags"]) & METHOD_FLAG_VARARG) != 0
				and rest["default_args"].size() == 1 and int(rest["default_args"][0]) == 9, "V",
			"%s list publishes arity_rest(a, b = 9, vararg) as %s" % [list_name, str(rest)])
		var plain = _method(list, "arity_plain")
		_check(plain != null and (int(plain["flags"]) & METHOD_FLAG_VARARG) == 0, "V",
			"%s list sets the vararg flag on a fixed method: %s" % [list_name, str(plain)])

	# Refusals: one short call, one wrong element. Each is one engine line `dev.py` whitelists.
	_refuse("a vararg call short of its required parameter", true, 1, func(): return store.call("arity_required_then_vararg"))
	_refuse_value("a String element in an INT vararg", 1, func(): return store.call("arity_only_vararg", 1, "x"))

# N (P1-6): nullable object parameters and returns. `null` reaches a `Node?` body as Kotlin's null and is counted
# in `nil_args`; a live object of the declared class reaches it as itself; an object of another class is still
# refused (`err_invalid_argument`), so `Node?` is "Node or null", never "anything". An omitted `= null` default is a
# substitution like any other. The non-null spelling keeps refusing null — that is refcount_probe R-g's case.
func _nullable() -> void:
	var before := _probe()
	var a = store.call("arity_maybe_node", null)
	_check(str(a) == "null", "N", "arity_maybe_node(null) answered %s, expected 'null'" % str(a))
	var b = store.call("arity_maybe_node", self)
	_check(str(b) == "node", "N", "arity_maybe_node(self) answered %s, expected 'node'" % str(b))
	var c = store.call("arity_maybe_ref")
	omitted_calls += 1
	_check(str(c) == "null", "N", "arity_maybe_ref() answered %s, expected the null default" % str(c))
	var held := RefCounted.new()
	var d = store.call("arity_maybe_ref", held)
	_check(str(d) == "ref", "N", "arity_maybe_ref(RefCounted) answered %s" % str(d))
	var e = store.call("arity_maybe_ref", null)
	_check(str(e) == "null", "N", "arity_maybe_ref(null) answered %s" % str(e))
	var f = store.call("arity_maybe_object", held)
	_check(str(f) == "object", "N", "arity_maybe_object(RefCounted) answered %s" % str(f))
	var g = store.call("arity_maybe_object", null)
	_check(str(g) == "null", "N", "arity_maybe_object(null) answered %s" % str(g))
	var h = store.call("arity_echo_node", self)
	_check(h == self, "N", "arity_echo_node(self) answered %s, expected the driver itself" % str(h))
	var i = store.call("arity_echo_node", null)
	_check(i == null, "N", "arity_echo_node(null) answered %s, expected NIL" % str(i))
	var after := _probe()
	_check(_delta(before, after, "nil_args=") == 4.0, "N",
		"four NIL arguments reached nullable parameters but nil_args moved by %d: %s"
			% [int(_delta(before, after, "nil_args=")), after])
	_check(_delta(before, after, "err_invalid_argument=") == 0.0, "N",
		"an accepted nullable call was refused: %s" % after)
	_check(_delta(before, after, "table_hits=") == 9.0, "N",
		"the nine accepted nullable calls hit the table %d time(s)" % int(_delta(before, after, "table_hits=")))
	_check(held.get_reference_count() == 1, "N",
		"the borrowed RefCounted kept %d references after the calls, expected only the driver's"
			% held.get_reference_count())
	# N2 (P5-196): an OBJECT Variant holding no object — what `get_node_or_null` answers for a missing path, and what the
	# engine passes for an empty `Ref<Resource>()` — reaches a nullable parameter as null, like NIL, without a refusal.
	var missing = get_node_or_null("__no_such_child__")
	var before_null := _probe()
	var j = store.call("arity_maybe_node", missing)
	var k = store.call("arity_maybe_object", missing)
	var after_null := _probe()
	print("ARITY_NULL_OBJECT type=", typeof(missing), " node=", j, " object=", k)
	_check(typeof(missing) == TYPE_OBJECT and str(j) == "null" and str(k) == "null", "N",
		"a null OBJECT argument answered node=%s object=%s (type %d)" % [str(j), str(k), typeof(missing)])
	_check(_delta(before_null, after_null, "nil_args=") == 2.0 and _delta(before_null, after_null, "err_invalid_argument=") == 0.0, "N",
		"two null OBJECT arguments moved nil_args by %d and refusals by %d"
			% [int(_delta(before_null, after_null, "nil_args=")), int(_delta(before_null, after_null, "err_invalid_argument="))])
	# Metadata: the same OBJECT slot as the non-null spelling, and `= null` published as a NIL default.
	for list_name in ["script", "object"]:
		var list: Array = store_res.get_script_method_list() if list_name == "script" else store.get_method_list()
		var maybe_node = _method(list, "arity_maybe_node")
		_check(maybe_node != null and int(maybe_node["args"][0]["type"]) == TYPE_OBJECT, "N",
			"%s list publishes arity_maybe_node as %s, expected one OBJECT arg" % [list_name, str(maybe_node)])
		var maybe_ref = _method(list, "arity_maybe_ref")
		_check(maybe_ref != null and maybe_ref["default_args"].size() == 1 and maybe_ref["default_args"][0] == null,
			"N", "%s list publishes arity_maybe_ref as %s, expected one NIL default" % [list_name, str(maybe_ref)])
		var echo = _method(list, "arity_echo_node")
		_check(echo != null and int(echo["return"]["type"]) == TYPE_OBJECT, "N",
			"%s list publishes arity_echo_node's return as %s, expected OBJECT" % [list_name, str(echo)])
	# `Node?` is "a Node or null": a RefCounted is still the wrong class.
	_refuse_value("a RefCounted for a nullable Node", 1, func(): return store.call("arity_maybe_node", RefCounted.new()))

func _want_type(value) -> int:
	if value is bool:
		return TYPE_BOOL
	if value is int:
		return TYPE_INT
	if value is String:
		return TYPE_STRING
	if value is float:
		return TYPE_FLOAT
	return typeof(value)

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

# An overload set puts several entries under one name, so a metadata read asks for the width it means.
func _method_at(list: Array, name: String, width: int) -> Variant:
	for entry in list:
		if str(entry["name"]) == name and int(entry["args"].size()) == width:
			return entry
	return null

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _finish() -> void:
	print("ARITY_RESULT failures=", failures)
	# The shared finisher frees the driver, waits out the frames the loader's construction reference needs, and
	# writes `user://probe-result.json` — which is what makes this scene iOS-visible.
	preload("res://scene/probe_result.gd").finish(get_tree(), "arity_probe", failures)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("ARITY_FAIL ", case, ": ", detail)


func _packed_rests() -> void:
	var snapshot := PackedInt64Array([2, 4])
	var results := [
		store.call("arity_only_vararg", PackedInt64Array([4294967297, -1])),
		store.call("arity_debug_rest_int", PackedInt32Array([-1, 2147483647])),
		store.call("arity_debug_rest_float", PackedFloat32Array([0.5, -2.25])),
		store.call("arity_vararg_scale", PackedFloat64Array([1.5, 0.25])),
		store.call("arity_required_then_vararg", "tag", PackedStringArray(["猫", "", "end"])),
		store.call("arity_debug_rest_vector2", PackedVector2Array([Vector2.ONE])),
		store.call("arity_debug_rest_vector3", PackedVector3Array([Vector3.ZERO, Vector3.ONE])),
		store.call("arity_debug_rest_vector4", PackedVector4Array([Vector4.ONE])),
		store.call("arity_debug_rest_color", PackedColorArray([Color.RED, Color.GREEN])),
		store.call("arity_rest", 1, 2, PackedInt64Array()),
		store.call("arity_debug_rest_mutate", 10, snapshot),
	]
	_check(results == [4294967296, "-1/2147483647", "0.5/-2.25", 1.75, "tag:猫,,end", 1, 2, 1, 2, "rest/1/2/", "6/16"],
		"V", "packed values %s" % [results])
	_check(snapshot == PackedInt64Array([2, 4]), "V", "vararg mutation escaped the callee")
	print("ARITY_PACKED results=", results, " retained=", snapshot)
