extends SceneTree

func _initialize() -> void:
    call_deferred("_run")

func _run() -> void:
    var control = Control.new()
    control.set_script(load("res://scripts/control_virtuals.kt"))
    var style = StyleBox.new()
    style.set_script(load("res://scripts/kotlin_style_box.kt"))
    style.set_content_margin_all(3.0)
    var control_ok = control.get_minimum_size() == Vector2(40, 30)
    var style_ok = style.get_minimum_size() == Vector2(30, 20)
    var csharp = "--csharp" in OS.get_cmdline_user_args()
    var refusals: Array[bool] = []
    if not csharp:
        for bad in [INF, -INF, NAN, 3.5e38]:
            for pair in [[bad, 14.0], [14.0, bad]]:
                control.kotlin_set_minimum(pair[0], pair[1])
                style.kotlin_set_minimum(pair[0], pair[1])
                refusals.append(control.get_minimum_size() == Vector2.ZERO and style.get_minimum_size() == Vector2(6, 6))
    control.kotlin_set_minimum(18.0, 24.0)
    style.kotlin_set_minimum(12.0, 10.0)
    var panel = PanelContainer.new()
    panel.add_theme_stylebox_override("panel", style)
    panel.add_child(control)
    root.add_child(panel)
    var panel_ok = panel.get_combined_minimum_size() == Vector2(30, 34)
    var recovery_ok = control.get_minimum_size() == Vector2(18, 24) and style.get_minimum_size() == Vector2(12, 10)
    panel.free()
    style = null
    print("LAYOUT_MINIMUM_SIZE_SHARED control=%s style=%s panel=%s recovery=%s" % [control_ok, style_ok, panel_ok, recovery_ok])
    print("LAYOUT_MINIMUM_SIZE_REFUSALS ", "typed" if csharp else str(refusals))
    var failures = int(not control_ok) + int(not style_ok) + int(not panel_ok) + int(not recovery_ok)
    failures += refusals.count(false)
    print("LAYOUT_MINIMUM_SIZE_RESULT failures=", failures)
    quit(int(failures != 0))
