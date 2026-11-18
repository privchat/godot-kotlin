extends Node

var failures := 0
const MAX := 9223372036854775807
const LARGE := 9007199254740993

func _check(ok: bool, detail: String) -> void:
    if not ok:
        failures += 1
        print("NULLABLE_ULONG_FAIL ", detail)

func _ready() -> void:
    var script := load("res://scripts/kotlin_nullable_ulong_store.kt")
    var resource := Resource.new()
    resource.set_script(script)
    _check(resource.get("optionalValues") == [null, 0, MAX], "defaults preserve signed INT maximum")
    var properties := {}
    for info in resource.get_property_list():
        properties[info.name] = info
    _check(properties.optionalValues.type == TYPE_ARRAY and properties.namedValues.type == TYPE_DICTIONARY and properties.indexedValues.type == TYPE_DICTIONARY, "property metadata")
    _check(resource.property_get_revert("optionalValues") == [null, 0, MAX], "exact revert default")
    _check(resource.get("emptyValues") == [] and resource.property_get_revert("emptyValues") == [], "empty default and revert")
    _check(resource.get("nilValues") == {"unset": null} and resource.property_get_revert("nilValues") == {"unset": null}, "NIL-only default and revert")
    var methods := {}
    for info in resource.get_method_list():
        methods[info.name] = info
    _check(methods.kotlin_values.args[0].type == TYPE_ARRAY and methods.kotlin_values["return"].type == TYPE_ARRAY and methods.kotlin_indices.args[0].type == TYPE_DICTIONARY, "method metadata")
    var array := [null, 0, LARGE, MAX]
    var names := {"unset": null, "large": LARGE, "max": MAX}
    var indices := {LARGE: null, -LARGE: MAX, 0: LARGE}
    _check(resource.call("kotlin_values", array) == [MAX, LARGE, 0, null], "list method roundtrip")
    _check(resource.call("kotlin_names", names) == names, "named method roundtrip")
    _check(resource.call("kotlin_indices", indices) == indices, "integer-key method roundtrip")
    resource.set("optionalValues", array)
    resource.set("namedValues", names)
    resource.set("indexedValues", indices)
    _check(resource.get("optionalValues") == array and resource.get("namedValues") == names and resource.get("indexedValues") == indices, "property roundtrip")
    # A rejected cell must not publish a prefix or execute the Kotlin method body.
    for bad in [[1, -1], [null, 1.0], [null, "1"]]:
        _check(resource.callv("kotlin_values", [bad]) == null, "reject list argument")
        resource.set("optionalValues", bad)
        _check(resource.get("optionalValues") == array, "atomic list property refusal")
    for bad in [{"ok": 1, "bad": -1}, {"ok": null, "bad": 1.0}, {0: 1}]:
        _check(resource.callv("kotlin_names", [bad]) == null, "reject named argument")
        resource.set("namedValues", bad)
        _check(resource.get("namedValues") == names, "atomic named property refusal")
    for bad in [{0: 1, 1: -1}, {0: null, 1: 1.0}, {"bad": 1}]:
        _check(resource.callv("kotlin_indices", [bad]) == null, "reject integer-key argument")
        resource.set("indexedValues", bad)
        _check(resource.get("indexedValues") == indices, "atomic integer-key property refusal")
    _check(resource.call("kotlin_calls") == 3, "rejected calls never execute")
    for name in ["kotlin_overflow_values", "kotlin_overflow_names", "kotlin_overflow_indices"]:
        _check(resource.callv(name, []) == null, "overflow return refused: " + name)
    _check(ResourceSaver.save(resource, "user://nullable-ulong.tres") == OK, "save")
    var restored := ResourceLoader.load("user://nullable-ulong.tres", "", ResourceLoader.CACHE_MODE_IGNORE)
    _check(restored != null and restored.get("optionalValues") == array and restored.get("namedValues") == names and restored.get("indexedValues") == indices, "exact saved reload")
    # Replace containers, clear every present cell, then clear whole collections.
    resource.set("optionalValues", [null])
    resource.set("namedValues", {"nil": null})
    resource.set("indexedValues", {LARGE: null})
    _check(resource.get("optionalValues") == [null] and resource.get("namedValues") == {"nil": null} and resource.get("indexedValues") == {LARGE: null}, "NIL cells")
    resource.set("optionalValues", [])
    resource.set("namedValues", {})
    resource.set("indexedValues", {})
    _check(resource.get("optionalValues").is_empty() and resource.get("namedValues").is_empty() and resource.get("indexedValues").is_empty(), "empty collections")
    resource = null
    restored = null
    script = null
    await get_tree().process_frame
    print("NULLABLE_ULONG_RESULT failures=", failures)
    preload("res://scene/probe_result.gd").finish(get_tree(), "nullable_ulong_probe", failures)
