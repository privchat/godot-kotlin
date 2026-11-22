extends SceneTree

const START := 1 << 40
const DIRECT := START + 1
const DETOUR := START + 2
const GOAL := START + 3
const DIRECT_IDS := [START, DIRECT, GOAL]
const DETOUR_IDS := [START, DETOUR, GOAL]
const DIRECT_POINTS := [Vector2.ZERO, Vector2(1, 0), Vector2(2, 0)]
const DETOUR_POINTS := [Vector2.ZERO, Vector2(0, 2), Vector2(2, 0)]
const GRID_START := Vector2i(-2, 0)
const GRID_GOAL := Vector2i.ZERO
const GRID_DIRECT := [GRID_START, Vector2i(-1, 0), GRID_GOAL]
const GRID_DETOUR := [GRID_START, Vector2i(-2, -1), Vector2i(-1, -1), Vector2i(0, -1), GRID_GOAL]

func _initialize() -> void:
	call_deferred("_probe")

func _populate(graph: AStar2D) -> void:
	graph.add_point(START, Vector2.ZERO)
	graph.add_point(DIRECT, DIRECT_POINTS[1])
	graph.add_point(DETOUR, DETOUR_POINTS[1])
	graph.add_point(GOAL, Vector2(2, 0))
	for waypoint in [DIRECT, DETOUR]:
		graph.connect_points(START, waypoint, false)
		graph.connect_points(waypoint, GOAL, false)

func _graph_route(graph: AStar2D, ids: Array, points: Array) -> bool:
	return (graph.get_id_path(START, GOAL) == PackedInt64Array(ids)
		and graph.get_point_path(START, GOAL) == PackedVector2Array(points))

func _prepare_grid(grid: AStarGrid2D) -> void:
	grid.region = Rect2i(-2, -1, 3, 3)
	grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_NEVER
	grid.offset = Vector2(5, -3)
	grid.cell_size = Vector2(2, 4)
	grid.update()

func _grid_route(grid: AStarGrid2D, ids: Array) -> bool:
	var points := PackedVector2Array()
	for id: Vector2i in ids:
		points.append(Vector2(5 + id.x * 2, -3 + id.y * 4))
	return grid.get_id_path(GRID_START, GRID_GOAL) == ids and grid.get_point_path(GRID_START, GRID_GOAL) == points

func _probe() -> void:
	var graph_script := load("res://scripts/kotlin_astar2d.kt") as Script
	var grid_script := load("res://scripts/kotlin_astar_grid2d.kt") as Script
	if graph_script == null or grid_script == null:
		print("ASTAR2D_RESULT failures=1")
		quit(1)
		return

	var graph := AStar2D.new()
	var grid := AStarGrid2D.new()
	_populate(graph)
	_prepare_grid(grid)
	var stock := _graph_route(graph, DIRECT_IDS, DIRECT_POINTS) and _grid_route(grid, GRID_DIRECT)
	graph.set_script(graph_script)
	grid.set_script(grid_script)
	if not graph.has_method("kotlin_astar_state") or not grid.has_method("kotlin_astar_state"):
		print("ASTAR2D_RESULT failures=1")
		quit(1)
		return

	var graph_weighted := _graph_route(graph, DETOUR_IDS, DETOUR_POINTS)
	var initial_hooks: bool = graph.call("kotlin_astar_state") == "estimated=true penalized=true rejected=false"
	graph.neighbor_filter_enabled = true
	var filtered := _graph_route(graph, DIRECT_IDS, DIRECT_POINTS)
	var active_hooks: bool = graph.call("kotlin_astar_state") == "estimated=true penalized=true rejected=true"
	graph.neighbor_filter_enabled = false
	var filter_restored := _graph_route(graph, DETOUR_IDS, DETOUR_POINTS)

	var grid_weighted := _grid_route(grid, GRID_DETOUR)
	var grid_hooks: bool = grid.call("kotlin_astar_state") == "estimated=true penalized=true"
	graph.set_point_disabled(GOAL)
	grid.set_point_solid(GRID_GOAL)
	var refused := _graph_route(graph, [], []) and _grid_route(grid, [])
	graph.set_point_disabled(GOAL, false)
	grid.set_point_solid(GRID_GOAL, false)
	var restored := _graph_route(graph, DETOUR_IDS, DETOUR_POINTS) and _grid_route(grid, GRID_DETOUR)

	graph.set_script(null)
	grid.set_script(null)
	var detached := (not graph.has_method("kotlin_astar_state") and not grid.has_method("kotlin_astar_state")
		and _graph_route(graph, DIRECT_IDS, DIRECT_POINTS) and _grid_route(grid, GRID_DIRECT))
	graph.set_script(graph_script)
	grid.set_script(grid_script)
	var fresh: bool = (graph.call("kotlin_astar_state") == "estimated=false penalized=false rejected=false"
		and grid.call("kotlin_astar_state") == "estimated=false penalized=false")
	var reattached := fresh and _graph_route(graph, DETOUR_IDS, DETOUR_POINTS) and _grid_route(grid, GRID_DETOUR)

	graph.set_script(null)
	grid.set_script(null)
	graph.clear()
	grid.clear()
	var cleared := graph.get_point_count() == 0 and grid.region == Rect2i()
	var graph_weak: WeakRef = weakref(graph)
	var grid_weak: WeakRef = weakref(grid)
	graph = null
	grid = null
	var graph_released: bool = graph_weak.get_ref() == null
	var grid_released: bool = grid_weak.get_ref() == null

	var callbacks := initial_hooks and active_hooks and grid_hooks
	var passed := (stock and graph_weighted and filtered and filter_restored and grid_weighted
		and callbacks and refused and restored and detached and reattached and cleared)
	var native := graph_script.resource_path.get_extension() == "kt"
	if native:
		passed = passed and graph_released and grid_released
	print("ASTAR2D_WORKFLOW stock=", stock, " graph_weighted=", graph_weighted, " filtered=", filtered,
		" filter_restored=", filter_restored, " grid_weighted=", grid_weighted, " callbacks=", callbacks,
		" refused=", refused, " restored=", restored, " detached=", detached, " reattached=", reattached,
		" cleared=", cleared)
	print("ASTAR2D_RELEASE graph=", graph_released, " grid=", grid_released)
	if not native:
		# Dispose the managed wrappers after the common detach/clear workflow and record their release separately.
		var cleanup := AStar2D.new()
		cleanup.set_script(graph_script)
		cleanup.call("dispose_detached_routes", graph_weak, grid_weak)
		cleanup.set_script(null)
		var managed_graph_released: bool = graph_weak.get_ref() == null
		var managed_grid_released: bool = grid_weak.get_ref() == null
		passed = passed and managed_graph_released and managed_grid_released
		print("ASTAR2D_DISPOSE graph=", managed_graph_released, " grid=", managed_grid_released)
	print("ASTAR2D_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
