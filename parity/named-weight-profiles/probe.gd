extends SceneTree

func _initialize() -> void:
	probe.call_deferred()

func persisted(resource: Resource, required: Dictionary, optional: Dictionary, extension: String) -> bool:
	var path := "user://weights-%s.%s" % [str(OS.get_process_id()), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and loaded != null and loaded.get("weights") == required and loaded.get("optionalWeights") == optional

func _matches_group(value: Variant, expected: Dictionary, key_type: int, cell_type: int, inner_key_type: int = TYPE_INT) -> bool:
	if not value is Dictionary or value != expected or value.get_typed_key_builtin() != key_type \
			or value.get_typed_value_builtin() != TYPE_DICTIONARY:
		return false
	for key: Variant in expected:
		if value[key].get_typed_key_builtin() != inner_key_type or value[key].get_typed_value_builtin() != cell_type:
			return false
	return true


func shared_groups(resource: Resource, required_field: StringName, optional_field: StringName,
		group: Variant, sibling: Variant, default_id: int, marker: String, kotlin: bool, integer: bool = false) -> bool:
	const a := 9007199254740992
	const b := 9007199254740993
	var key_type := typeof(group)
	var default_value: Variant = -2147483648 if integer else 0.5
	var defaults: bool = resource.get(required_field) == {group: {default_id: default_value}} and resource.get(optional_field) == {}
	var required_type := TYPE_INT if integer else TYPE_FLOAT
	var required_values := {a: 2147483647, b: -2147483648} if integer else {a: 0.125, b: -0.0}
	var optional_values := {a: -2147483648, b: null} if integer else {a: 0.25, b: null}
	var required_cells := Dictionary(required_values, TYPE_INT, &"", null, required_type, &"", null)
	var optional_cells := Dictionary(optional_values, TYPE_INT, &"", null, TYPE_NIL, &"", null)
	var empty_required := Dictionary({}, TYPE_INT, &"", null, required_type, &"", null)
	var empty_optional: Dictionary[int, Variant] = {}
	var required := Dictionary({group: required_cells, sibling: empty_required}, key_type, &"", null, TYPE_DICTIONARY, &"", null)
	var optional := Dictionary({group: optional_cells, sibling: empty_optional}, key_type, &"", null, TYPE_DICTIONARY, &"", null)
	var exact := false
	var typed := false
	var saved := false
	var text_typed := false
	var binary_shape := "missing"
	if _has_property(resource, required_field) and _has_property(resource, optional_field):
		resource.set(required_field, required)
		resource.set(optional_field, optional)
		var actual: Variant = resource.get(required_field)
		var actual_optional: Variant = resource.get(optional_field)
		exact = actual == required and actual_optional == optional
		typed = _matches_group(actual, required, key_type, required_type) and _matches_group(actual_optional, optional, key_type, TYPE_NIL)
		saved = true
		for extension: String in ["tres", "res"]:
			var path := "user://weight-groups-%s-%s.%s" % [marker, OS.get_process_id(), extension]
			if ResourceSaver.save(resource, path) != OK:
				saved = false
				continue
			var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
			var removed := DirAccess.remove_absolute(path) == OK
			if restored == null or not removed:
				saved = false
				continue
			actual = restored.get(required_field)
			actual_optional = restored.get(optional_field)
			saved = actual == required and actual_optional == optional and saved
			var restored_typed := _matches_group(actual, required, key_type, required_type) \
				and _matches_group(actual_optional, optional, key_type, TYPE_NIL)
			if extension == "tres":
				text_typed = restored_typed
			elif restored_typed:
				binary_shape = "typed"
			elif _matches_group(actual, required, key_type, TYPE_NIL, TYPE_NIL) \
					and _matches_group(actual_optional, optional, key_type, TYPE_NIL, TYPE_NIL):
				binary_shape = "untyped_inner"
			else:
				binary_shape = "unexpected"
	print(marker, "_WEIGHT_PROFILE_SHARED defaults=", defaults, " exact=", exact, " typed=", typed, " persisted=", saved)
	print(marker, "_WEIGHT_PROFILE_PERSISTENCE_SHAPE text_typed=", text_typed, " binary=", binary_shape)
	return defaults and exact and typed and saved and text_typed \
		and binary_shape == ("typed" if kotlin else "untyped_inner")


func _has_property(resource: Resource, field: StringName) -> bool:
	for property: Dictionary in resource.get_property_list():
		if property["name"] == field:
			return true
	return false


func probe() -> void:
	var filename := OS.get_cmdline_user_args()[0]
	var script := load(filename) as Script
	var instance := script.new() as Resource if script and script.can_instantiate() else null
	if instance == null or not instance.has_method("apply_weights"):
		print("WEIGHT_PROFILES unavailable")
		quit(1)
		return
	const a := 9007199254740992
	const b := 9007199254740993
	const c := 9007199254740994
	var profile := &"默认🎮"
	var required := {profile:{a: 0.125, b: 0.5}, &"空": {}}
	var optional := {profile:{a: 0.25, b: null, c: 4.5}, &"空": {}}
	var accepted: bool = instance.call("echo_weights", required) == required and instance.call("echo_optional_weights", optional) == optional
	var source := optional.duplicate(true)
	var copied: Variant = instance.call("echo_optional_weights", source)
	source[profile][a] = 3.5
	var detached: bool = copied == optional
	if detached:
		copied[profile][a] = 6.5
		detached = source[profile][a] == 3.5
	var required_cells: Dictionary[int, float] = {a: 0.125, b: 0.5}
	var optional_cells: Dictionary[int, Variant] = {a: 0.25, b: null, c: 4.5}
	var empty_required: Dictionary[int, float] = {}
	var empty_optional: Dictionary[int, Variant] = {}
	var required_typed: Dictionary[StringName, Dictionary] = {profile: required_cells, &"空": empty_required}
	var optional_typed: Dictionary[StringName, Dictionary] = {profile: optional_cells, &"空": empty_optional}
	instance.set("weights", required_typed)
	instance.set("optionalWeights", optional_typed)
	var invalid := [{profile: {a: 3.0, b: NAN}}, {profile: {a: 3.0, b: INF}}, {profile: {a: 3.0, b: 4}}, {"默认🎮": {a: 3.0}}, {profile: {true: 4.0}}]
	var rejected: bool = instance.callv("echo_weights", [{profile: {a: null}}]) == null
	for bad in invalid:
		rejected = rejected and instance.callv("echo_optional_weights", [bad]) == null
	var graph := AStar2D.new()
	for point in [a, b, c]:
		graph.add_point(point, Vector2(point - a, 0), 2.0)
	graph.connect_points(a, b)
	graph.connect_points(b, c)
	var applied: bool = instance.call("apply_weights", graph, profile) == true and graph.get_point_weight_scale(a) == 0.25 and graph.get_point_weight_scale(b) == 2.0 and graph.get_point_weight_scale(c) == 4.5 and graph.get_id_path(a, c) == PackedInt64Array([a,b,c])
	var no_partial_cells: Dictionary[int, Variant] = {a: 1.0, 7: 2.0}
	var no_partial_group: Dictionary[StringName, Dictionary] = {&"invalid": no_partial_cells}
	instance.set("optionalWeights", no_partial_group)
	var no_partial: bool = instance.call("apply_weights", graph, &"invalid") == false and graph.get_point_weight_scale(a) == 0.25
	instance.set("optionalWeights", optional_typed)
	var text := persisted(instance, required, optional, "tres")
	var binary := persisted(instance, required, optional, "res")
	var indexed_shared := shared_groups(instance, &"indexedWeights", &"optionalIndexedWeights",
		b, a, -b, "INDEXED", filename.ends_with(".kt"))
	var text_shared := shared_groups(instance, &"textWeights", &"optionalTextWeights",
		"读取:🚀", "", b, "TEXT", filename.ends_with(".kt"))
	var int32_shared := shared_groups(instance, &"indexedIntegerWeights", &"optionalIndexedIntegerWeights",
		b, a, -b, "INT32", filename.ends_with(".kt"), true)
	var property_ok := true
	if filename.ends_with(".kt"):
		var read: Dictionary = instance.get("optionalWeights")
		var typed: bool = read.get_typed_key_builtin() == TYPE_STRING_NAME and read[profile].get_typed_key_builtin() == TYPE_INT and read[profile].get_typed_value_builtin() == TYPE_NIL and instance.get("weights")[profile].get_typed_value_builtin() == TYPE_FLOAT
		read[profile][a] = 8.5
		optional_cells[a] = 9.5
		var property_detached: bool = instance.get("optionalWeights") == optional
		instance.set("weights", {profile: {a: 7.0, b: null}})
		var property_rejected: bool = instance.get("weights") == required
		for bad in invalid:
			instance.set("optionalWeights", bad)
			property_rejected = property_rejected and instance.get("optionalWeights") == optional
		var defaults: bool = script.get_property_default_value("weights") == {profile: {b: 0.5}} and script.get_property_default_value("optionalWeights") == {}
		property_ok = typed and property_detached and property_rejected and defaults
		var indexed_groups := _typed_groups(instance, &"indexedWeights", &"optionalIndexedWeights",
			&"echo_indexed_weights", &"echo_optional_indexed_weights", 9007199254740993, 9007199254740992, "bad", "INDEXED")
		var text_groups := _typed_groups(instance, &"textWeights", &"optionalTextWeights",
			&"echo_text_weights", &"echo_optional_text_weights", "读取:🚀", "empty", &"different key type", "TEXT")
		var int32_groups := _typed_groups(instance, &"indexedIntegerWeights", &"optionalIndexedIntegerWeights",
			&"echo_indexed_integer_weights", &"echo_optional_indexed_integer_weights", b, a, "bad", "INT32", true)
		property_ok = property_ok and indexed_groups and text_groups and int32_groups
		print("WEIGHT_PROFILES_KOTLIN typed=", typed, " property_detached=", property_detached, " property_rejected=", property_rejected, " defaults=", defaults)
	print("WEIGHT_PROFILES accepted=", accepted, " detached=", detached, " rejected=", rejected, " applied=", applied, " no_partial=", no_partial, " text=", text, " binary=", binary)
	quit(0 if accepted and detached and rejected and applied and no_partial and text and binary \
		and indexed_shared and text_shared and int32_shared and property_ok else 1)


func _typed_groups(instance: Resource, required_field: StringName, optional_field: StringName,
		required_method: StringName, optional_method: StringName, group: Variant,
		sibling: Variant, wrong_key: Variant, marker: String, integer: bool = false) -> bool:
	const point := -9007199254740993
	var accepted := true
	var detached := true
	var refused := true
	for nullable: bool in [false, true]:
		var method := optional_method if nullable else required_method
		var field := optional_field if nullable else required_field
		var limit: Variant = 2147483647 if integer else 0.125
		var minimum: Variant = -2147483648 if integer else -0.0
		var changed: Variant = 5 if integer else 3.5
		var returned: Variant = 6 if integer else 4.5
		var expected := {group: {point: limit, 0: null if nullable else minimum}, sibling: {}}
		var source: Dictionary = expected.duplicate(true)
		var result: Variant = instance.call(method, source)
		instance.set(field, source)
		source[group][point] = changed
		accepted = accepted and result == expected and instance.get(field) == expected
		if result is Dictionary and result.has(group):
			detached = detached and result.get_typed_key_builtin() == typeof(group) \
				and result[group].get_typed_key_builtin() == TYPE_INT \
				and result[group].get_typed_value_builtin() == (TYPE_NIL if nullable else (TYPE_INT if integer else TYPE_FLOAT))
			result[group][point] = returned
			detached = detached and instance.get(field) == expected and source[group][point] == changed
		else:
			detached = false
		var invalid_groups: Array[Dictionary] = [{wrong_key: {0: limit}}, {group: {point: limit, 0: true}}]
		if integer:
			invalid_groups.append({group: {point: limit, 0: 2147483648}})
			invalid_groups.append({group: {point: -2147483649, 0: minimum}})
		else:
			invalid_groups.append({group: {0: INF}})
		for invalid: Dictionary in invalid_groups:
			refused = instance.callv(method, [invalid]) == null and refused
			instance.set(field, invalid)
			refused = instance.get(field) == expected and refused
	print(marker, "_WEIGHT_PROFILES_KOTLIN accepted=", accepted, " detached=", detached, " refused=", refused)
	return accepted and detached and refused
