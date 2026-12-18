"""Stage the real mouse probe on an independent offscreen viewport."""
import shutil
from passive_tooltip_matrix import ROOT, SOURCE, stage
from mouse_frame import valid_mouse_frame


def prepare_mouse(scratch, sdk):
    source = ROOT / "test-project/scene/mouse_probe.gd"
    projects = stage(scratch, sdk, source, "control_virtuals.kt", "ControlVirtuals.cs", "MouseCanvas")
    shutil.copy2(SOURCE / "scripts/KFormat.cs", projects["csharp"] / "scripts")
    for project in projects.values():
        stage_driver(project / "probe.gd")
    return projects


def stage_driver(driver, packaged=False):
    text = driver.read_text()
    # Only replace the OS-specific setup, event transport and shutdown.
    body = text[text.index("\tvar button := _control"):]
    body = body.replace("Input.parse_input_event(event)", "get_viewport().push_input(event, true)")
    body = body.replace("await RenderingServer.frame_post_draw", "RenderingServer.force_draw(false)")
    body = body.replace('"user://mouse_probe_frame.png"', 'OS.get_environment("MOUSE_LOGS").path_join("drop.png")')
    if not packaged:
        body = body.replace('preload("res://scene/probe_result.gd").finish(get_tree(), "mouse_probe", failures)',
                        'get_tree().quit(0 if failures == 0 else 1)')
    body = body.replace("if _passive_pointer():", "if DisplayServer.get_name() == \"headless\":")
    body = body.replace("get_tree().root.get_final_transform() * ", "")
    driver.with_name("mouse.gd").write_text(text[:text.index("func _ready()")] + "func _ready() -> void:\n" + body)
    setup = """    if DisplayServer.get_name() != "headless" or RenderingServer.get_rendering_device() == null:
        quit(1)
        return
    RenderingServer.call_on_render_thread(func():
        print("CANVAS_RENDER_MAIN=", OS.get_thread_caller_id() == OS.get_main_thread_id()))
    var surface := SubViewport.new()
    surface.size = Vector2i(960, 540)
    surface.render_target_update_mode = SubViewport.UPDATE_ALWAYS
    root.add_child(surface)
    surface.notify_mouse_entered()
    surface.add_child(preload("res://mouse.gd").new())
"""
    if packaged:
        setup = setup.replace("quit(1)", "get_tree().quit(1)").replace("root.add_child", "add_child")
        setup = setup.replace("res://mouse.gd", "res://scene/mouse.gd")
        driver.write_text("extends Node\nfunc _ready() -> void:\n" + setup)
    else:
        driver.write_text("""extends SceneTree

func _initialize() -> void:
    _run.call_deferred()

func _run() -> void:
""" + setup)


def mouse_trace(out, output):
    rows = [line for line in output.splitlines() if line.startswith("MOUSE_")]
    if (len(rows) != 4 or not rows[0].startswith("MOUSE_CLICK ") or not rows[0].endswith(" clicks=1 last=20.0,20.0=true")
            or not rows[1].startswith("MOUSE_DRAG source=drag=1 ")
            or " dropped= target=drag=0 checks=" not in rows[1]
            or not rows[1].endswith(" dropped=payload@20,30->50,40")
            or rows[-1] != "MOUSE_RESULT failures=0" or not valid_mouse_frame(out / "drop.png", output)):
        raise RuntimeError("invalid mouse events or frame " + str(out))
    return rows
