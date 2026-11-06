@tool
extends VBoxContainer

# P3-3 — the editor's one-click Kotlin build.
#
# "Build" runs the project's staged build (`dev.py build-staged`: link, then publish library + symbols + `.kt` set as
# one rename, so this editor keeps the image it mapped and the next process gets the new one). It runs on a thread,
# because a link takes a minute and the editor must stay responsive. The output is parsed for the two error shapes
# the build produces — the Kotlin compiler's `e: file:///…/x.kt:LINE:COL message` and the script-table generator's
# `x.kt:LINE: message` — into a list; activating an entry opens that file at that line:
#   in the developer's own editor (`godot_kotlin/editor/external_command`, an argv with `{file}`, `{line}`, `{col}`
#   placeholders, e.g. ["code", "-g", "{file}:{line}:{col}"]; with none set the OS opens the file), on the *build
#   input* — the Kotlin language overrides the external editor the way C# does, so Godot's text editor never edits
#   the project copy, which is a deployment artefact (and stale after a failed build).
# After a successful build a game the editor is running is restarted — a new process, which is the only safe way
# for a *running game* to pick up a new library. The editor itself can reload the library in place (P5-16): the
# deploy publishes it under a new real file behind the same path, and EditorNode runs
# `GDExtensionManager::reload_extensions()` — the engine's own reload, which only acts on a changed library — when the
# editor window regains focus. "Reload in Editor" sends that same notification now. It is a button, not automatic,
# because the engine ends a reload by reloading every script, which cancels any suspended GDScript function (an
# `await` in a tool script or plugin), exactly as a C++ extension's hot reload does.

signal build_finished(ok: bool, errors: Array)

const COMMAND_SETTING := "godot_kotlin/build/command"
const SOURCE_SETTING := "godot_kotlin/build/source_dir"
const EXTERNAL_SETTING := "godot_kotlin/editor/external_command"

var build_button: Button
var restart_button: Button
var reload_button: Button
var status: Label
var items: ItemList
var errors: Array = []
var building := false
var last_ok := false
var last_output := ""
var rerun_count := 0
var opened: Array = []
var _thread: Thread = null

func _init() -> void:
	name = "Kotlin Build"
	custom_minimum_size = Vector2(0, 160)
	var row := HBoxContainer.new()
	add_child(row)
	build_button = Button.new()
	build_button.text = "Build Kotlin"
	build_button.pressed.connect(build)
	row.add_child(build_button)
	restart_button = Button.new()
	restart_button.text = "Restart Editor"
	restart_button.tooltip_text = "Restart the editor on the new library: saves open scenes, then a new editor process opens them."
	restart_button.disabled = true
	restart_button.pressed.connect(func():
		if Engine.has_meta("godot_kotlin_plugin"):
			Engine.get_meta("godot_kotlin_plugin").restart_editor_after_build())
	row.add_child(restart_button)
	reload_button = Button.new()
	reload_button.text = "Reload in Editor"
	reload_button.tooltip_text = "Reload the new library in this editor: @Tool instances move to the new code with their exported values (the same reload focusing the editor window runs)."
	reload_button.disabled = true
	reload_button.pressed.connect(reload_in_editor)
	row.add_child(reload_button)
	status = Label.new()
	status.text = "Not built in this session."
	status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(status)
	items = ItemList.new()
	items.size_flags_vertical = Control.SIZE_EXPAND_FILL
	items.item_activated.connect(open_error)
	add_child(items)

func project_root() -> String:
	return ProjectSettings.globalize_path("res://").path_join("..").simplify_path()

func source_dir() -> String:
	var configured: String = ProjectSettings.get_setting(SOURCE_SETTING, "")
	if configured != "":
		return ProjectSettings.globalize_path(configured).simplify_path()
	return project_root().path_join("binding/src/scripts/kotlin")

func command() -> PackedStringArray:
	var configured = ProjectSettings.get_setting(COMMAND_SETTING, [])
	if configured is Array and not configured.is_empty():
		# `{project}` is this project's directory, so a game can name its own build script (P5-3).
		var argv := PackedStringArray()
		for part in configured:
			argv.append(str(part).replace("{project}", ProjectSettings.globalize_path("res://").trim_suffix("/")))
		return argv
	return PackedStringArray(["python3", project_root().path_join("dev.py"), "build-staged"])

func build() -> void:
	if building:
		return
	building = true
	build_button.disabled = true
	status.text = "Building…"
	items.clear()
	var argv := command()
	_thread = Thread.new()
	_thread.start(func():
		var output := []
		var code := OS.execute(argv[0], argv.slice(1), output, true)
		call_deferred("_finish", code, "".join(output)))

func _finish(code: int, output: String) -> void:
	if _thread != null:
		_thread.wait_to_finish()
		_thread = null
	building = false
	build_button.disabled = false
	last_output = output
	last_ok = code == 0
	errors = parse_errors(output)
	items.clear()
	for error in errors:
		items.add_item("%s:%d:%d  %s" % [error["file"], error["line"], error["col"], error["message"]])
	if last_ok:
		status.text = "Build succeeded — deployed. Games restart on it; the editor reloads it on focus or with Reload in Editor."
		restart_button.disabled = false
		reload_button.disabled = false
		_rerun_game()
	else:
		status.text = "Build failed (exit %d), %d error(s); the previous build stays deployed." % [code, errors.size()]
	print("GODOT_KOTLIN_BUILD ok=", last_ok, " exit=", code, " errors=", errors.size())
	build_finished.emit(last_ok, errors)

# What the OS sends when the editor window regains focus; EditorNode answers it with
# GDExtensionManager::reload_extensions(), which reloads the library only if it changed.
func reload_in_editor() -> void:
	reload_button.disabled = true
	status.text = "Reloading the Kotlin library in the editor…"
	get_tree().root.propagate_notification(NOTIFICATION_APPLICATION_FOCUS_IN)

func parse_errors(output: String) -> Array:
	var found := []
	var compiler := RegEx.create_from_string("^e: (?:file://)?(?<path>/[^:]+\\.kt):(?<line>\\d+):(?<col>\\d+) (?<msg>.*)$")
	var generator := RegEx.create_from_string("^\\s+(?<file>[A-Za-z0-9_./-]+\\.kt):(?<line>\\d+): (?<msg>.*)$")
	var seen := {}
	for raw in output.split("\n"):
		var line := raw.strip_edges(false, true)
		var found_match := compiler.search(line)
		var entry := {}
		if found_match != null:
			# kotlinc compiles the generator's rewritten copy (build/generated/godotScriptSources), which only ever
			# inserts on the same line, so the author's file has the same line numbers: point at that file.
			var path := found_match.get_string("path")
			var authored := source_dir().path_join(path.get_file())
			if FileAccess.file_exists(authored):
				path = authored
			entry = {"file": path.get_file(), "source": path, "line": int(found_match.get_string("line")),
				"col": int(found_match.get_string("col")), "message": found_match.get_string("msg")}
		else:
			found_match = generator.search(line)
			if found_match != null:
				var file := found_match.get_string("file").get_file()
				entry = {"file": file, "source": source_dir().path_join(file), "line": int(found_match.get_string("line")),
					"col": 1, "message": found_match.get_string("msg")}
		if not entry.is_empty():
			var key := "%s:%d:%s" % [entry["file"], entry["line"], entry["message"]]
			if not seen.has(key):
				seen[key] = true
				found.append(entry)
	return found

func open_error(index: int) -> void:
	if index < 0 or index >= errors.size():
		return
	var error: Dictionary = errors[index]
	open_location(error["source"], int(error["line"]), int(error["col"]))

# Opens [source] (an absolute build-input path) at [line]. When the project holds a copy of the file the request goes
# through the editor's own `edit_script`, which hands it to the Kotlin language's `open_in_external_editor` (the same
# route a double-click in the FileSystem dock or a debugger jump takes); a file the project does not hold yet (a new
# file whose first build failed) goes straight to the external command. Either way the build input is what opens.
func open_location(source: String, line: int, col: int = 1) -> String:
	var project_copy := "res://scripts/".path_join(source.get_file())
	var how := ""
	if ResourceLoader.exists(project_copy):
		EditorInterface.edit_script(load(project_copy), line, col)
		how = "language"
	else:
		var configured = ProjectSettings.get_setting(EXTERNAL_SETTING, [])
		var argv := PackedStringArray()
		if configured is Array:
			for part in configured:
				argv.append(str(part).replace("{file}", source).replace("{line}", str(line)).replace("{col}", str(col)))
		# P5-138 — an automated run records the open instead of launching anything; with no command configured the
		# system is never asked to open a `.kt` (macOS answers with a modal dialog), a non-modal warning says why.
		var test_opener := OS.get_environment("GODOT_KOTLIN_TEST_OPENER")
		if test_opener != "":
			var log := FileAccess.open(test_opener, FileAccess.READ_WRITE if FileAccess.file_exists(test_opener) else FileAccess.WRITE)
			if log != null:
				log.seek_end()
				log.store_line("%s:%d:%d" % [source, line, col])
				log.close()
			how = "test-opener"
		elif not argv.is_empty():
			if _executable(argv[0]) and OS.create_process(argv[0], argv.slice(1)) > 0:
				how = "external"
			else:
				push_warning("The Kotlin external editor command could not be started: %s (%s). %s:%d was not opened." % [argv[0], EXTERNAL_SETTING, source, line])
				how = "external-failed"
		else:
			push_warning("No external editor is configured for Kotlin scripts, so %s:%d was not opened. Set the project setting %s to an argv with {file}/{line}/{col}." % [source, line, EXTERNAL_SETTING])
			how = "notice"
	opened.append({"source": source, "line": line, "col": col, "how": how})
	print("GODOT_KOTLIN_OPEN how=", how, " file=", source.get_file(), " line=", line)
	return how

## P5-138 — `create_process` forks before it execs, so a missing binary still answers a pid: resolve it first.
func _executable(command: String) -> bool:
	if command.contains("/"):
		return FileAccess.file_exists(command)
	for dir in OS.get_environment("PATH").split(":"):
		if dir != "" and FileAccess.file_exists(dir.path_join(command)):
			return true
	return false

func _rerun_game() -> void:
	if not EditorInterface.is_playing_scene():
		return
	var scene := EditorInterface.get_playing_scene()
	EditorInterface.stop_playing_scene()
	# A play request made while the previous process is still being stopped is dropped (measured in P3-4: the
	# "restarted" game never reached _ready), so wait for the stop to land, then for the new run to start.
	for i in 600:
		if not EditorInterface.is_playing_scene():
			break
		await get_tree().process_frame
	await get_tree().process_frame
	if scene != "":
		EditorInterface.play_custom_scene(scene)
	else:
		EditorInterface.play_main_scene()
	for i in 600:
		if EditorInterface.is_playing_scene():
			break
		await get_tree().process_frame
	rerun_count += 1
	print("GODOT_KOTLIN_RERUN scene=", scene, " count=", rerun_count, " playing=", EditorInterface.is_playing_scene())

func _exit_tree() -> void:
	if _thread != null:
		_thread.wait_to_finish()
		_thread = null
