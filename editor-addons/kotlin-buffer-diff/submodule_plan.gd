@tool
extends RefCounted


# Compare two plans returned by the native inspection. A verified detached target
# is an observed checkout position. It does not establish who made the change.
static func compare(before: Dictionary, current: Dictionary) -> Dictionary:
	var changed := {"status": "changed"}
	if not before.get("ok", false) or not current.get("ok", false) or before["root"] != current["root"]:
		return changed
	var old_rows: Array = before["entries"]
	var new_rows: Array = current["entries"]
	var old_repositories: Array = before["repositories"]
	var new_repositories: Array = current["repositories"]
	if old_rows.size() != new_rows.size() or old_repositories.size() != new_repositories.size():
		return changed

	var advanced: Dictionary = {}
	var pending_count := 0
	var pending_seen := false
	var out_of_order := false
	for index in old_rows.size():
		var old_row: Dictionary = old_rows[index]
		var new_row: Dictionary = new_rows[index]
		if old_row["path"] != new_row["path"] or old_row["target"] != new_row["target"] or old_row["parent"] != new_row["parent"]:
			return changed
		if old_row["checked_out"]:
			if old_row != new_row:
				return changed
			continue
		pending_count += 1
		if old_row == new_row:
			pending_seen = true
			continue
		if not new_row["checked_out"] or not _matches_detached_destination(old_row, new_row):
			return changed
		advanced[old_row["checkout"]["checkout"]] = new_row["checkout"]
		out_of_order = out_of_order or pending_seen

	for index in old_repositories.size():
		var old_repository: Dictionary = old_repositories[index]
		var expected: Dictionary = advanced.get(old_repository["checkout"], old_repository)
		if new_repositories[index] != expected:
			return changed
	if out_of_order:
		return {"status": "out-of-order"}
	return {"status": "ordered", "advanced": advanced.size(), "pending_at_inspection": pending_count}


static func _matches_detached_destination(old_row: Dictionary, new_row: Dictionary) -> bool:
	var old: Dictionary = old_row["checkout"]
	var current: Dictionary = new_row["checkout"]
	var target: String = old_row["target"]
	return new_row["current"] == target and current["commit"] == target \
		and current["checkout"] == old["checkout"] and current["administration"] == old["administration"] \
		and current["checkout_identity"] == old["checkout_identity"] \
		and current["administration_identity"] == old["administration_identity"] \
		and current["metadata"]["config"] == old["metadata"]["config"] \
		and current["metadata"]["HEAD"] == (target + "\n").sha256_text()
