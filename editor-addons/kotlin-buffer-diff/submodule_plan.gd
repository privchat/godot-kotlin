@tool
extends RefCounted

const METADATA_SECTION := "godot_kotlin_vcs"
const METADATA_KEY := "local_submodule_plan"
const STORAGE_SCHEMA := "godot-kotlin-submodule-plan-v1"
const MAX_STORED_BYTES := 262144
const MAX_STORED_REPOSITORIES := 128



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


static func store(settings: EditorSettings, plan: Dictionary) -> void:
	if not _can_use_project_metadata():
		return
	var payload := ""
	if _valid_stored_plan(plan):
		var encoded := JSON.stringify({"schema": STORAGE_SCHEMA, "plan": plan})
		if encoded.to_utf8_buffer().size() <= MAX_STORED_BYTES:
			payload = encoded
	settings.set_project_metadata(METADATA_SECTION, METADATA_KEY, payload)


static func restore(settings: EditorSettings) -> Dictionary:
	if not _can_use_project_metadata():
		return {}
	var payload: Variant = settings.get_project_metadata(METADATA_SECTION, METADATA_KEY, "")
	if not payload is String or payload.is_empty() or payload.length() > MAX_STORED_BYTES \
			or payload.to_utf8_buffer().size() > MAX_STORED_BYTES:
		return {}
	var json := JSON.new()
	if json.parse(payload) != OK or not _has_fields(json.data, ["schema", "plan"]) \
			or json.data["schema"] != STORAGE_SCHEMA or JSON.stringify(json.data) != payload:
		return {}
	var plan: Variant = json.data["plan"]
	return plan if _valid_stored_plan(plan) else {}


static func _can_use_project_metadata() -> bool:
	if ProjectSettings.get_setting("application/config/use_hidden_project_data_directory", true) != true:
		return false
	var directory := DirAccess.open("res://")
	return directory != null and not directory.is_link(".godot") \
		and not directory.is_link(".godot/editor") and not directory.is_link(".godot/editor/project_metadata.cfg")


static func _has_fields(value: Variant, keys: Array) -> bool:
	return value is Dictionary and value.size() == keys.size() and value.has_all(keys)


static func _relative_path(value: Variant) -> bool:
	if not value is String or value.is_empty() or value.length() > 1024 or "\\" in value:
		return false
	for part: String in value.split("/"):
		if part in ["", ".", ".."]:
			return false
		for index in part.length():
			var character := part.unicode_at(index)
			if character < 32 or character == 127:
				return false
	return true


static func _project_path(value: Variant, root: String) -> bool:
	return value is String and (value == root or (value.begins_with(root + "/") \
		and _relative_path(value.trim_prefix(root + "/"))))


static func _hex_digest(value: Variant, length: int) -> bool:
	if not value is String or value.length() != length:
		return false
	for character in value:
		if character not in "0123456789abcdef":
			return false
	return true


static func _commit(value: Variant) -> bool:
	return _hex_digest(value, 40) or _hex_digest(value, 64)


static func _identity(value: Variant) -> bool:
	if not value is String or value.length() > 42:
		return false
	var parts: PackedStringArray = value.split(":")
	if parts.size() != 2:
		return false
	var device := parts[0].trim_prefix("-")
	for number in [device, parts[1]]:
		if number.is_empty():
			return false
		for character in number:
			if character not in "0123456789":
				return false
	return true


static func _administration_path(value: Variant, root: String) -> bool:
	if not _project_path(value, root) or value == root:
		return false
	var components: PackedStringArray = value.trim_prefix(root + "/").split("/")
	var marker := components.find(".git")
	return marker >= 0 and (marker == components.size() - 1 or components[marker + 1] == "modules")


static func _valid_repository(value: Variant, root: String) -> bool:
	if not _has_fields(value, ["checkout", "administration", "checkout_identity", "administration_identity", "commit", "metadata"]):
		return false
	var metadata: Variant = value["metadata"]
	return _project_path(value["checkout"], root) and _administration_path(value["administration"], root) \
		and _identity(value["checkout_identity"]) \
		and _identity(value["administration_identity"]) and _commit(value["commit"]) \
		and _has_fields(metadata, ["HEAD", "index", "config"]) and _hex_digest(metadata["HEAD"], 64) \
		and _hex_digest(metadata["index"], 64) and _hex_digest(metadata["config"], 64)


static func _valid_stored_plan(plan: Variant) -> bool:
	if not _has_fields(plan, ["ok", "root", "entries", "repositories"]) or not plan["ok"] is bool or not plan["ok"]:
		return false
	var root := ProjectSettings.globalize_path("res://").trim_suffix("/")
	var repositories: Variant = plan["repositories"]
	var entries: Variant = plan["entries"]
	if not repositories is Array or repositories.is_empty() or repositories.size() > MAX_STORED_REPOSITORIES \
			or not entries is Array or entries.is_empty() or entries.size() > 16:
		return false

	var by_checkout := {}
	var admin_paths := {}
	for repository in repositories:
		if not _valid_repository(repository, root):
			return false
		var checkout: String = repository["checkout"]
		var administration: String = repository["administration"]
		if by_checkout.has(checkout) or admin_paths.has(administration):
			return false
		by_checkout[checkout] = repository
		admin_paths[administration] = true
	var root_entry: Variant = by_checkout.get(root)
	if root_entry == null or plan["root"] != root_entry or root_entry["administration"] != root + "/.git":
		return false

	var selected := {}
	for row in entries:
		if not _has_fields(row, ["path", "current", "target", "checked_out", "checkout", "parent"]) \
				or not _relative_path(row["path"]) or selected.has(row["path"]) or not _commit(row["current"]) \
				or not _commit(row["target"]) or not row["checked_out"] is bool or row["checked_out"] != (row["current"] == row["target"]):
			return false
		var path: String = row["path"]
		var components := path.split("/")
		if ".git" in components or components.size() > 33 or row["current"].length() != row["target"].length():
			return false
		for earlier: String in selected:
			if earlier.begins_with(path + "/") or path.begins_with(earlier + "/"):
				return false
		var checkout := root + "/" + path
		var leaf: Variant = by_checkout.get(checkout)
		var parent: Variant = row["parent"]
		if leaf == null or row["checkout"] != leaf or row["current"] != leaf["commit"] \
				or not _valid_repository(parent, root) or parent != by_checkout.get(parent["checkout"]) \
				or not checkout.begins_with(parent["checkout"] + "/"):
			return false
		selected[path] = true
	return true
