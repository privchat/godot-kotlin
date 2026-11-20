extends SceneTree

const START := 9007199254740993
const DIRECT := START + 1
const DETOUR := START + 2
const GOAL := START + 3
const DIRECT_POSITIONS := [Vector3.ZERO, Vector3(1, 0, 0), Vector3(2, 0, 0)]
const DETOUR_POSITIONS := [Vector3.ZERO, Vector3(0, 2, -3), Vector3(2, 0, 0)]

func _initialize() -> void:
	call_deferred("_probe")

func _populate(graph: AStar3D) -> void:
	graph.add_point(START, Vector3.ZERO)
	graph.add_point(DIRECT, DIRECT_POSITIONS[1])
	graph.add_point(DETOUR, DETOUR_POSITIONS[1])
	graph.add_point(GOAL, Vector3(2, 0, 0))
	for waypoint in [DIRECT, DETOUR]:
		graph.connect_points(START, waypoint, false)
		graph.connect_points(waypoint, GOAL, false)

func _paths(graph: AStar3D, expected_ids: Array, expected_points: Array, partial: bool = false) -> bool:
	return (graph.get_id_path(START, GOAL, partial) == PackedInt64Array(expected_ids)
		and graph.get_point_path(START, GOAL, partial) == PackedVector3Array(expected_points)
		and graph.call("kotlin_astar_query_paths", START, GOAL, partial, expected_ids, expected_points) == true)

func _probe() -> void:
	var graph := AStar3D.new()
	var script := load("res://scripts/kotlin_astar3d.kt") as Script
	if script == null:
		print("ASTAR3D_RESULT failures=1")
		quit(1)
		return
	graph.set_script(script)
	if not graph.has_method("kotlin_astar_query_paths"):
		print("ASTAR3D_RESULT failures=1")
		quit(1)
		return
	var stock := AStar3D.new()
	_populate(graph)
	_populate(stock)
	var direct_ids := [START, DIRECT, GOAL]
	var detour_ids := [START, DETOUR, GOAL]
	var stock_path := stock.get_id_path(START, GOAL) == PackedInt64Array(direct_ids)
	var custom := _paths(graph, detour_ids, DETOUR_POSITIONS)
	var initial_hooks: bool = graph.call("kotlin_astar_observations") == "estimated=true penalized=true rejected=false"
	graph.neighbor_filter_enabled = true
	var filtered := _paths(graph, direct_ids, DIRECT_POSITIONS)
	var active_hooks: bool = graph.call("kotlin_astar_observations") == "estimated=true penalized=true rejected=true"
	graph.neighbor_filter_enabled = false

	graph.set_point_disabled(GOAL)
	var refused := _paths(graph, [], []) and graph.get_id_path(GOAL, START, true).is_empty()
	var partial := _paths(graph, [START, DETOUR], DETOUR_POSITIONS.slice(0, 2), true)
	graph.set_point_disabled(GOAL, false)
	var restored := _paths(graph, detour_ids, DETOUR_POSITIONS) and graph.get_id_path(GOAL, START).is_empty()

	# Keep the native graph and swap its script incarnation. The stored edges survive and the old callbacks stop.
	graph.set_script(null)
	var detached := (not graph.has_method("kotlin_astar_observations")
		and graph.get_id_path(START, GOAL) == PackedInt64Array(direct_ids)
		and graph.get_point_path(START, GOAL) == PackedVector3Array(DIRECT_POSITIONS))
	graph.set_script(script)
	var fresh: bool = graph.call("kotlin_astar_observations") == "estimated=false penalized=false rejected=false"
	var reattached := fresh and _paths(graph, detour_ids, DETOUR_POSITIONS)
	graph.set_script(null)
	graph.clear()
	stock.clear()
	var cleared := graph.get_point_count() == 0 and stock.get_point_count() == 0
	var weak: WeakRef = weakref(graph)
	graph = null
	var released := weak.get_ref() == null

	var passed := (stock_path and custom and initial_hooks and filtered and active_hooks and refused and partial
		and restored and detached and reattached and cleared)
	if script.resource_path.get_extension() == "kt":
		passed = passed and released
	print("ASTAR3D_WORKFLOW stock=", stock_path, " custom=", custom, " callbacks=", initial_hooks and active_hooks,
		" filtered=", filtered, " refused=", refused, " partial=", partial, " restored=", restored,
		" detached=", detached, " reattached=", reattached, " cleared=", cleared)
	print("ASTAR3D_RELEASE immediate=", released)
	print("ASTAR3D_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
