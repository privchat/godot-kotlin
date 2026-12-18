extends SceneTree

const CASES := {
	"arity_let_sum": [["a", "b", "c"], [TYPE_INT, TYPE_INT, TYPE_INT], TYPE_INT, [5, 10],
		[[[1], 16], [[1, 2], 13], [[1, 2, 3], 6]]],
	"arity_negative": [["step", "marker", "on"], [TYPE_INT, TYPE_STRING, TYPE_BOOL], TYPE_STRING, [-2, "-", false],
		[[[], "step=-2 marker=- on=false"], [[0], "step=0 marker=- on=false"],
		[[1, "中"], "step=1 marker=中 on=false"], [[1, "+", true], "step=1 marker=+ on=true"]]],
	"arity_float": [["scale", "step"], [TYPE_FLOAT, TYPE_INT], TYPE_STRING, [1.5, 2],
		[[[], "scale=1.5 step=2"], [[2.25], "scale=2.25 step=2"], [[2.25, 0], "scale=2.25 step=0"]]],
	"arity_mixed": [["scale", "label", "flag"], [TYPE_FLOAT, TYPE_STRING, TYPE_BOOL], TYPE_STRING, ["x", true],
		[[[1.25], "scale=1.25 label=x flag=true"], [[1.25, ""], "scale=1.25 label= flag=true"],
		[[1.25, "中", false], "scale=1.25 label=中 flag=false"]]],
	"kotlin_next": [["stance"], [TYPE_INT], TYPE_INT, [], [[[0], 1], [[1], 2], [[2], 0]]],
}

var failures := 0

func check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
		printerr("FAIL ", what)

# Only carry resolved primitive arguments across a backend boundary.
func resolve(method: Dictionary, supplied: Array) -> Variant:
	var args: Array = method.args
	var defaults: Array = method.default_args
	var first := args.size() - defaults.size()
	if supplied.size() < first or supplied.size() > args.size():
		return null
	var result := supplied.duplicate()
	for i in range(result.size(), args.size()):
		result.append(defaults[i - first])
	for i in args.size():
		if typeof(result[i]) != args[i].type:
			return null
	if method.name == "kotlin_next" and result[0] not in [0, 1, 2]:
		return null
	return result

func _initialize() -> void:
	var options := OS.get_cmdline_user_args()
	var managed := options[0] == "csharp"
	var sending := options[1] == "send"
	var refused := 0
	var bridge = null
	if sending and options[3] == "expanded":
		bridge = load("res://scripts/DefaultBridge.cs").new()
		for value in [1, "一"]:
			if bridge.ambiguous([value]):
				refused += 1
			else:
				check(false, "same-width overloads")
		for bad in [["arity_let_sum", []], ["arity_mixed", [1]], ["arity_negative", [null]],
				["arity_negative", [1, "-", false, 0]], ["absent", []]]:
			if bridge.expand(bad[0], bad[1]) == null:
				refused += 1
			else:
				check(false, "unsupported expansion")
	var expanded := 0
	var dispatch := []
	var messages := []
	if not sending:
		var packet = bytes_to_var(FileAccess.get_file_as_bytes(options[2]))
		messages = packet[0]
		dispatch = packet[1]
	var seen := {}
	var calls := 0
	var omitted := 0
	for file in (["ArityStore.cs", "EnumMetaStore.cs"] if managed else ["arity_store.kt", "enum_meta_store.kt"]):
		var script = load("res://scripts/" + file)
		var node = script.new()
		if managed and file == "ArityStore.cs":
			check(node.call("verify_source_defaults") == true, "C# compiler defaults")
			print("SOURCE_DEFAULTS checked=9")
		# Execute independent cases in the same order before serializing any calls.
		# Reflection order differs by backend. Never sort an actual recorded call stream.
		var methods: Array = script.get_script_method_list()
		methods.sort_custom(func(a, b): return str(a.name) < str(b.name))
		for m in methods:
			var key := str(m.name)
			if not CASES.has(key):
				continue
			check(not seen.has(key), key)
			seen[key] = true
			var spec: Array = CASES[key]
			check(m.args.size() == spec[0].size() and m["return"].type == spec[2], key)
			check(m.default_args == ([] if managed else spec[3]), key + " defaults")
			for i in m.args.size():
				check(m.args[i].name == spec[0][i] and m.args[i].type == spec[1][i], key + " parameter")
			if key == "kotlin_next":
				for field in [m.args[0], m["return"]]:
					check(field.usage == (6 if managed else 65542) and str(field.class_name) == ("" if managed else "EnumMetaStore.Posture"), key)
				for bad in [-1, 3, 4294967296]:
					check(resolve(m, [bad]) == null, "enum bounds")
			if m.default_args.size() != m.args.size():
				check(resolve(m, []) == null, "missing required arguments")
			check(resolve(m, [null, null, null, null]) == null, "extra argument")
			check(resolve(m, [null]) == null, "nil argument")
			print("META ", m)
			for pair in spec[4]:
				var args = resolve(m, pair[0])
				var missing: bool = pair[0].size() < m.args.size()
				if not managed or not missing:
					check(args != null, "required call unavailable")
				if managed and missing:
					check(args == null, "no reflected defaults")
					omitted += 1
					if bridge != null:
						var original: Array = pair[0].duplicate()
						args = bridge.expand(key, pair[0])
						check(args != null and original == pair[0], "expanded arguments")
						expanded += 1
				if sending:
					if args == null:
						continue
					check(node.callv(key, args if bridge != null else pair[0]) == pair[1], key + " source")
					messages.append([key, pair[0].size(), args])
					calls += 1
				else:
					for msg in messages:
						if msg[0] != key or msg[1] != pair[0].size() or (key == "kotlin_next" and msg[2] != pair[0]):
							continue
						var received = resolve(m, msg[2])
						check(received != null and received.size() == msg[2].size() and node.callv(key, received) == pair[1], key + " receiver")
						calls += 1
		var arity := str(file).to_lower().begins_with("arity")
		var adapter := preload("res://dispatch.gd")
		check(adapter.exercise(node, managed, arity, sending, options[3], dispatch, bridge), "dispatch " + file)
		if not sending:
			var damaged := dispatch.duplicate(true)
			if arity:
				damaged.pop_front()
			else:
				damaged[-1][1][0] = 1
			check(not adapter.exercise(node, managed, arity, false, options[3], damaged), "damaged dispatch")
		print("CONTRACT ", file, " source=", options[3], " rejected_corruption=", not sending)
		node.free()
	if bridge != null:
		if dispatch.has(["arity_window", [5, 2], "window/5/2"]):
			expanded += 1
		print("EXPANDED defaults=", expanded, " refused=", refused)
	if sending:
		var output := FileAccess.open(options[2], FileAccess.WRITE)
		output.store_buffer(var_to_bytes([messages, dispatch]))
		output.close()
	check(seen.size() == CASES.size() and calls == messages.size(), "method coverage")
	print("DISPATCH count=", dispatch.size())
	print("CALLS ", options[1], " count=", calls, " missing_defaults=", omitted, " failures=", failures)
	quit(int(failures != 0))
