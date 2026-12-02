extends SceneTree

var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var control := CodeEdit.new()
	root.add_child(control)
	control.code_completion_enabled = true
	control.add_string_delimiter("\"", "\"", true)
	var request_signal := control.has_signal("code_completion_requested")
	var confirmed_signal := control.has_signal("code_completion_confirmed")
	var confirm_request_signal := control.has_signal("code_completion_confirm_requested")
	failures += int(not request_signal or confirmed_signal or confirm_request_signal)
	print("CODEEDIT_PUBLIC_SIGNALS requested=", request_signal,
		" confirmed=", confirmed_signal, " confirm_requested=", confirm_request_signal)
	for row in [
		["word_merge", "searWrong", 4, "searchItem", false, "searchItemWrong"],
		["word_replace", "searWrong", 4, "searchItem", true, "searchItem"],
		["unclosed_merge", "\"sear More-Wrong", 5, "\"searchItem\"", false, "\"searchItem\" More-Wrong"],
		["unclosed_replace", "\"sear More-Wrong", 5, "\"searchItem\"", true, "\"searchItem\""],
		["closed_replace", "\"sear More-Wrong\"", 5, "\"searchItem\"", true, "\"searchItem\""],
	]:
		control.text = row[1]
		control.set_caret_column(row[2])
		control.add_code_completion_option(CodeEdit.KIND_PLAIN_TEXT, row[3], row[3],
			Color.WHITE, null, {"replacement_range": Vector2i(0, row[2])})
		control.update_code_completion_options(true)
		var options := control.get_code_completion_options()
		var option_keys: Array = options[0].keys() if not options.is_empty() else []
		control.confirm_code_completion(row[4])
		var edited := control.text
		control.undo()
		var undo_exact: bool = control.text == row[1]
		var matched: bool = edited == row[5]
		failures += int(options.size() != 1 or not undo_exact or not matched or option_keys.has("replacement_range"))
		print("CODEEDIT_PUBLIC_RANGE case=", row[0], " options=", options.size(),
			" edited=", JSON.stringify(edited), " native_expected=", matched, " undo_exact=", undo_exact,
			" requested_end=", row[2], " preserved_sample_tail=", edited.ends_with(" More-Wrong"),
			" option_keys=", option_keys)
	control.text = "searWrong\nsearOther"
	control.set_caret_line(0)
	control.set_caret_column(4)
	control.add_caret(1, 4)
	control.add_code_completion_option(CodeEdit.KIND_PLAIN_TEXT, "searchItem", "searchItem")
	control.update_code_completion_options(true)
	control.confirm_code_completion(false)
	var multi_result := control.text
	control.undo()
	failures += int(multi_result != "searchItemWrong\nsearchItemOther" or control.get_caret_count() != 2
		or control.text != "searWrong\nsearOther")
	print("CODEEDIT_PUBLIC_MULTI text=", JSON.stringify(multi_result), " caret_count=", control.get_caret_count(),
		" undo_exact=", control.text == "searWrong\nsearOther")
	control.queue_free()
	await process_frame
	print("CODEEDIT_PUBLIC_RANGE_RESULT failures=", failures)
	quit(failures)
