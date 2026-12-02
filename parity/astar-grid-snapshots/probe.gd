extends SceneTree

const SOURCE := "res://scripts/kotlin_astar_grid_snapshots.kt"
const GRID := Rect2i(-3, -2, 8, 5)
const CLIPPED := Rect2i(-3, -2, 7, 5)
const SELECTION := Rect2i(-10, -5, 14, 8)
const START := Vector2i(-3, 0)
const FINISH := Vector2i(4, 0)
const OBSTACLE := Vector2i(0, 0)
const WEIGHTED := Vector2i(1, -1)
const ZERO := Vector2i(2, 0)
const OUTSIDE := Vector2i(4, 2)


func _initialize() -> void:
	_probe.call_deferred()


func _grid(offset: Vector2 = Vector2(1.5, -2.5)) -> AStarGrid2D:
	var grid := AStarGrid2D.new()
	grid.region = GRID
	grid.cell_size = Vector2(10.0, 7.0)
	grid.offset = offset
	grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_NEVER
	grid.update()
	return grid


func _records(grid: AStarGrid2D) -> Array[String]:
	var points := grid.get_point_data_in_region(CLIPPED)
	var values: Array[String] = []
	if points.get_typed_builtin() != TYPE_DICTIONARY:
		return values
	for row in points:
		if row.size() != 4 or typeof(row.id) != TYPE_VECTOR2I or typeof(row.position) != TYPE_VECTOR2 \
				or typeof(row.solid) != TYPE_BOOL or typeof(row.weight_scale) != TYPE_FLOAT:
			return []
		values.append("%d,%d:%d,%d:%d:%d" % [
			row.id.x, row.id.y, int(row.position.x * 2), int(row.position.y * 2),
			1 if row.solid else 0, int(row.weight_scale * 2),
		])
	return values


func _collect() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var node := Node.new()
		node.set_script(load(path))
		for _frame in 3:
			node.call("CollectWrappers")
			await process_frame
		node.free()
	await process_frame


func _source(config: Resource) -> Dictionary:
	var grid := _grid()
	var direct := grid.get_id_path(START, FINISH)
	grid.set_point_solid(OBSTACLE)
	grid.set_point_weight_scale(WEIGHTED, 8.5)
	grid.set_point_weight_scale(ZERO, 0.0)
	var route := grid.get_id_path(START, FINISH)
	var world := grid.get_point_path(START, FINISH)
	var expected := _records(grid)
	var cells: bool = expected.size() == 35 and expected.front() == "-3,-2:-57,-33:0:2" \
		and expected.back() == "3,2:63,23:0:2" and expected.has("1,-1:23,-19:0:17") \
		and expected.has("2,0:43,-5:0:0") and expected.has("0,0:3,-5:1:2")
	var captured: bool = config.call("capture_grid", grid, SELECTION) == true and config.call("point_rows") == expected
	var clipped: bool = config.call("query_count", grid, GRID) == 40 \
		and config.call("query_count", grid, Rect2i(-1000000000, -1000000000, 2000000000, 2000000000)) == 40 \
		and config.call("query_count", grid, Rect2i(-1, -1, 0, 4)) == 0 \
		and config.call("query_count", grid, Rect2i(500, 500, 2, 2)) == 0
	var wide := AStarGrid2D.new()
	wide.region = Rect2i(-20, 0, 4097, 1)
	wide.update()
	var budget: bool = config.call("query_count", wide, Rect2i(-21, 0, 4097, 1)) == 4096 \
		and config.call("budget_refused", wide, wide.region) == true \
		and config.call("capture_grid", wide, wide.region) == false \
		and config.call("query_count", wide, Rect2i(4076, 0, 1, 1)) == 1
	var legacy: bool = config.call("legacy_grid_rows", grid, CLIPPED) == true
	var refused: bool = config.call("capture_grid", grid, Rect2i(2147483646, 0, 3, 1)) == false \
		and config.call("capture_grid", grid, Rect2i(0, 0, -1, 2)) == false
	var dirty := AStarGrid2D.new()
	dirty.region = GRID
	refused = config.call("capture_grid", dirty, CLIPPED) == false and refused
	var bad_position := _grid(Vector2(INF, 0))
	refused = config.call("capture_grid", bad_position, CLIPPED) == false and refused
	for weight in [NAN, INF]:
		grid.set_point_weight_scale(WEIGHTED, weight)
		refused = config.call("capture_grid", grid, CLIPPED) == false and refused
	grid.set_point_weight_scale(WEIGHTED, 1.0)
	grid.set_point_solid(OBSTACLE, false)
	var detached: bool = config.call("point_rows") == expected
	var rerouted := direct.has(OBSTACLE) and route.size() > direct.size() and not route.has(OBSTACLE)
	return {"refs": [weakref(grid), weakref(dirty), weakref(bad_position), weakref(wide)], "cells": cells, "clipped": clipped, "budget": budget,
		"captured": captured, "legacy": legacy, "refused": refused, "detached": detached, "rerouted": rerouted,
		"rows": expected, "route": route, "world": world}


func _apply(config: Resource, saved: Dictionary) -> Dictionary:
	var grid := _grid()
	grid.set_point_solid(OUTSIDE)
	grid.set_point_weight_scale(OUTSIDE, 5.5)
	var applied: bool = config.call("apply_grid", grid) == true and _records(grid) == saved.rows \
		and grid.is_point_solid(OUTSIDE) and grid.get_point_weight_scale(OUTSIDE) == 5.5
	var routed: bool = grid.get_id_path(START, FINISH) == saved.route and grid.get_point_path(START, FINISH) == saved.world
	var incompatible := _grid(Vector2(600, 700))
	incompatible.set_point_weight_scale(WEIGHTED, 4.5)
	var refused: bool = config.call("apply_grid", incompatible) == false \
		and incompatible.get_point_weight_scale(WEIGHTED) == 4.5 and not incompatible.is_point_solid(OBSTACLE)
	return {"refs": [weakref(grid), weakref(incompatible)], "applied": applied, "routed": routed, "refused": refused}


func _freed(refs: Array) -> bool:
	for _attempt in 8:
		await _collect()
		if refs.all(func(ref: WeakRef): return ref.get_ref() == null):
			return true
		await process_frame
	return false


func _probe() -> void:
	var script := load(SOURCE) as Script
	var config := script.new() as Resource if script and script.can_instantiate() else null
	if config == null:
		print("ASTAR_GRID_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var saved := _source(config)
	var original_freed := await _freed(saved.refs)
	var target := _apply(config, saved)
	var target_freed := await _freed(target.refs)
	var current: bool = config.call("point_rows") == saved.rows
	var config_ref: WeakRef = weakref(config)
	config = null
	var cleanup := await _freed([config_ref])
	var passed: bool = saved.cells and saved.clipped and saved.budget and saved.captured and saved.legacy and saved.refused \
		and saved.detached and saved.rerouted and original_freed and target.applied and target.routed and target.refused \
		and target_freed and current and cleanup
	print("ASTAR_GRID_SNAPSHOTS_SHARED cells=", saved.cells, " clipped=", saved.clipped, " budget=", saved.budget, " captured=", saved.captured,
		" legacy=", saved.legacy, " rejected=", saved.refused, " detached=", saved.detached and current,
		" source_freed=", original_freed, " applied=", target.applied, " routed=", target.routed and saved.rerouted,
		" refused_geometry=", target.refused, " cleanup=", target_freed and cleanup)
	print("ASTAR_GRID_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
