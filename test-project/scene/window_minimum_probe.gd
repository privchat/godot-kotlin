extends Node

class Twin extends Window:
    var minimum := Vector2(80, 60)
    func _get_contents_minimum_size() -> Vector2:
        return minimum

var failures := 0

func _check(ok: bool, detail: String) -> void:
    if not ok:
        failures += 1
        print("WINDOW_MINIMUM_FAIL ", detail)

func _ledger() -> Dictionary:
    var probe: Object = ClassDB.instantiate(&"KotlinScript") if ClassDB.class_exists(&"KotlinScript") else null
    if probe == null:
        return {}
    var state: String = probe.call("probe_state")
    var result := {}
    for key in ["instances_alive", "instance_create", "instance_free", "owned_live", "conn_live", "cb_held_live", "script_refs_held", "pending_release"]:
        result[key] = int(state.get_slice(key + "=", 1).get_slice(" ", 0).get_slice("]", 0))
    return result

func _ready() -> void:
    var before := _ledger()
    for round in range(3):
        var window := Window.new()
        window.visible = false
        window.set_script(load("res://scripts/kotlin_window_minimum.kt"))
        add_child(window)
        var twin := Twin.new()
        twin.visible = false
        add_child(twin)
        var plain := Window.new()
        plain.visible = false
        add_child(plain)
        var child := Control.new()
        child.custom_minimum_size = Vector2(31, 17)
        plain.add_child(child)
        var direct := window.get_contents_minimum_size() == Vector2(80, 60)
        var asks_before: int = window.call("kotlin_asks")
        window.wrap_controls = true
        twin.wrap_controls = true
        window.size = Vector2i(1, 1)
        twin.size = Vector2i(1, 1)
        var clamped := window.size == Vector2i(80, 60) and window.size == twin.size
        var engine_asked := int(window.call("kotlin_asks")) > asks_before
        window.call("kotlin_configure", Vector2(123, 71))
        twin.minimum = Vector2(123, 71)
        window.size = Vector2i(1, 1)
        twin.size = Vector2i(1, 1)
        var changed := window.size == Vector2i(123, 71) and window.size == twin.size
        window.content_scale_factor = 2.0
        twin.content_scale_factor = 2.0
        window.min_size = Vector2i(300, 50)
        twin.min_size = Vector2i(300, 50)
        window.size = Vector2i(1, 1)
        twin.size = Vector2i(1, 1)
        var scaled := window.size == Vector2i(300, 142) and window.size == twin.size
        window.wrap_controls = false
        window.size = Vector2i(1, 1)
        var unwrapped := window.size == Vector2i(300, 50)
        var native := plain.get_contents_minimum_size() == Vector2(31, 17)
        window.set_script(null)
        var detached := window.get_contents_minimum_size() == Vector2.ZERO
        var ids := [window.get_instance_id(), twin.get_instance_id(), plain.get_instance_id(), child.get_instance_id()]
        window.free()
        twin.free()
        plain.free()
        var cleaned := true
        for id in ids:
            cleaned = cleaned and not is_instance_id_valid(id)
        _check(direct and clamped and engine_asked and changed and scaled and unwrapped and native and detached and cleaned, "round " + str(round))
        print("WINDOW_MINIMUM_ROUND round=", round, " direct=", direct, " clamped=", clamped, " callback=", engine_asked, " changed=", changed, " scaled=", scaled, " unwrapped=", unwrapped, " native=", native, " detached=", detached, " cleaned=", cleaned)
    await get_tree().process_frame
    await get_tree().process_frame
    await get_tree().process_frame
    var after := _ledger()
    if not before.is_empty():
        for key in ["instances_alive", "owned_live", "conn_live", "cb_held_live", "script_refs_held", "pending_release"]:
            _check(after[key] == before[key], "unbalanced " + key)
        _check(after.instance_create - before.instance_create == 3 and after.instance_free - before.instance_free == 3, "create/free balance")
    print("WINDOW_MINIMUM_RESULT failures=", failures)
    preload("res://scene/probe_result.gd").finish(get_tree(), "window_minimum_probe", failures)
