extends SceneTree


func _initialize() -> void:
	var scene: Node = load("res://derived.tscn").instantiate()
	var peer := scene.get_node("Unit")
	var value: GradientTexture2D = scene.get("icon")
	var base: GradientTexture2D = peer.get("icon")
	var first := OS.get_environment("PARENT_REVISION") == "1"
	var width := 32 if first else 48
	var shared := value.gradient == base.gradient and value.gradient == load("res://ramp.tres")
	var ok: bool = value != base and value.width == 64 and scene.call("kotlin_icon") == "64x16"
	ok = ok and base.width == width and peer.call("kotlin_icon") == str(width) + "x16"
	var color := value.gradient.get_color(0)
	print("INHERIT texture=", value.width, " peer=", base.width, " ok=", ok)
	print("INHERIT shared=", shared, " color=", color.to_html(false))
	ok = ok and shared and color == (Color.BLACK if first else Color.GREEN)
	scene.free()
	print("INHERIT_RESULT passed=", ok)
	quit(0 if ok else 1)
