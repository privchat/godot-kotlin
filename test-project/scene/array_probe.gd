extends Node

# A3/#39 acceptance: `Array` and `Dictionary` as script parameter and return types.
#
# The eight spellings a script may declare — List of Long/Double/Boolean/String, and the same four as the value
# type of `Map<String, …>` — each cross in both directions here, and the cases are chosen for what a container
# cannot fake:
#
#  * A-g puts five parameters in one signature, one of them `Map<String, Long>`, whose declared type contains
#    the same comma the signature is split on. If the split were naive the positions shift and the answer this
#    case compares cannot come out right.
#  * A-j reads the total back out of the script's own field *after* the driver empties the array it passed in.
#    That is what distinguishes a snapshot from an alias, and no equality on the return value can show it.
#  * A-h refuses nine arguments, and the two counters separate the two refusal sites: `err_invalid_argument`
#    counts every one, while `container_fail` only rises where the engine handed back an element or key this
#    boundary does not carry (a nested container, a non-text dictionary key). An **object** element no longer
#    belongs to that set — #44 gave the walk an OBJECT reader — so `[Node2D]` at a `List<Long>` is refused by the
#    declared element rule and raises `err_invalid_argument` alone. `[1, "two"]` behaves the same way, which is
#    the all-or-nothing rule rather than a truncation.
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
	_check(_delta(before_rejects, after_rejects, "container_fail=") == 3.0, "A-h",
		"%d container elements were outside the carried set, not 3: %s" %
		[_delta(before_rejects, after_rejects, "container_fail="), after_rejects])
	# `[witness]` is the case that changed with #44: the walk now *carries* an OBJECT element, so refusing it is
	# the declared `List<Long>` rule rather than a container failure. `obj_gone` stays 0 because the node is alive.
	_check(_delta(before_rejects, after_rejects, "obj_gone=") == 0.0, "A-h",
		"a live object element was counted as gone: %s" % after_rejects)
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

	# A-l: measure a full batch after the same workload has warmed the allocator.
	# Record cold RSS separately so first-touch pages do not look like sustained growth.
	var cold_rss: float = _rss_kib()
	_churn_containers(store)
	var loop_rss: float = _rss_kib()
	_churn_containers(store)
	var loop_rss_after: float = _rss_kib()
	print("ARRAY_WARMUP=", 4 * ROUNDS, " crossings rss_kib=", loop_rss - cold_rss)
	print("ARRAY_LOOP_ONLY=", 4 * ROUNDS, " crossings rss_kib=", loop_rss_after - loop_rss)
	_check(loop_rss_after - loop_rss < float(LOOP_RSS_LIMIT_KIB), "A-l",
		"%d container crossings grew resident memory by %d KiB" % [4 * ROUNDS, int(loop_rss_after - loop_rss)])
	var churn_tail: String = _probe()
	print("ARRAY_CHURN_STATE=", churn_tail)
	_check(_value(churn_tail, "container_fail=") == _value(after_rejects, "container_fail="), "A-l",
		"a healthy container failed: %s" % churn_tail)
	_check(_value(churn_tail, "owned_live=") == 0.0, "A-l", "a container retained an owned reference: %s" % churn_tail)

	# A-m: the FLOAT element. INT widens into a `List<Double>` exactly as it widens into a `Double` parameter
	# (`doubleArg` is the rule being applied elementwise), and the widening is one-directional — a FLOAT element
	# at a `List<Long>` is still refused. Every literal here is a dyadic rational, so the comparisons are `==`.
	var m_before: String = _probe()
	_check(store.call("kotlin_dsum", [1.5, 2.5]) == 4.0, "A-m", "kotlin_dsum([1.5,2.5]) answered %s" %
		str(store.call("kotlin_dsum", [1.5, 2.5])))
	_check(store.call("kotlin_dsum", [1, 2, 3]) == 6.0, "A-m", "an INT element did not widen into List<Double>")
	_check(store.call("kotlin_dsum", []) == 0.0, "A-m", "an empty double array summed to %s" % str(store.call("kotlin_dsum", [])))
	# 2^53+1 is the documented cost of that widening: an INT element becomes a double, and this is the value it
	# becomes. Asserted rather than avoided because a rule nobody measured is only an assumption.
	var widened = store.call("kotlin_dsum", [9007199254740993])
	print("ARRAY_WIDENED=", widened)
	_check(widened == 9007199254740992.0, "A-m", "2^53+1 widened to %s instead of the nearest double" % str(widened))
	var doubled: Array = store.call("kotlin_dscale", [1.5, 2.0], 2.0)
	print("ARRAY_DOUBLED=", doubled)
	_check(doubled == [3.0, 4.0], "A-m", "kotlin_dscale answered %s" % [doubled])
	_check(store.call("kotlin_dscale", [], 3.0) == [], "A-m", "an empty double array did not round-trip")
	# The rounds baseline is taken *here*, between the successful calls and the refusals: `rounds` counts the
	# calls above, so a baseline taken at the top of the case would compare two different things.
	var m_rounds: String = _field(str(store.call("kotlin_state")), "rounds=")
	_check(_call1(store, "kotlin_dsum", ["a"]) == null, "A-m", "a STRING element was accepted as Double")
	_check(_call1(store, "kotlin_dsum", [true]) == null, "A-m", "a BOOL element was accepted as Double")
	_check(_call1(store, "kotlin_sum", [1.5]) == null, "A-m", "a FLOAT element widened into List<Long>")
	var m_after: String = _probe()
	print("ARRAY_DOUBLE_TAIL_STATE=", m_after)
	_check(_delta(m_before, m_after, "err_invalid_argument=") == 3.0, "A-m",
		"%d double-list arguments were refused, not 3: %s" % [_delta(m_before, m_after, "err_invalid_argument="), m_after])
	_check(_delta(m_before, m_after, "container_fail=") == 0.0, "A-m",
		"a refused Double element was counted as an element outside the carried set: %s" % m_after)
	_check(_field(str(store.call("kotlin_state")), "rounds=") == m_rounds, "A-m",
		"a refused element argument still ran the method body")

	# A-n: the BOOL element, strict in both directions. `boolArg` accepts only BOOL, so `[1]` is not a
	# `List<Boolean>` — GDScript's truthiness is deliberately not this boundary's conversion rule.
	var n_before: String = _probe()
	_check(store.call("kotlin_count_true", [true, false, true]) == 2, "A-n",
		"kotlin_count_true([true,false,true]) answered %s" % str(store.call("kotlin_count_true", [true, false, true])))
	_check(store.call("kotlin_count_true", []) == 0, "A-n", "an empty flag array counted as %s" %
		str(store.call("kotlin_count_true", [])))
	var flipped: Array = store.call("kotlin_flip", [true, false, false])
	print("ARRAY_FLIPPED=", flipped)
	_check(flipped == [false, true, true], "A-n", "kotlin_flip answered %s" % [flipped])
	_check(store.call("kotlin_flip", []) == [], "A-n", "an empty flag array did not round-trip")
	# The snapshot rule again, this time for an element type the walk had never carried before: the script
	# records what it saw, and emptying the caller's array afterwards must not move the record.
	var watch_flags = [true, false, true]
	_check(store.call("kotlin_count_true", watch_flags) == 2, "A-n", "kotlin_count_true did not see two flags")
	watch_flags.clear()
	var flag_snapshot: String = str(store.call("kotlin_state"))
	print("ARRAY_FLAG_SNAPSHOT=", flag_snapshot)
	_check(_field(flag_snapshot, "last_total=") == "2", "A-n", "the script aliased the caller's flag array: %s" % flag_snapshot)
	_check(_field(flag_snapshot, "last_size=") == "3", "A-n", "the recorded flag size followed the emptied array: %s" % flag_snapshot)
	var n_rounds: String = _field(str(store.call("kotlin_state")), "rounds=")
	_check(_call1(store, "kotlin_count_true", [1]) == null, "A-n", "an INT 1 was accepted as a Boolean element")
	_check(_call1(store, "kotlin_count_true", ["true"]) == null, "A-n", "a STRING was accepted as a Boolean element")
	var n_after: String = _probe()
	print("ARRAY_FLAG_TAIL_STATE=", n_after)
	_check(_delta(n_before, n_after, "err_invalid_argument=") == 2.0, "A-n",
		"%d flag arguments were refused, not 2: %s" % [_delta(n_before, n_after, "err_invalid_argument="), n_after])
	_check(_delta(n_before, n_after, "container_fail=") == 0.0, "A-n", "a BOOL element refusal moved container_fail: %s" % n_after)
	_check(_field(str(store.call("kotlin_state")), "rounds=") == n_rounds, "A-n",
		"a refused flag element still ran the method body")

	# A-o: a `Map<String, Double>` value. The dictionary key rule is unchanged — a non-text key still fails
	# inside the walk, which is the one site that counts `container_fail` rather than `err_invalid_argument`.
	var o_before: String = _probe()
	_check(store.call("kotlin_dtotal", {"a": 0.5, "b": 1.25}) == 1.75, "A-o",
		"kotlin_dtotal answered %s for 0.5+1.25" % str(store.call("kotlin_dtotal", {"a": 0.5, "b": 1.25})))
	_check(store.call("kotlin_dtotal", {"a": 2}) == 2.0, "A-o", "an INT value did not widen into Map<String, Double>")
	_check(store.call("kotlin_dtotal", {}) == 0.0, "A-o", "an empty double dictionary summed to %s" %
		str(store.call("kotlin_dtotal", {})))
	var halved: Dictionary = store.call("kotlin_dhalve", {"a": 3.0, "b": 4.0})
	print("ARRAY_HALVED=", halved)
	_check(halved == {"a": 1.5, "b": 2.0}, "A-o", "kotlin_dhalve answered %s" % [halved])
	var o_rounds: String = _field(str(store.call("kotlin_state")), "rounds=")
	_check(_call1(store, "kotlin_dtotal", {"a": "x"}) == null, "A-o", "a STRING value was accepted in Map<String, Double>")
	_check(_call1(store, "kotlin_dtotal", {"a": true}) == null, "A-o", "a BOOL value was accepted in Map<String, Double>")
	_check(_call1(store, "kotlin_dtotal", {1: 2.0}) == null, "A-o", "a non-text key was accepted as String")
	var o_after: String = _probe()
	print("ARRAY_DOUBLE_MAP_TAIL_STATE=", o_after)
	_check(_delta(o_before, o_after, "err_invalid_argument=") == 3.0, "A-o",
		"%d double-dictionary arguments were refused, not 3: %s" % [_delta(o_before, o_after, "err_invalid_argument="), o_after])
	_check(_delta(o_before, o_after, "container_fail=") == 1.0, "A-o",
		"%d elements were outside the carried set in A-o, not 1 (the int key): %s" %
		[_delta(o_before, o_after, "container_fail="), o_after])
	_check(_field(str(store.call("kotlin_state")), "rounds=") == o_rounds, "A-o",
		"a refused dictionary value still ran the method body")

	# A-p: a `Map<String, Boolean>` value, and a non-container argument at the same slot.
	var p_before: String = _probe()
	_check(store.call("kotlin_gates", {"a": true, "b": false}) == 1, "A-p",
		"kotlin_gates answered %s for one true key" % str(store.call("kotlin_gates", {"a": true, "b": false})))
	_check(store.call("kotlin_gates", {}) == 0, "A-p", "an empty gate dictionary counted %s" % str(store.call("kotlin_gates", {})))
	var negated: Dictionary = store.call("kotlin_negate", {"a": true, "b": false})
	print("ARRAY_NEGATED=", negated)
	_check(negated == {"a": false, "b": true}, "A-p", "kotlin_negate answered %s" % [negated])
	var p_rounds: String = _field(str(store.call("kotlin_state")), "rounds=")
	_check(_call1(store, "kotlin_gates", {"a": 0}) == null, "A-p", "an INT 0 was accepted as a Boolean value")
	_check(_call1(store, "kotlin_gates", "hero") == null, "A-p", "a String was accepted as Map<String, Boolean>")
	var p_after: String = _probe()
	print("ARRAY_GATE_TAIL_STATE=", p_after)
	_check(_delta(p_before, p_after, "err_invalid_argument=") == 2.0, "A-p",
		"%d gate arguments were refused, not 2: %s" % [_delta(p_before, p_after, "err_invalid_argument="), p_after])
	_check(_field(str(store.call("kotlin_state")), "rounds=") == p_rounds, "A-p",
		"a refused gate argument still ran the method body")

	# A-q: the metadata published for the new element types. ARRAY/DICTIONARY/FLOAT/BOOL are what the
	# Connections panel and `callv()` get, so an element type that only works in the reader is not done.
	var new_listed: Array = store.get_method_list()
	var dscale_entry = _method(new_listed, "kotlin_dscale")
	print("ARRAY_METHOD_DSCALE=", str(dscale_entry))
	_check(dscale_entry != null, "A-q", "kotlin_dscale is missing from get_method_list()")
	if dscale_entry != null and dscale_entry["args"].size() == 2:
		_check(int(dscale_entry["args"][0]["type"]) == TYPE_ARRAY, "A-q",
			"the List<Double> parameter publishes as %s" % str(dscale_entry["args"][0]))
		_check(int(dscale_entry["args"][1]["type"]) == TYPE_FLOAT, "A-q",
			"the Double factor lost its type: %s" % str(dscale_entry["args"][1]))
		_check(int(dscale_entry["return"]["type"]) == TYPE_ARRAY, "A-q",
			"kotlin_dscale does not return ARRAY: %s" % str(dscale_entry["return"]))
	var flip_entry = _method(new_listed, "kotlin_flip")
	_check(flip_entry != null and int(flip_entry["args"][0]["type"]) == TYPE_ARRAY, "A-q",
		"kotlin_flip does not publish its List<Boolean> parameter: %s" % str(flip_entry))
	var gates_entry = _method(new_listed, "kotlin_gates")
	_check(gates_entry != null and int(gates_entry["return"]["type"]) == TYPE_INT, "A-q",
		"kotlin_gates does not return INT: %s" % str(gates_entry))
	var negate_entry = _method(new_listed, "kotlin_negate")
	_check(negate_entry != null and int(negate_entry["return"]["type"]) == TYPE_DICTIONARY, "A-q",
		"kotlin_negate does not return DICTIONARY: %s" % str(negate_entry))
	var dhalve_entry = _method(new_listed, "kotlin_dhalve")
	_check(dhalve_entry != null and int(dhalve_entry["args"][0]["type"]) == TYPE_DICTIONARY, "A-q",
		"the Map<String, Double> parameter does not publish as DICTIONARY: %s" % str(dhalve_entry))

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
	# The cumulative refusal count: nine arguments A-h refuses, plus ten from A-m..A-p (3 double-list,
	# 2 flag-list, 3 double-dictionary, 2 gate-dictionary). A case that silently stopped running would show up
	# here as a smaller total, which is the reason for asserting the sum and not only the per-case deltas.
	_check(_value(tail, "err_invalid_argument=") == 19.0, "A-z",
		"%s arguments were refused across the whole driver, not 19: %s" % [_value(tail, "err_invalid_argument="), tail])
	# Four of those are the elements and keys the walk still cannot carry — A-h's nested array, its array value,
	# its int key, and A-o's int key. Everything else is a type the walk reads but the declared element rule
	# refuses, and that difference is exactly what the two counters are for. (Matrix 1.6 reads a nested container
	# only in a generated engine-API answer; a script parameter keeps refusing it at the walk.)
	_check(_value(tail, "container_fail=") == 4.0, "A-z",
		"%s elements were outside the carried set, not 4: %s" % [_value(tail, "container_fail="), tail])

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

func _churn_containers(store: Object) -> void:
	var input := [1, 2, 3, 4]
	var words := ["one", "two"]
	var table := {"a": "1", "b": "2"}
	var scores := {"a": 1, "b": 2}
	for round in ROUNDS:
		store.call("kotlin_scale", input, round + 1)
		store.call("kotlin_tally", words)
		store.call("kotlin_prefix", table)
		store.call("kotlin_mixed", input, "r", words, scores, true)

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
