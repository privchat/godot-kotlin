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

func add_tabs(parent: Node, style: StyleBox, bottom: bool) -> TabContainer:
    var tabs := TabContainer.new()
    tabs.size = Vector2(220, 80)
    tabs.position = Vector2(0, 90 if bottom else 0)
    tabs.add_theme_stylebox_override(&"tab_selected", style)
    tabs.add_theme_stylebox_override(&"tab_unselected", style)
    if parent is SubViewport:
        # Keep native tab layout while excluding label pixels from the paint oracle.
        tabs.add_theme_color_override(&"font_selected_color", Color.TRANSPARENT)
        tabs.add_theme_color_override(&"font_unselected_color", Color.TRANSPARENT)
    tabs.tabs_position = TabContainer.POSITION_BOTTOM if bottom else TabContainer.POSITION_TOP
    var child := Control.new()
    child.name = &"Sample"
    tabs.add_child(child)
    parent.add_child(tabs)
    return tabs

func redraw(tabs: TabContainer) -> void:
    tabs.get_tab_bar().queue_redraw()

func sample_bands(image: Image, color: Color) -> Array[Vector2i]:
    var pixels: Array[Vector2i] = []
    for y in image.get_height():
        for x in image.get_width():
            if image.get_pixel(x, y) == color:
                pixels.append(Vector2i(x, y))
    return pixels

func expected_band(tabs: TabContainer, offset: int, flipped: bool) -> Array[Vector2i]:
    var bar := tabs.get_tab_bar()
    var origin := Vector2i(bar.global_position)
    var y := int(bar.size.y) + 7 - offset - 2 if flipped else offset
    var pixels: Array[Vector2i] = []
    for row in range(y, y + 2):
        for column in range(3, 7):
            pixels.append(origin + Vector2i(column, row))
    return pixels

func verify_frame(viewport: SubViewport, top: TabContainer, bottom: TabContainer, step: String) -> void:
    await process_frame
    RenderingServer.force_draw(false)
    var image := viewport.get_texture().get_image()
    if image == null or image.get_size() != viewport.size:
        check(false, "GPU readback size at " + step)
        return
    var matches := true
    var counts: Array[int] = []
    for offset in [1, 5]:
        var color := Color.MAGENTA if offset == 1 else Color.CYAN
        var pixels := sample_bands(image, color)
        var expected: Array[Vector2i] = []
        if top != null:
            expected.append_array(expected_band(top, offset, false))
        if bottom != null:
            expected.append_array(expected_band(bottom, offset, true))
        if pixels != expected:
            print("STYLEBOX_DRAW_RECT_PIXELS ", step, " offset=", offset,
                " actual=", pixels, " expected=", expected)
            matches = false
        counts.append(pixels.size())
    var hashing := HashingContext.new()
    hashing.start(HashingContext.HASH_SHA256)
    hashing.update(image.get_data())
    var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
    check(matches, "native tab transform must render exactly the expected bands at " + step)
    check(not directory.is_empty() and image.save_png(directory.path_join(step + ".png")) == OK,
        "save Metal frame at " + step)
    print("STYLEBOX_DRAW_RECT_METAL step=", step, " matches=", matches,
        " counts=", counts, " sha256=", hashing.finish().hex_encode())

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
    var parent: Node = root
    var viewport: SubViewport
    var arguments := OS.get_cmdline_user_args()
    var rd := "--require-rendering-device" in arguments
    var gl := "--require-opengl" in arguments
    var gpu := rd or gl
    var unavailable := (rd and RenderingServer.get_rendering_device() == null) or (gl and (
            DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3"))
    if gpu:
        if unavailable:
            check(false, "requested rendering driver unavailable")
            quit(1)
            return
        var container := SubViewportContainer.new()
        viewport = SubViewport.new()
        viewport.size = Vector2i(256, 192)
        viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
        root.add_child(container)
        container.add_child(viewport)
        parent = viewport
        top.call("kotlin_enable_draw_rect_paint")
        bottom.call("kotlin_enable_draw_rect_paint")
    var top_tabs := add_tabs(parent, top, false)
    var bottom_tabs := add_tabs(parent, bottom, true)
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

    if viewport != null:
        await verify_frame(viewport, top_tabs, bottom_tabs, "original")

    var plain := StyleBoxFlat.new()
    bottom_tabs.add_theme_stylebox_override(&"tab_selected", plain)
    bottom_tabs.add_theme_stylebox_override(&"tab_unselected", plain)
    await frames(5)
    var paused_count := int(bottom.call("kotlin_draw_rect_calls"))
    redraw(bottom_tabs)
    await frames(5)
    var replaced := int(bottom.call("kotlin_draw_rect_calls")) == paused_count
    if viewport != null:
        await verify_frame(viewport, top_tabs, null, "replaced")
    bottom_tabs.add_theme_stylebox_override(&"tab_selected", bottom)
    bottom_tabs.add_theme_stylebox_override(&"tab_unselected", bottom)
    await frames(5)
    redraw(bottom_tabs)
    await frames(5)
    var restored := int(bottom.call("kotlin_draw_rect_calls")) > paused_count
    check(replaced and restored, "replacement must stop and restoring must resume native callbacks")

    if viewport != null:
        await verify_frame(viewport, top_tabs, bottom_tabs, "restored")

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
    if viewport != null:
        await verify_frame(viewport, null, null, "released")
    print("STYLEBOX_DRAW_RECT dispatched=", dispatched, " positive=", valid,
        " replaced=", replaced, " restored=", restored, " released=", released)
    quit(0 if failures == 0 else 1)
