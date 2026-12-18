extends RefCounted

# Index by the actual value on the current backend. Never use a sparse value as an ordinal.
const CODES := [-7, 42, 4294967297]
const OVERLOADS := {
	"arity_over": [[[], "over/0"], [[-3], "over/1/-3"], [[-3, 0], "over/2/-3/0"]],
	"arity_window": [[[], "window/0"], [[5], "window/5/2"], [[5, 6], "window/5/6"]],
}

static func choose(methods: Array, key: String, supplied: Array) -> Variant:
	var selected = null
	for m in methods:
		if m.name != key:
			continue
		var width: int = m.args.size()
		var first: int = width - m.default_args.size()
		if supplied.size() > width or supplied.size() < first:
			continue
		var args := supplied.duplicate()
		for i in range(args.size(), width):
			args.append(m.default_args[i - first])
		var matches := true
		for i in width:
			if typeof(args[i]) != m.args[i].type:
				matches = false
		if matches:
			if selected != null:
				return null
			selected = args
	return selected

static func decode(code: Variant, managed: bool) -> Variant:
	if typeof(code) != TYPE_INT or code not in CODES:
		return null
	return code if managed else CODES.find(code)

static func exercise(node: Object, managed: bool, arity: bool, sending: bool, source: String, messages: Array, bridge = null) -> bool:
	var methods: Array = node.get_script().get_script_method_list()
	var expected := []
	if arity:
		for key in OVERLOADS:
			if choose(methods, key, [1, 2, 3]) != null or choose(methods, key, [true]) != null:
				return false
			if choose(methods + methods, key, []) != null:
				return false
			for pair in OVERLOADS[key]:
				var args = choose(methods, key, pair[0])
				if key == "arity_window" and pair[0].size() == 1 and managed:
					if args != null:
						return false
					# A full two-argument payload from Kotlin is still callable.
					if sending:
						if bridge == null:
							continue
						args = bridge.expand(key, pair[0])
						if args != [5, 2] or node.callv(key, args) != pair[1]:
							return false
					else:
						args = [5, 2]
				elif args == null or node.callv(key, pair[0]) != pair[1]:
					return false
				expected.append([key, args, pair[1]])
	else:
		var key := "next_sparse" if managed else "kotlin_next"
		for bad in [0, 1, 2, -8, 4294967296, 42.0, null]:
			if decode(bad, managed) != null:
				return false
		for i in CODES.size():
			var local: int = CODES[i] if managed else i
			var value = node.callv(key, [local])
			if typeof(value) != TYPE_INT or value != (CODES[(i + 1) % 3] if managed else (i + 1) % 3):
				return false
			expected.append(["posture", [CODES[i]], CODES[(i + 1) % 3]])
	if sending:
		messages.append_array(expected)
		return true
	var incoming := messages.filter(func(row): return (row[0] != "posture") == arity)
	if arity and source == "csharp":
		expected.erase(["arity_window", [5, 2], "window/5/2"])
	if incoming != expected:
		return false
	for item in incoming:
		var key: String = item[0]
		var args: Array = item[1].duplicate()
		var answer = item[2]
		if key == "posture":
			key = "next_sparse" if managed else "kotlin_next"
			args[0] = decode(args[0], managed)
			answer = decode(answer, managed)
			if args[0] == null or answer == null:
				return false
		if choose(methods, key, args) != args or node.callv(key, args) != answer:
			return false
	return true
