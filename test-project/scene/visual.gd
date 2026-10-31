extends Node

# Renders the string returned by the Kotlin/Native class and saves the actual framebuffer
# to a PNG, so the acceptance evidence is a real rendered image, not a log line.

func _ready() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var obj = NativeHello.new()
	$Label.text = obj.hello()
	await get_tree().process_frame
	var image := get_viewport().get_texture().get_image()
	var out := OS.get_environment("PHASE1_SHOT")
	if out == "":
		out = "/tmp/phase1-render.png"
	var err := image.save_png(out)
	print("PHASE1_RENDER_SAVED=", out, " err=", err, " size=", image.get_width(), "x", image.get_height())
	obj.free()
	get_tree().quit(0 if err == OK else 1)
