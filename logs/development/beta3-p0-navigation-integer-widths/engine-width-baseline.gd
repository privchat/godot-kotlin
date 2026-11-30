extends SceneTree

func _initialize() -> void:
	var agent := NavigationAgent2D.new()
	var query := NavigationPathQueryParameters3D.new()
	var wide := 0x100000000
	agent.max_neighbors = 10
	query.navigation_layers = 0xffffffff
	agent.call("set_max_neighbors", wide + 3)
	query.call("set_navigation_layers", wide + 7)
	var signed_truncated := agent.max_neighbors == 3
	var unsigned_truncated := query.navigation_layers == 7
	print("NAVIGATION_ENGINE_WIDTH_BASELINE signed_truncated=", signed_truncated, " unsigned_truncated=", unsigned_truncated)
	agent.free()
	quit(0 if signed_truncated and unsigned_truncated else 1)
