extends Node

# A3/#39 acceptance: `Array` and `Dictionary` as script parameter and return types.
#
# The four spellings a script may declare — List<Long>, List<String>, Map<String, Long>, Map<String, String> —
# each cross in both directions here, and the cases are chosen for what a container cannot fake:
#
#  * A-g puts five parameters in one signature, one of them `Map<String, Long>`, whose declared type contains
#    the same comma the signature is split on. If the split were naive the positions shift and the answer this
#    case compares cannot come out right.
#  * A-j reads the total back out of the script's own field *after* the driver empties the array it passed in.
#    That is what distinguishes a snapshot from an alias, and no equality on the return value can show it.
#  * A-h refuses nine arguments, and the two counters separate the two refusal sites: `err_invalid_argument`
#    counts every one, while `container_fail` only rises where the engine handed back an element or key this
#    boundary does not carry (an object, a nested container, a non-text dictionary key). `[1, "two"]` is refused
#    with `container_fail` unchanged, which is the all-or-nothing rule rather than a truncation.
#  * A-i publishes ARRAY/DICTIONARY in the method metadata, so the Connections panel and `callv()` see the same
#    types the declaration says.
#  * A-l brackets a 200-round container loop with two `ps` readings and nothing between them, because #37
#    measured that the sampling traffic itself moves RSS by megabytes.

const ARRAY_PATH := "res://scripts/array_store.kt"
const ROUNDS := 200
const LOOP_RSS_LIMIT_KIB := 1024

var failures := 0
var store = null
var store_script = null

func _ready() -> void:
	print("ARRAY_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = ResourceLoader.load(ARRAY_PATH)
	_check(store_script != null and store_script.get_class() == "KotlinScript", "A-a",
		"array_store.kt loaded as %s" % ("null" if store_script == null else store_script.get_class()))
	if store_script == null:
		_finish()
		return

	# A-a: the script mounts on a Resource owner, like every `: GodotScript()` class.
	store = Resource.new()
	store.set_script(store_script)
	_check(store.get_script() == store_script, "A-a", "the scripted resource lost its script")
	var state_head: String = str(store.call("kotlin_state"))
	print("ARRAY_STATE_HEAD=", state_head)
	_check(state_head.contains("script=ArrayStore"), "A-a", "the path registry mounted %s" % state_head)
	var head: String = _probe()
	print("ARRAY_HEAD_STATE=", head)
	_check(_value(head, "instances_alive=") == 1.0, "A-a", "a Resource owner did not get a script instance: %s" % head)
	_check(_value(head, "base_refused=") == 0.0, "A-a", "the base rule refused a legal owner: %s" % head)
	_check(_value(head, "container_fail=") == 0.0, "A-a", "a container failed before the first case: %s" % head)

	# A-b: an array in, a scalar out — the read side alone.
	_check(int(store.call("kotlin_sum", [1, 2, 3])) == 6, "A-b", "kotlin_sum([1,2,3]) is not 6")
	_check(int(store.call("kotlin_sum", [7])) == 7, "A-b", "a one-element array did not read as one element")
	_check(int(store.call("kotlin_sum", [-4, 4])) == 0, "A-b", "negative elements were not read")

	# A-c: an array in *and* out, plus the rule that the answer is not the caller's array.
	var input = [1, 2, 3]
	var scaled: Array = store.call("kotlin_scale", input, 2)
	print("ARRAY_SCALED=", scaled)
	_check(scaled == [2, 4, 6], "A-c", "kotlin_scale answered %s" % [scaled])
	input.append(99)
	_check(scaled == [2, 4, 6], "A-c", "the returned array follows the argument it was built beside")
	scaled.append(7)
	_check(input == [1, 2, 3, 99], "A-c", "mutating the answer reached into the argument: %s" % [input])
	_check(store.call("kotlin_scale", [], 3) == [], "A-c", "an empty array did not round-trip as empty")

	# A-d: the text container, in both directions, and mixed with a scalar parameter.
	var words: Array = store.call("kotlin_upper", ["able", "baker"])
	print("ARRAY_UPPER=", words)
	_check(words == ["ABLE", "BAKER"], "A-d", "kotlin_upper answered %s" % [words])
	_check(str(store.call("kotlin_join", ["a", "b", "c"], "-")) == "a-b-c", "A-d",
		"kotlin_join answered %s" % str(store.call("kotlin_join", ["a", "b", "c"], "-")))
	_check(str(store.call("kotlin_join", [], "-")) == "", "A-d", "an empty text array joined to something else")

	# A-e: a dictionary in, a scalar out — the keyed read, through the engine's own `keys()`.
	_check(int(store.call("kotlin_total", {"hp": 30, "mp": 12})) == 42, "A-e",
		"kotlin_total answered %s for a two-key dictionary" % int(store.call("kotlin_total", {"hp": 30, "mp": 12})))
	_check(int(store.call("kotlin_total", {})) == 0, "A-e", "an empty dictionary was not read as empty")
	var many := {}
	for i in 8:
		many["k%d" % i] = i
	_check(int(store.call("kotlin_total", many)) == 28, "A-e", "an eight-key dictionary summed to %s" %
		int(store.call("kotlin_total", many)))

	# A-f: dictionaries out. Key order is the engine's hash order, so the comparison is on content, never a list.
	var tally: Dictionary = store.call("kotlin_tally", ["a", "b", "a", "c", "a", "b"])
	print("ARRAY_TALLY=", tally)
	_check(tally == {"a": 3, "b": 2, "c": 1}, "A-f", "kotlin_tally answered %s" % [tally])
	_check(store.call("kotlin_tally", []) == {}, "A-f", "an empty tally came back as %s" % [store.call("kotlin_tally", [])])
	var renamed: Dictionary = store.call("kotlin_prefix", {"k": "1", "j": "two"})
	print("ARRAY_PREFIX=", renamed)
	_check(renamed == {"k": "n_1", "j": "n_two"}, "A-f", "kotlin_prefix answered %s" % [renamed])
	var source = {"k": "1"}
	renamed = store.call("kotlin_prefix", source)
	source["extra"] = "x"
	_check(renamed.size() == 1, "A-f", "the returned dictionary shares its hash map with the argument")

	# A-g: five parameters, one of them a type containing a comma. This is the generator's positional test.
	var mixed: String = str(store.call("kotlin_mixed", [1, 2, 3], "hero", ["ab", "cde"], {"hp": 30, "mp": 12}, true))
	print("ARRAY_MIXED=", mixed)
	_check(mixed == "name=hero items=3 total=6 words=2 letters=5 scores=2 score=42 flag=true", "A-g",
		"the five-parameter signature answered %s" % mixed)

	# A-h: nine refusals, and the two counters that say *where* each one was refused.
	var before_rejects: String = _probe()
	var rounds_before: String = _field(str(store.call("kotlin_state")), "rounds=")
	_check(_call1(store, "kotlin_sum", "hero") == null, "A-h", "a String was accepted as List<Long>")
	_check(_call1(store, "kotlin_sum", [1, "two"]) == null, "A-h", "[1, \"two\"] was truncated instead of refused")
	var witness := Node2D.new()
	_check(_call1(store, "kotlin_sum", [witness]) == null, "A-h", "an object element was accepted as a Long")
	_check(_call1(store, "kotlin_sum", [[1, 2]]) == null, "A-h", "a nested array was accepted")
	_check(_call1(store, "kotlin_upper", [1]) == null, "A-h", "an INT element was accepted as text")
	_check(_call1(store, "kotlin_total", {"a": [1]}) == null, "A-h", "an array value was accepted in Map<String, Long>")
	_check(_call1(store, "kotlin_total", {1: 2}) == null, "A-h", "a non-text key was accepted as String")
	_check(_call1(store, "kotlin_total", "hero") == null, "A-h", "a String was accepted as Map<String, Long>")
	_check(_call2(store, "kotlin_scale", [1, 2], "two") == null, "A-h", "a String factor was accepted beside an array")
	var after_rejects: String = _probe()
	print("ARRAY_REJECT_TAIL_STATE=", after_rejects)
	_check(_delta(before_rejects, after_rejects, "err_invalid_argument=") == 9.0, "A-h",
		"%d arguments were refused, not 9: %s" % [_delta(before_rejects, after_rejects, "err_invalid_argument="), after_rejects])
	_check(_delta(before_rejects, after_rejects, "container_fail=") == 4.0, "A-h",
		"%d container elements were outside the carried set, not 4: %s" %
		[_delta(before_rejects, after_rejects, "container_fail="), after_rejects])
	_check(_field(str(store.call("kotlin_state")), "rounds=") == rounds_before, "A-h",
		"a refused argument still ran the method body")
	_check(_value(after_rejects, "err_too_few=") == _value(before_rejects, "err_too_few="), "A-h",
		"a container refusal was counted as an arity error")
	witness.free()

	# A-i: the metadata the editor reads. ARRAY and DICTIONARY have to be the published types.
	var listed: Array = store.get_method_list()
	var scale_entry = _method(listed, "kotlin_scale")
	print("ARRAY_METHOD_SCALE=", str(scale_entry))
	_check(scale_entry != null, "A-i", "kotlin_scale is missing from get_method_list()")
	if scale_entry != null:
		_check(int(scale_entry["return"]["type"]) == TYPE_ARRAY, "A-i",
			"kotlin_scale publishes return type %s, not ARRAY" % str(scale_entry["return"]))
		_check(scale_entry["args"].size() == 2, "A-i", "kotlin_scale publishes %d arguments" % scale_entry["args"].size())
	if scale_entry != null and scale_entry["args"].size() == 2:
		_check(int(scale_entry["args"][0]["type"]) == TYPE_ARRAY, "A-i",
			"the array parameter publishes as %s" % str(scale_entry["args"][0]))
		_check(int(scale_entry["args"][1]["type"]) == TYPE_INT, "A-i",
			"the Long beside the array parameter lost its type: %s" % str(scale_entry["args"][1]))
	var prefix_entry = _method(listed, "kotlin_prefix")
	_check(prefix_entry != null and int(prefix_entry["return"]["type"]) == TYPE_DICTIONARY, "A-i",
		"kotlin_prefix does not return DICTIONARY: %s" % str(prefix_entry))
	var mixed_entry = _method(store_script.get_script_method_list(), "kotlin_mixed")
	print("ARRAY_METHOD_MIXED=", str(mixed_entry))
	_check(mixed_entry != null and mixed_entry["args"].size() == 5, "A-i",
		"the comma inside Map<String, Long> broke the published arity: %s" % str(mixed_entry))
	if mixed_entry != null and mixed_entry["args"].size() == 5:
		for index in [0, 2]:
			_check(int(mixed_entry["args"][index]["type"]) == TYPE_ARRAY, "A-i",
				"argument %d of kotlin_mixed is not ARRAY: %s" % [index, str(mixed_entry["args"][index])])
		_check(int(mixed_entry["args"][3]["type"]) == TYPE_DICTIONARY, "A-i",
			"the Map<String, Long> argument is not DICTIONARY: %s" % str(mixed_entry["args"][3]))
		for pair in [[0, "items"], [1, "name"], [2, "words"], [3, "scores"], [4, "flag"]]:
			_check(str(mixed_entry["args"][pair[0]]["name"]) == pair[1], "A-i",
				"argument %d is named %s, not %s" % [pair[0], str(mixed_entry["args"][pair[0]]["name"]), pair[1]])

	# A-j: the read is a snapshot. The script recorded what it saw; emptying the caller's array afterwards has
	# to leave that record alone, which is only true if no engine array was retained.
	var watch = [10, 20, 30]
	_check(int(store.call("kotlin_sum", watch)) == 60, "A-j", "kotlin_sum(watch) did not see 60")
	watch.clear()
	var snapshot: String = str(store.call("kotlin_state"))
	print("ARRAY_SNAPSHOT=", snapshot)
	_check(_field(snapshot, "last_total=") == "60", "A-j", "the script aliased the caller's array: %s" % snapshot)
	_check(_field(snapshot, "last_size=") == "3", "A-j", "the recorded size followed the emptied array: %s" % snapshot)
	_check(int(store.call("kotlin_sum", watch)) == 0, "A-j", "the emptied array did not read as empty")

	# A-k: a long walk has no cap — the index the probe passes is the element count, not a guess.
	var big: Array = []
	for i in 64:
		big.append(i)
	_check(int(store.call("kotlin_sum", big)) == 2016, "A-k", "a 64-element array summed to %s" %
		int(store.call("kotlin_sum", big)))
	_check(int(store.call("kotlin_probe", big)) == 64, "A-k", "the walk reported %s elements" %
		int(store.call("kotlin_probe", big)))

	# A-l: container churn. Every built slot has to be released, and the only witness is resident memory,
	# because a leaked Variant moves no ledger this binding keeps.
	var churn_input = [1, 2, 3, 4]
	var churn_words = ["one", "two"]
	var churn_table = {"a": "1", "b": "2"}
	var churn_scores = {"a": 1, "b": 2}
	var loop_rss: float = _rss_kib()
	for round in ROUNDS:
		store.call("kotlin_scale", churn_input, round + 1)
		store.call("kotlin_tally", churn_words)
		store.call("kotlin_prefix", churn_table)
		store.call("kotlin_mixed", churn_input, "r", churn_words, churn_scores, true)
	var loop_rss_after: float = _rss_kib()
	print("ARRAY_LOOP_ONLY=", 4 * ROUNDS, " crossings rss_kib=", loop_rss_after - loop_rss)
	_check(loop_rss_after - loop_rss < float(LOOP_RSS_LIMIT_KIB), "A-l",
		"%d container crossings grew resident memory by %d KiB" % [4 * ROUNDS, int(loop_rss_after - loop_rss)])
	var churn_tail: String = _probe()
	print("ARRAY_CHURN_STATE=", churn_tail)
	_check(_value(churn_tail, "container_fail=") == _value(after_rejects, "container_fail="), "A-l",
		"a healthy container failed: %s" % churn_tail)
	_check(_value(churn_tail, "owned_live=") == 0.0, "A-l", "a container retained an owned reference: %s" % churn_tail)

	# A-z: everything the driver created is gone, and nothing was caught by a guard on the way.
	var state_before_finish: String = str(store.call("kotlin_state"))
	_check(state_before_finish.contains("label=arrystore"), "A-z", "the dispatcher stopped: %s" % state_before_finish)
	store = null
	store_script = null
	await get_tree().process_frame
	await get_tree().process_frame
	var tail: String = _probe()
	print("ARRAY_TAIL_STATE=", tail)
	_check(_value(tail, "instances_alive=") == 0.0, "A-z", "script instances outlived their owners: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "A-z", "a Script reference was left held: %s" % tail)
	_check(_value(tail, "pending_release=") == 0.0, "A-z", "the deferred release queue did not drain: %s" % tail)
	_check(_value(tail, "boundary=") == 0.0, "A-z", "a guarded boundary caught a Kotlin exception: %s" % tail)
	_check(_value(tail, "owned_open=") == _value(tail, "owned_released=") + _value(tail, "owned_dropped_on_free="),
		"A-z", "the reference ledger does not balance: %s" % tail)
	_check(_value(tail, "arg_reads=") > 40.0, "A-z", "the container reads were not counted as argument reads: %s" % tail)

	_finish()

func _finish() -> void:
	print("ARRAY_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _probe() -> String:
	# The probe is a KotlinScript object of its own and it dies here, so the counters A-z reads stay exact.
	var probe = KotlinScript.new()
	return probe.probe_state()

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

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

func _rss_kib() -> float:
	# Our own process, read the way an operator would. Deliberately only ever called outside a measured window.
	var output: Array = []
	var arguments := PackedStringArray(["-o", "rss=", "-p", str(OS.get_process_id())])
	if OS.execute("/bin/ps", arguments, output) != 0 or output.is_empty():
		push_warning("array_probe: could not read resident memory")
		return 0.0
	return float(str(output[0]).strip_edges())

# A refused argument is a script error, and a script error exits the function that raised it, so each bad call
# goes through its own one-call frame (the rule phase1h H-b and fault_probe both measure).
func _call1(node, method: String, argument) -> Variant:
	return node.call(method, argument)

func _call2(node, method: String, first, second) -> Variant:
	return node.call(method, first, second)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("ARRAY_FAIL ", case, ": ", detail)
