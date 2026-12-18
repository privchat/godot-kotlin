extends SceneTree

func _initialize() -> void:
	var script = load("res://scripts/OrderProbe.cs")
	var node = script.new()
	var ok: bool = node.call("direct_calls")
	var methods: Array = script.get_script_method_list()
	for key in ["integer_first", "text_first"]:
		var matches := methods.filter(func(m): return m.name == key)
		var sample = 7 if key == "integer_first" else "七"
		var expected := "int/7" if key == "integer_first" else "text/七"
		var choose := preload("res://dispatch.gd")
		var other = "七" if key == "integer_first" else 7
		if matches.size() != 1 or choose.choose(methods, key, [sample]) != [sample] or choose.choose(methods, key, [other]) != null:
			printerr("Unexpected reflection: ", matches)
			ok = false
			continue
		var actual = node.callv(key, [sample])
		print("ORDER ", key, " type=", matches[0].args[0].type, " result=", actual)
		if actual != expected:
			ok = false
	node.free()
	print("ORDER passed=", ok)
	quit(int(not ok))
