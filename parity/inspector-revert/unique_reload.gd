extends SceneTree


func _initialize() -> void:
	var scene: Node = load("res://derived.tscn").instantiate()
	var peer := scene.get_node("Unit")
	var value: GradientTexture2D = scene.get("icon")
	var base: GradientTexture2D = peer.get("icon")
	var width := 32 if OS.get_environment("PARENT_REVISION") == "1" else 48
	var own: bool = value != base and value.gradient != base.gradient and value.gradient.get_color(0) == Color.RED
	own = own and value.width == 64 and scene.call("kotlin_icon") == "64x16"
	var inherited: bool = base.gradient.get_color(0) == Color.BLACK and base.width == width
	inherited = inherited and peer.call("kotlin_icon") == str(width) + "x16"
	print("INHERIT unique width=", value.width, " red=", own)
	print("INHERIT parent width=", base.width, " black=", inherited)
	scene.free()
	print("INHERIT_RESULT passed=", own and inherited)
	quit(0 if own and inherited else 1)
