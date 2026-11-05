extends Node

# B5/#50 acceptance: the source side of the script generator.
#
# The generator used to read a `.kt` line by line, which meant a script had to be written in the shape the reader
# could follow — one declaration per line, the body's braces balanced one per line, no quote inside interpolation,
# no character literal, no top-level helper. None of those restrictions came from Godot; all of them came from the
# scanner. #50 replaced the scanner with a lexer and a declaration parser, so this file measures the two halves of
# that change in the order they can be proved:
#
#  * **B–F** the shapes that used to be refused now *work*, end to end: the file compiles into the dylib, the table
#    carries the declaration the source wrote, and the running engine gets the answer the body computes. Each case
#    is a value comparison, not a "it did not crash" — a reader that mis-set the declaration boundary shows up as
#    the wrong number of arguments, a body that ran the wrong branch, or text cut at the first brace.
#  * **G** the converse: a `private` method and a top-level helper are now *accepted by the parser*, and neither may
#    reach the engine. The parser skipping them is the change; the assertion that they are absent is the guard
#    against the other failure mode, where a helper becomes a table entry nothing declared.
#  * **H** the `@Export` metadata survived the rewrite — including a range hint written across three lines, which is
#    the annotation form the old reader could not parse at all.
#  * **I** the signal half: a `@Signal` whose parameter list spans lines still publishes both arguments with their
#    names and Variant types, and one call emits exactly once.
#
# The refusals are not here. A declaration the mount contract cannot express — a constructor parameter, a second
# script class in one file, an unknown annotation, a default that is not a trailing literal, a default on a `@Signal`
# parameter, two same-name entries whose arity windows overlap — has to fail at *generation*, so those are
# `dev.py verify-generator` cases, each one patched into a script source and expected to stop the build with a
# file:line message and leave the deployed library untouched.
#
# That list shrank twice since this file was written: an inheritance chain across files (B5b) and a trailing default
# argument or an arity-disjoint overload (B5c) are declarations the generator now honours, so they are proved at run
# time in chain_probe and arity_probe instead. A case only belongs above if the build really stops for it.

const STORE_PATH := "res://scripts/syntax_store.kt"

var failures := 0
var script_res = null
var store = null
var heard := []
var heard_calls := 0

func _ready() -> void:
	print("SYNTAX_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	script_res = ResourceLoader.load(STORE_PATH)
	_check(script_res != null and script_res.get_class() == "KotlinScript", "A",
		"syntax_store.kt loaded as %s" % ("null" if script_res == null else script_res.get_class()))
	if script_res == null:
		_finish()
		return
	store = Resource.new()
	store.set_script(script_res)
	var head := str(store.call("kotlin_state"))
	print("SYNTAX_HEAD_STATE=", head)
	_check(head.contains("script=SyntaxStore"), "A", "the script did not mount: %s" % head)
	_check(_value(_probe(), "boundary=") == 0.0, "A", "a boundary fault happened before the first case: %s" % head)

	_spanned_signature()
	_lambdas()
	_text_shapes()
	_expression_body()
	_helper_calls()
	_not_mounted()
	_exports()
	_accessors()
	_global_class()
	_signal()

	var tail := _probe()
	print("SYNTAX_TAIL=", tail)
	_check(_value(tail, "boundary=") == 0.0, "J", "a Kotlin exception escaped: %s" % tail)
	_check(_value(tail, "conn_open=") == 0.0, "J", "a connection stayed open: %s" % tail)
	_check(_value(tail, "owned_open=") == 0.0, "J", "an owned reference stayed open: %s" % tail)
	_finish()

# B: a parameter list with one parameter per line, plus the trailing comma Kotlin allows.
func _spanned_signature() -> void:
	var answer = store.call("kotlin_spanned", 2, 3, 4)
	_check(int(answer) == 9, "B", "kotlin_spanned(2,3,4) answered %s, expected 9" % str(answer))
	var entry = _method(script_res.get_script_method_list(), "kotlin_spanned")
	_check(entry != null, "B", "the three-line signature is not in the Script method list")
	if entry == null:
		return
	var args = entry["args"]
	_check(args.size() == 3, "B", "the table published %d arguments for a three-parameter declaration" % args.size())
	if args.size() != 3:
		return
	var names := [str(args[0]["name"]), str(args[1]["name"]), str(args[2]["name"])]
	_check(names == ["first", "second", "third"], "B", "the parameter names are %s" % str(names))
	for argument in args:
		_check(int(argument["type"]) == TYPE_INT, "B", "an argument published type %s" % str(argument["type"]))
	_check(int(entry["return"]["type"]) == TYPE_INT, "B",
		"kotlin_spanned returns %s, expected INT" % str(entry["return"]["type"]))
	# The arity the Connections panel builds its bind-arguments control from.
	var handle: Callable = Callable(store, "kotlin_spanned")
	_check(handle.get_argument_count() == 3, "B", "the handle reports %d arguments" % handle.get_argument_count())

# C: inline lambdas, a lambda returning a lambda, a `when`, and interpolation inside a `when` branch.
func _lambdas() -> void:
	for pair in [[1, "sum=6 chosen=2/3 nested=34 name=one"],
			[2, "sum=12 chosen=4/6 nested=34 name=two"],
			[5, "sum=30 chosen=10/15 nested=34 name=many"]]:
		var answer := str(store.call("kotlin_lambdas", pair[0]))
		_check(answer == pair[1], "C", "kotlin_lambdas(%d) answered %s, expected %s" % [pair[0], answer, pair[1]])

# D: a character literal, an escaped quote inside interpolation, a triple-quoted string, a brace inside text.
func _text_shapes() -> void:
	var answer := str(store.call("kotlin_text"))
	var expected := 'delimiter=, quoted=value="41" lines=2 brace={'
	_check(answer == expected, "D", "kotlin_text() answered %s, expected %s" % [answer, expected])

# E: an expression body whose entire value is a brace — the case the old comment in `parseMethod` named.
func _expression_body() -> void:
	var answer := str(store.call("kotlin_brace"))
	_check(answer == "{", "E", "the expression body was cut at its brace: %s" % answer)

# F: a `for`, a one-line `try`/`catch` expression, a private helper and a top-level helper, all in one body.
func _helper_calls() -> void:
	var full := str(store.call("kotlin_try", [2, 4, 6]))
	_check(full == "total=12 answer=24 lifted=42 tag=top-level-helper pairs=2", "F",
		"kotlin_try([2,4,6]) answered %s" % full)
	var empty := str(store.call("kotlin_try", []))
	_check(empty == "total=0 answer=0 lifted=42 tag=top-level-helper pairs=2", "F",
		"kotlin_try([]) answered %s" % empty)

# G: what the parser now steps over must not reach the engine.
func _not_mounted() -> void:
	_check(not store.has_method("kotlin_hidden"), "G",
		"a private helper became an engine method")
	_check(not store.has_method("syntaxTag"), "G",
		"a top-level function became an engine method")
	_check(_method(script_res.get_script_method_list(), "kotlin_hidden") == null, "G",
		"the Script method list carries the private helper")
	_check(_method(script_res.get_script_method_list(), "syntaxTag") == null, "G",
		"the Script method list carries the top-level helper")
	_check(_method(store.get_method_list(), "kotlin_hidden") == null, "G",
		"Object.get_method_list() carries the private helper")
	_check(_method(script_res.get_script_method_list(), "kotlin_brace") != null, "G",
		"a public one-line expression body did become a method: the list stopped describing the source")

# H: the export metadata, including a `range` written across three lines.
func _exports() -> void:
	_check(str(store.get("label")) == "syntax", "H", "the string default is %s" % str(store.get("label")))
	_check(float(store.get("ratio")) == 1.5, "H", "the ranged default is %s" % str(store.get("ratio")))
	_check(int(store.get("emissions")) == 0, "H", "the int default is %s" % str(store.get("emissions")))
	_check(store.property_get_revert("label") == "syntax", "H",
		"the revert value is %s" % str(store.property_get_revert("label")))
	_check(store.property_get_revert("emissions") == 0, "H",
		"the int default does not revert: %s" % str(store.property_get_revert("emissions")))
	store.set("label", "renamed")
	_check(str(store.get("label")) == "renamed", "H", "a write through Object::set did not land")
	_check(store.property_get_revert("label") == "syntax", "H", "the revert followed the live value")
	store.set("label", "syntax")
	var listed = _prop(script_res.get_script_property_list(), "ratio")
	_check(listed != null, "H", "ratio is missing from the Script property list")
	if listed != null:
		_check(int(listed["hint"]) == PropertyHint.PROPERTY_HINT_RANGE, "H",
			"the three-line @Export(range=…) published hint %s" % str(listed["hint"]))
		_check(str(listed["hint_string"]) == "0.0,10.0,0.5", "H",
			"the range hint_string is %s" % str(listed["hint_string"]))
		_check(int(listed["usage"]) & PropertyUsageFlags.PROPERTY_USAGE_SCRIPT_VARIABLE != 0, "H",
			"the export lost its script-variable usage: %s" % str(listed["usage"]))

# K (P1-7): exports with the author's own `get()`/`set(value)`. The engine's write runs the setter (clamp + counter),
# the engine's read runs the getter (uppercase / doubled), the revert answers the declared literal, and the
# construction seed did not run the setter (`writes=0` before the first engine write).
func _accessors() -> void:
	var head := str(store.call("kotlin_accessors"))
	_check(head == "hp=10 writes=0 title=KNIGHT doubled=8", "K",
		"at mount the accessors answer %s — a seed that ran the setter would read writes=1" % head)
	_check(int(store.get("hp")) == 10, "K", "hp read %s through the engine" % str(store.get("hp")))
	store.set("hp", 150)
	_check(int(store.get("hp")) == 100, "K", "the setter did not clamp an engine write: %s" % str(store.get("hp")))
	store.set("hp", -5)
	_check(int(store.get("hp")) == 0, "K", "the setter did not clamp a negative write: %s" % str(store.get("hp")))
	_check(str(store.get("title")) == "KNIGHT", "K", "the getter did not run on an engine read: %s" % str(store.get("title")))
	store.set("title", "  mage ")
	_check(str(store.get("title")) == "MAGE", "K", "setter+getter answered %s, expected MAGE" % str(store.get("title")))
	_check(int(store.get("doubled")) == 8, "K", "the read-only getter answered %s" % str(store.get("doubled")))
	var after := str(store.call("kotlin_accessors"))
	_check(after == "hp=0 writes=2 title=MAGE doubled=8", "K",
		"after two engine writes the Kotlin side reads %s" % after)
	_check(store.property_get_revert("hp") == 10, "K", "hp reverts to %s" % str(store.property_get_revert("hp")))
	_check(store.property_get_revert("title") == "Knight", "K",
		"title reverts to %s, expected the declared literal" % str(store.property_get_revert("title")))
	var listed = script_res.get_script_property_list()
	for name in ["hp", "title", "doubled"]:
		var entry = _prop(listed, name)
		_check(entry != null and int(entry["usage"]) & PropertyUsageFlags.PROPERTY_USAGE_SCRIPT_VARIABLE != 0, "K",
			"%s is missing from the Script property list or lost its usage: %s" % [name, str(entry)])
	store.set("hp", 10)
	store.set("title", "Knight")

# L (P1-8): `@GlobalClass` + `@Icon`. The script answers its own global name; the project's global class list — which
# only the editor's filesystem scan writes, through this language's `get_global_class_name(path)` — carries the
# class, its language, base and icon; and a GDScript compiled *now* can name the class as a type, which is the
# consumer the whole feature exists for. A script without the annotation answers the empty name.
func _global_class() -> void:
	_check(script_res.get_global_name() == &"SyntaxStore", "L",
		"get_global_name() answered '%s', expected SyntaxStore" % str(script_res.get_global_name()))
	var plain = ResourceLoader.load("res://scripts/player.kt")
	_check(plain != null and plain.get_global_name() == &"", "L",
		"a script without @GlobalClass answered global name '%s'" % ("<null>" if plain == null else str(plain.get_global_name())))
	var found = null
	for entry in ProjectSettings.get_global_class_list():
		if str(entry["class"]) == "SyntaxStore":
			found = entry
	print("SYNTAX_GLOBAL_CLASS=", str(found))
	_check(found != null, "L", "SyntaxStore is not in ProjectSettings.get_global_class_list()")
	if found != null:
		_check(str(found["path"]) == STORE_PATH and str(found["language"]) == "Kotlin" and str(found["base"]) == "Object"
				and str(found["icon"]) == "res://icon.svg" and not bool(found["is_tool"]), "L",
			"the global class entry is %s" % str(found))
	var consumer := GDScript.new()
	# `make` is untyped (Variant call path), `make_typed` is statically typed (the analyzer resolves `new` on the
	# KotlinScript class and may take the validated/ptrcall path) — P1-8c covers both.
	consumer.source_code = ("extends RefCounted\nfunc is_store(o) -> bool:\n\treturn o is SyntaxStore\n"
		+ "func make():\n\treturn SyntaxStore.new()\n"
		+ "func make_typed() -> Object:\n\tvar made: SyntaxStore = SyntaxStore.new()\n\treturn made\n")
	var compiled := consumer.reload()
	_check(compiled == OK, "L", "a GDScript naming SyntaxStore did not compile: error %d" % compiled)
	if compiled == OK:
		var helper = consumer.new()
		_check(helper.is_store(store), "L", "`store is SyntaxStore` answered false for the mounted SyntaxStore")
		_check(not helper.is_store(Resource.new()), "L", "`is SyntaxStore` answered true for a plain Resource")
		# P1-8c: `SyntaxStore.new()` from GDScript — the declared base (`Object` for a `: GodotScript()` class) with
		# the Kotlin script attached and answering; the caller frees it, as for GDScript's `extends Object`.
		var before := _probe()
		for maker in ["make", "make_typed"]:
			var made = helper.call(maker)
			_check(made != null and made.get_script() == script_res, "L",
				"%s() answered %s, expected an object carrying syntax_store.kt" % [maker, str(made)])
			if made != null:
				var state := str(made.call("kotlin_state"))
				_check(state.contains("script=SyntaxStore"), "L", "%s()'s object answered %s" % [maker, state])
				_check(helper.is_store(made), "L", "%s()'s object is not `is SyntaxStore`" % maker)
				made.free()
		var after := _probe()
		_check(_value(after, "new_ok=") - _value(before, "new_ok=") == 2.0 and _value(after, "new_fail=") == 0.0,
			"L", "KotlinScript.new() ledger moved new_ok by %d (new_fail=%d), expected 2/0"
				% [int(_value(after, "new_ok=") - _value(before, "new_ok=")), int(_value(after, "new_fail="))])
	# The same call on a Node2D-based script straight from the loaded resource: the base is Node2D.
	var player_res = ResourceLoader.load("res://scripts/player.kt")
	var node = player_res.new() if player_res != null else null
	_check(node is Node2D and node.get_script() == player_res, "L",
		"player.kt.new() answered %s, expected a Node2D carrying player.kt" % str(node))
	if node is Node2D:
		node.free()

# I: a `@Signal` whose parameter list spans lines.
func _signal() -> void:
	var declared = _signal_entry(store.get_signal_list(), "kotlin_spanned_signal")
	_check(declared != null, "I", "kotlin_spanned_signal is not in Object.get_signal_list(): %s"
		% str(store.get_signal_list()))
	if declared != null:
		var args = declared["args"]
		_check(args.size() == 2, "I", "the multi-line signal published %d arguments" % args.size())
		if args.size() == 2:
			_check(str(args[0]["name"]) == "amount" and int(args[0]["type"]) == TYPE_INT, "I",
				"the first signal argument is %s" % str(args[0]))
			_check(str(args[1]["name"]) == "note" and int(args[1]["type"]) == TYPE_STRING, "I",
				"the second signal argument is %s" % str(args[1]))
	var error = store.connect("kotlin_spanned_signal", Callable(self, "_on_spanned"))
	_check(error == OK, "I", "connecting the declared signal answered %s" % str(error))
	var before := int(store.get("emissions"))
	store.call("kotlin_spanned_signal", 5, "note")
	_check(heard_calls == 1, "I", "the handler ran %d times for one emission" % heard_calls)
	if heard_calls == 1:
		_check(int(heard[0]) == 5 and str(heard[1]) == "note", "I", "the handler received %s" % str(heard))
	_check(int(store.get("emissions")) == before + 1, "I",
		"the emission count moved from %d to %d" % [before, int(store.get("emissions"))])
	store.call("kotlin_spanned_signal", 7, "again")
	_check(heard_calls == 2, "I", "the second emission reached %d handler calls" % heard_calls)
	store.disconnect("kotlin_spanned_signal", Callable(self, "_on_spanned"))
	store.call("kotlin_spanned_signal", 9, "muted")
	_check(heard_calls == 2, "I", "the handler still ran after disconnect: %d calls" % heard_calls)
	# The body ran a third time; only the connection went away.
	_check(int(store.get("emissions")) == before + 3, "I",
		"the signal body stopped counting after disconnect: %s" % str(store.get("emissions")))

func _on_spanned(amount, note) -> void:
	heard_calls += 1
	heard = [amount, note]

func _finish() -> void:
	print("SYNTAX_RESULT failures=", failures)
	# The shared finisher is what makes this scene iOS-visible: it frees the driver, waits out the frames the
	# loader's construction reference needs, and writes `user://probe-result.json` with the cleanup ledger in it.
	preload("res://scene/probe_result.gd").finish(get_tree(), "syntax_probe", failures)

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _signal_entry(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _prop(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("SYNTAX_FAIL ", case, ": ", detail)
