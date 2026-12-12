extends SceneTree

const SOURCE := "nameOLD + other"
const PREFIX := "name"

func _initialize() -> void:
	run.call_deferred()

func submit(code: CodeEdit, start: int, end: int) -> void:
	code.add_code_completion_option(CodeEdit.KIND_VARIABLE, "nameNew", "nameNew")
	code.call("set_code_completion_option_edit_range", 0, start, end)
	code.update_code_completion_options(true)

func prime(code: CodeEdit, source := SOURCE, column := PREFIX.length()) -> void:
	code.cancel_code_completion()
	code.text = source
	code.set_caret_line(0)
	code.set_caret_column(column)

func run() -> void:
	var code := CodeEdit.new()
	root.add_child(code)
	code.code_completion_enabled = true
	var supported := code.has_method("supports_single_line_completion_edits")
	if not supported:
		print("CODEEDIT_COMPLETION_RANGE unavailable=true")
		quit(0)
		return

	var failures := 0
	for replace in [false, true]:
		prime(code)
		submit(code, 0, 7)
		var offered := code.get_code_completion_options().size() == 1
		code.confirm_code_completion(replace)
		var applied := code.text == "nameNew + other"
		code.undo()
		var undone := code.text == SOURCE
		print("CODEEDIT_COMPLETION_RANGE replace=", replace, " offered=", offered, " applied=", applied, " undone=", undone)
		failures += int(not (offered and applied and undone))

	prime(code)
	submit(code, 0, SOURCE.length() + 10)
	code.confirm_code_completion(false)
	var bounds := code.text == SOURCE

	prime(code, SOURCE + "\n" + SOURCE)
	code.add_caret(1, PREFIX.length())
	submit(code, 0, 7)
	code.confirm_code_completion(false)
	var multiple := code.text == SOURCE + "\n" + SOURCE

	prime(code, SOURCE + "\nkeep")
	submit(code, 0, 7)
	code.set_line(1, "changed")
	code.confirm_code_completion(false)
	var stale := code.text == SOURCE + "\nchanged"

	prime(code)
	submit(code, 0, 7)
	code.set_caret_column(PREFIX.length() - 1)
	code.confirm_code_completion(false)
	var moved := code.text == SOURCE
	print("CODEEDIT_COMPLETION_RANGE bounds=", bounds, " multiple=", multiple, " stale=", stale, " moved=", moved)
	failures += int(not (bounds and multiple and stale and moved))
	if "--expect-string-ranges" in OS.get_cmdline_user_args():
		var string_source := "\"greet $nameOLD + other"
		code.add_string_delimiter("\"", "\"", true)
		for replace in [false, true]:
			var start := string_source.find("nameOLD")
			prime(code, string_source, start + PREFIX.length())
			submit(code, start, start + "nameOLD".length())
			var offered := code.get_code_completion_options().size() == 1
			code.confirm_code_completion(replace)
			var exact := code.text == string_source.replace("nameOLD", "nameNew")
			code.undo()
			var undone := code.text == string_source
			print("CODEEDIT_COMPLETION_STRING replace=", replace, " offered=", offered, " exact=", exact, " undone=", undone)
			failures += int(not (offered and exact and undone))
	code.queue_free()
	await process_frame
	print("CODEEDIT_COMPLETION_RANGE_RESULT failures=", failures)
	quit(failures)
