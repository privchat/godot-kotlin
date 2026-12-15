@tool
extends EditorPlugin

const CALLER := "res://scripts/debug_store.kt"
const PREFIX := "package test.project\nimport proof.tryreceiver.*\nimport proof.tryreceiver.fallbackTarget as pickFallback\n"
const NARROW := "ZTryNarrowAim.kt"
const BROAD := "ATryBroadAim.kt"
const PREFERRED := "fun PreferredTarget.aimPoint(value: Int)"
const FALLBACK := "fun FallbackBase.aimPoint(value: Int)"
const LABEL := "aimPoint"

func _enter_tree() -> void:
	run.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func look(code: CodeEdit, source: String, expected_file: String, expected_line: String) -> Dictionary:
	if code.text != source:
		code.text = source
	code.set_caret_line(0)
	var row := source.left(source.find(LABEL)).count("\n")
	code.symbol_lookup.emit(LABEL, row, code.get_line(row).find(LABEL) + 1)
	var end := Time.get_ticks_msec() + 31000
	var arrived := false
	var found_path := ""
	var found_line := ""
	while Time.get_ticks_msec() < end:
		await get_tree().process_frame
		var dialog := EditorInterface.get_base_control().find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog == null or not dialog.visible:
			continue
		var preview := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
		if preview == null:
			continue
		arrived = true
		found_path = dialog.title
		found_line = preview.get_line(preview.get_caret_line())
		dialog.hide()
		break
	var intact := code.text == source and code.get_caret_line() == 0 and EditorInterface.get_script_editor().get_current_script().resource_path == CALLER
	return {"exact": arrived and found_path.ends_with("/" + expected_file) and found_line.contains(expected_line),
		"refused": not arrived, "intact": intact, "path": found_path, "line": found_line}

func run() -> void:
	await frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	EditorInterface.edit_script(load(CALLER), 1, 0, false)
	await frames(10)
	var current := scripts.get_current_editor()
	var code := current.get_base_editor() as CodeEdit if current != null else null
	if code == null:
		print("WHEN_ELVIS_NAVIGATION_SETUP code_edit_missing=true")
		get_tree().quit(1)
		return
	var original := code.text
	var regular := """fun inspect(holder: PreferredHolder?, failure: LoadingFailure): Int {
    val selected = (holder?.target ?: pickFallback(failure))
    return selected.aimPoint(3)
}
"""
	var subject := """fun inspect(holder: PreferredHolder?, failure: LoadingFailure): Int =
    when (val selected = (holder?.target ?: pickFallback(failure))) {
        else -> selected.aimPoint(3)
    }
"""
	var wide_type := "holder: proof.tryreceiver.FallbackHolder?"
	var cases := [
		["inherited", PREFIX + regular.replace("PreferredHolder?", "SpecificHolder?"), NARROW, PREFERRED],
		["inherited_wide", PREFIX + regular.replace("PreferredHolder?", "WideHolder?"), BROAD, FALLBACK],
		["inherited_when", PREFIX + subject.replace("PreferredHolder?", "SpecificHolder?"), NARROW, PREFERRED],
		["inherited_qualified", PREFIX + subject.replace("PreferredHolder?", "proof.tryreceiver.WideHolder?"), BROAD, FALLBACK],
		["body", PREFIX + regular, NARROW, PREFERRED],
		["qualified_body", PREFIX + regular.replace("holder: PreferredHolder?", wide_type), BROAD, FALLBACK],
		["declared_when", PREFIX + subject, NARROW, PREFERRED],
		["qualified_wide", PREFIX + subject.replace("holder: PreferredHolder?", wide_type), BROAD, FALLBACK],
	]
	var exact := 0
	var preserved := true
	for item in cases:
		var result := await look(code, item[1], item[2], item[3])
		print("WHEN_ELVIS_NAVIGATION_CASE case=", item[0], " exact=", result.exact,
			" refused=", result.refused, " preserved=", result.intact, " target=", result.path,
			" line=", result.line.c_escape())
		exact += int(result.exact)
		preserved = preserved and result.intact and CALLER in scripts.get_unsaved_files()
	# Change only the second tab between identical lookups. A disk read or stale
	# cache would select the narrow overload for both requests.
	const DEP := "res://scripts/chain_middle.kt"
	EditorInterface.edit_script(load(DEP), 1, 0, false)
	await frames(10)
	var dependency := scripts.get_current_editor().get_base_editor() as CodeEdit
	if dependency == null or dependency == code or scripts.get_current_script().resource_path != DEP:
		print("WHEN_ELVIS_NAVIGATION_SETUP dependency_missing=true")
		get_tree().quit(1)
		return
	var disk := dependency.text
	var same_caller := PREFIX + subject.replace("PreferredHolder?", "SpecificHolder?")
	EditorInterface.edit_script(load(CALLER), 1, 0, false)
	await frames(8)
	code.text = same_caller
	code.set_caret_line(0)
	var revision := code.get_version()
	for wide in [true, false]:
		var changed := "\n\n" + (disk.replace("PreferredTarget", "FallbackBase") if wide else disk)
		dependency.text = changed
		if wide:
			# Supersede an unresolved wide lookup without touching the caller.
			var row := same_caller.left(same_caller.find(LABEL)).count("\n")
			code.symbol_lookup.emit(LABEL, row, code.get_line(row).find(LABEL) + 1)
			dependency.text = "\n" + disk
			var latest := await look(code, same_caller, NARROW, PREFERRED)
			var stable: bool = latest.intact and code.get_version() == revision and dependency.text == "\n" + disk
			print("WHEN_ELVIS_NAVIGATION_CASE case=superseded exact=", latest.exact,
				" refused=", latest.refused, " preserved=", stable, " target=", latest.path, " line=", latest.line.c_escape())
			exact += int(latest.exact)
			preserved = preserved and stable
			dependency.text = changed
		var result := await look(code, same_caller, BROAD if wide else NARROW, FALLBACK if wide else PREFERRED)
		var intact: bool = result.intact and code.get_version() == revision and dependency.text == changed and DEP in scripts.get_unsaved_files() and CALLER in scripts.get_unsaved_files()
		print("WHEN_ELVIS_NAVIGATION_CASE case=dirty_", "wide" if wide else "narrow", " exact=", result.exact,
			" refused=", result.refused, " preserved=", intact, " target=", result.path, " line=", result.line.c_escape())
		exact += int(result.exact)
		preserved = preserved and intact
	dependency.text = disk
	dependency.tag_saved_version()
	preserved = scripts.close_file(DEP) == OK and preserved
	await frames(5)
	var over_budget := DirAccess.get_files_at("res://scripts").size() > 768
	var omitted_refused := false
	if over_budget:
		omitted_refused = await refuse_omitted_factory(code, PREFIX + subject)
	code.text = original
	code.tag_saved_version()
	var closed := scripts.close_file(CALLER) == OK
	await frames(4)
	var passed := exact == cases.size() + 3 and (not over_budget or omitted_refused) and preserved and closed and DisplayServer.get_name() == "headless"
	print("WHEN_ELVIS_NAVIGATION_RESULT exact=", exact, " fallback_refused=", omitted_refused,
		" over_budget=", over_budget, " buffers_preserved=", preserved, " closed=", closed, " failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)


func refuse_omitted_factory(code: CodeEdit, source: String) -> bool:
	var path := "res://scripts/ZTryNarrowFallback.kt"
	var original := FileAccess.get_file_as_string(path)
	var oversized := FileAccess.open(path, FileAccess.WRITE)
	if oversized == null or original.is_empty():
		return false
	# Keep the exact overload present, but outside the bounded per-file source budget.
	oversized.store_string("// " + "x".repeat(16384) + "\n" + original)
	oversized.close()
	var result := await look(code, source, NARROW, PREFERRED)
	var restore := FileAccess.open(path, FileAccess.WRITE)
	if restore == null:
		return false
	restore.store_string(original)
	restore.close()
	print("WHEN_ELVIS_NAVIGATION_OMITTED refused=", result.refused, " preserved=", result.intact)
	return result.refused and result.intact and FileAccess.get_file_as_string(path) == original
