extends AStar3D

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

func _distance(from_id: int, to_id: int) -> float:
	return get_point_position(from_id).distance_to(get_point_position(to_id))

func _estimate_cost(from_id: int, end_id: int) -> float:
	calls += 1
	if test_estimate and from_id == 1099511627777:
		targets += 1
		return test_cost
	return _distance(from_id, end_id)

func _compute_cost(from_id: int, to_id: int) -> float:
	calls += 1
	var edge := 1099511627778 if alternate else 1099511627777
	if not test_estimate and from_id == 1099511627776 and to_id == edge:
		targets += 1
		return test_cost
	return _distance(from_id, to_id)
