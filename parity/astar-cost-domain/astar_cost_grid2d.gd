extends AStarGrid2D

var test_estimate := false
var test_cost := 0.0
var alternate := false
var calls := 0
var targets := 0

func configure(estimate: bool, value: float, use_alternate: bool) -> void:
	test_estimate = estimate
	test_cost = value
	alternate = use_alternate
	calls = 0
	targets = 0

func cost_calls() -> int:
	return calls

func target_calls() -> int:
	return targets

func _distance(from_id: Vector2i, to_id: Vector2i) -> float:
	return absi(from_id.x - to_id.x) + absi(from_id.y - to_id.y)

func _estimate_cost(from_id: Vector2i, end_id: Vector2i) -> float:
	calls += 1
	if test_estimate and from_id == Vector2i(-1, 0):
		targets += 1
		return test_cost
	return _distance(from_id, end_id)

func _compute_cost(from_id: Vector2i, to_id: Vector2i) -> float:
	calls += 1
	var edge := Vector2i(-2, -1) if alternate else Vector2i(-1, 0)
	if not test_estimate and from_id == Vector2i(-2, 0) and to_id == edge:
		targets += 1
		return test_cost
	return _distance(from_id, to_id)
