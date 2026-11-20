extends SceneTree

var failures := 0

func _initialize() -> void:
    run.call_deferred()

func frames(count: int) -> void:
    for _i in count:
        await process_frame

func check(value: bool, detail: String) -> void:
    if not value:
        failures += 1
        print("STYLEBOX_DRAW_RECT_FAIL ", detail)

func add_tabs(style: StyleBox, bottom: bool) -> TabContainer:
    var tabs := TabContainer.new()
    tabs.size = Vector2(220, 80)
    tabs.position = Vector2(0, 90 if bottom else 0)
    tabs.add_theme_stylebox_override(&"tab_selected", style)
    tabs.add_theme_stylebox_override(&"tab_unselected", style)
    tabs.tabs_position = TabContainer.POSITION_BOTTOM if bottom else TabContainer.POSITION_TOP
    var child := Control.new()
    child.name = &"Sample"
    tabs.add_child(child)
    root.add_child(tabs)
    return tabs

func redraw(tabs: TabContainer) -> void:
    tabs.get_tab_bar().queue_redraw()

func run() -> void:
    var script := load("res://scripts/kotlin_style_box.kt") as Script
    var top := StyleBox.new()
    var bottom := StyleBox.new()
    top.set_script(script)
    bottom.set_script(script)
    if not bottom.has_method("kotlin_draw_rect_calls"):
        print("STYLEBOX_DRAW_RECT available=false")
        quit(1)
        return
    var top_tabs := add_tabs(top, false)
    var bottom_tabs := add_tabs(bottom, true)
    await frames(12)
    redraw(top_tabs)
    redraw(bottom_tabs)
    await frames(5)
    var top_count := int(top.call("kotlin_draw_rect_calls"))
    var bottom_count := int(bottom.call("kotlin_draw_rect_calls"))
    var dispatched := top_count == 0 and bottom_count > 0
    var valid := bool(bottom.call("kotlin_draw_rect_valid"))
    check(dispatched, "only the vertically flipped tab style must receive get_draw_rect")
    check(valid, "the engine must send the positive tab drawing rectangle")

    var plain := StyleBoxFlat.new()
    bottom_tabs.add_theme_stylebox_override(&"tab_selected", plain)
    bottom_tabs.add_theme_stylebox_override(&"tab_unselected", plain)
    await frames(5)
    var paused_count := int(bottom.call("kotlin_draw_rect_calls"))
    redraw(bottom_tabs)
    await frames(5)
    var replaced := int(bottom.call("kotlin_draw_rect_calls")) == paused_count
    bottom_tabs.add_theme_stylebox_override(&"tab_selected", bottom)
    bottom_tabs.add_theme_stylebox_override(&"tab_unselected", bottom)
    await frames(5)
    redraw(bottom_tabs)
    await frames(5)
    var restored := int(bottom.call("kotlin_draw_rect_calls")) > paused_count
    check(replaced and restored, "replacement must stop and restoring must resume native callbacks")

    var top_weak: WeakRef = weakref(top)
    var bottom_weak: WeakRef = weakref(bottom)
    top_tabs.free()
    bottom_tabs.free()
    top = null
    bottom = null
    plain = null
    await frames(3)
    # The .NET witness releases its wrappers explicitly through this separate helper.
    if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
        var collector := Node.new()
        collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
        for _i in range(3):
            collector.call("CollectWrappers")
            await process_frame
        collector.free()
    var released := top_weak.get_ref() == null and bottom_weak.get_ref() == null
    check(released, "both script-backed StyleBoxes must release with their tabs and wrappers")
    print("STYLEBOX_DRAW_RECT dispatched=", dispatched, " positive=", valid,
        " replaced=", replaced, " restored=", restored, " released=", released)
    quit(0 if failures == 0 else 1)
