extends SceneTree

const START: int = 1 << 40
const DIRECT: int = START + 1
const ALTERNATE: int = START + 2
const GOAL: int = START + 3
const GRID_START := Vector2i(-2, 0)
const GRID_DIRECT := Vector2i(-1, 0)
const GRID_GOAL := Vector2i(0, 0)
const KINDS := ["2d", "3d", "grid2d"]
const KOTLIN_SCRIPTS := ["kotlin_astar_cost_2d.kt", "kotlin_astar_cost_3d.kt", "kotlin_astar_cost_grid2d.kt"]
const CSHARP_SCRIPTS := ["AStarCost2D.cs", "AStarCost3D.cs", "AStarCostGrid2D.cs"]
const GDSCRIPT_SCRIPTS := ["astar_cost_2d.gd", "astar_cost_3d.gd", "astar_cost_grid2d.gd"]

func _initialize() -> void:
	call_deferred("_probe")

func _prepare(graph, kind: String) -> void:
	if kind == "grid2d":
		graph.region = Rect2i(-2, -1, 3, 2)
		graph.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_NEVER
		graph.default_compute_heuristic = AStarGrid2D.HEURISTIC_MANHATTAN
		graph.default_estimate_heuristic = AStarGrid2D.HEURISTIC_MANHATTAN
		graph.update()
		graph.set_point_weight_scale(GRID_DIRECT, 2.5)
		return
	if kind == "2d":
		graph.add_point(START, Vector2.ZERO)
		graph.add_point(DIRECT, Vector2(1, 0))
		graph.add_point(ALTERNATE, Vector2(1, 1))
		graph.add_point(GOAL, Vector2(2, 0))
	else:
		graph.add_point(START, Vector3.ZERO)
		graph.add_point(DIRECT, Vector3(1, 0, 0))
		graph.add_point(ALTERNATE, Vector3(1, 0, 1))
		graph.add_point(GOAL, Vector3(2, 0, 0))
	graph.connect_points(START, DIRECT, false)
	graph.connect_points(START, ALTERNATE, false)
	graph.connect_points(DIRECT, GOAL, false)
	graph.connect_points(ALTERNATE, GOAL, false)

func _route(graph, kind: String) -> String:
	if kind == "grid2d":
		var route: Array[Vector2i] = graph.get_id_path(GRID_START, GRID_GOAL)
		if route == [GRID_START, GRID_DIRECT, GRID_GOAL]:
			return "direct"
		if route.size() == 5 and route.front() == GRID_START and route.back() == GRID_GOAL:
			return "alternate"
		return "unexpected"
	var route: PackedInt64Array = graph.get_id_path(START, GOAL)
	if route == PackedInt64Array([START, DIRECT, GOAL]):
		return "direct"
	if route == PackedInt64Array([START, ALTERNATE, GOAL]):
		return "alternate"
	return "unexpected"

func _attempt(graph: Object, kind: String, estimate: bool, cost: float, alternate: bool) -> String:
	graph.call("configure", estimate, cost, alternate)
	var route := _route(graph, kind)
	if int(graph.call("target_calls")) < 1 or int(graph.call("cost_calls")) < 2:
		return "callback_missing"
	return route

func _probe() -> void:
	var language := OS.get_environment("GODOT_ASTAR_COST_LANGUAGE")
	var scripts := CSHARP_SCRIPTS if language == "csharp" else (KOTLIN_SCRIPTS if language == "kotlin" else GDSCRIPT_SCRIPTS)
	var errors := 0
	for index in KINDS.size():
		var kind: String = KINDS[index]
		var script := load("res://scripts/" + scripts[index]) as Script
		var graph: RefCounted
		match kind:
			"2d": graph = AStar2D.new()
			"3d": graph = AStar3D.new()
			_: graph = AStarGrid2D.new()
		_prepare(graph, kind)
		var stock := _route(graph, kind)
		graph.set_script(script)
		if script == null or not graph.has_method("configure"):
			print("ASTAR_COST_MISSING kind=", kind)
			errors += 1
			continue

		var weighted := _attempt(graph, kind, false, 100.0, false)
		var positive_infinity := _attempt(graph, kind, false, INF, false)
		var negative_finite := _attempt(graph, kind, false, -100.0, true)
		var nan := _attempt(graph, kind, false, NAN, false)
		var wide_edge := _attempt(graph, kind, false, 1.0e100, false)
		var wide_estimate := _attempt(graph, kind, true, 1.0e100, false)
		var wide_negative := _attempt(graph, kind, false, -1.0e100, true)
		var infinite_estimate := _attempt(graph, kind, true, INF, false)
		var finite_max := _attempt(graph, kind, false, 3.4028234663852886e38, false)
		var recovered := _attempt(graph, kind, false, 100.0, false)
		graph.set_script(null)
		var detached := not graph.has_method("configure") and _route(graph, kind) == stock
		graph = null

		if stock != "direct" or weighted != recovered or not detached:
			errors += 1
		var cases := [weighted, positive_infinity, negative_finite, nan, wide_edge, wide_estimate, wide_negative, infinite_estimate, finite_max, recovered]
		if cases.has("callback_missing") or cases.has("unexpected"):
			errors += 1
		print("ASTAR_COST kind=", kind, " stock=", stock, " weighted=", weighted, " posinf=", positive_infinity,
			" negative=", negative_finite, " nan=", nan, " wide_edge=", wide_edge, " wide_estimate=", wide_estimate,
			" wide_negative=", wide_negative, " inf_estimate=", infinite_estimate, " finite_max=", finite_max,
			" recovered=", recovered, " detached=", detached)
	print("ASTAR_COST_RESULT failures=", errors)
	quit(0 if errors == 0 else 1)
