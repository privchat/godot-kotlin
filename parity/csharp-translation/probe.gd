@tool
extends EditorPlugin

const SOURCE := "res://i18n/strings.ktr"
const DEFAULT_SOURCES := [SOURCE, "res://i18n/source.gd"]
const COLLECTOR := "res://scripts/MixerPostProcessGc.cs"

var failures := 0
var callback_log := ""

func _enter_tree() -> void:
	_run.call_deferred()

func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func _check(ok: bool, detail: String) -> void:
	if not ok:
		failures += 1
		print("CSHARP_TRANSLATION_FAIL ", detail)

func _log() -> String:
	return FileAccess.get_file_as_string(callback_log) if FileAccess.file_exists(callback_log) else ""

func _localization_controls() -> Dictionary:
	var found := {}
	for editor in get_tree().root.find_children("*", "LocalizationEditor", true, false):
		for button in editor.find_children("*", "Button", true, false):
			if button.text == "Generate":
				found["button"] = button
		for dialog in editor.find_children("*", "EditorFileDialog", true, false):
			if dialog.file_mode == EditorFileDialog.FILE_MODE_SAVE_FILE and "*.pot" in Array(dialog.filters).map(func(filter): return filter.split(";")[0].strip_edges()):
				found["dialog"] = dialog
	return found

func _messages(pot: String) -> Array[String]:
	var ids: Array[String] = []
	for line in pot.split("\n"):
		if line.begins_with('msgid "') and line != 'msgid ""':
			ids.append(line.trim_prefix('msgid "').trim_suffix('"'))
	ids.sort()
	return ids

func _collect_parser(witness: WeakRef) -> bool:
	await _frames(6)
	if witness.get_ref() != null and ResourceLoader.exists(COLLECTOR):
		var collector: RefCounted = load(COLLECTOR).new()
		collector.call("collect_wrappers")
		await _frames(6)
	return witness.get_ref() == null

func _run() -> void:
	callback_log = OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
	await _frames(20)
	var parts := _localization_controls()
	if not parts.has_all(["button", "dialog"]):
		_check(false, "Localization Generate entry point not found")
		get_tree().quit(1)
		return
	var dialog: EditorFileDialog = parts["dialog"]
	var generate: Button = parts["button"]
	var cases := [
		["on0", "hello-kotlin|menu|hello-kotlins|greeting\nbye-kotlin|||plain entry\n", true,
			DEFAULT_SOURCES, ["BYE-KOTLIN", "from-customize", "from-gdscript", "hello-kotlin"], 2, 3],
		["off", "hello-kotlin|||\n", false, DEFAULT_SOURCES, ["from-gdscript"], 0, 0],
		["on1", "hello-kotlin|menu|hello-kotlins|greeting\nbye-kotlin|||plain entry\n", true,
			DEFAULT_SOURCES, ["BYE-KOTLIN", "from-customize", "from-gdscript", "hello-kotlin"], 2, 3],
		["empty", "", true, PackedStringArray([SOURCE]), ["from-customize"], 0, 0],
		["drop", "drop-all|||\n", true, PackedStringArray([SOURCE]), [], 1, 1],
	]
	for entry in cases:
		var step: String = entry[0]
		var file := FileAccess.open(SOURCE, FileAccess.WRITE)
		if file == null:
			_check(false, "could not write translation source")
			break
		file.store_string(entry[1])
		file.close()
		ProjectSettings.set_setting("internationalization/locale/translations_pot_files", PackedStringArray(entry[3]))
		var parser: EditorTranslationParserPlugin
		var weak: WeakRef
		if entry[2]:
			parser = EditorTranslationParserPlugin.new()
			parser.set_script(load("@SCRIPT@"))
			weak = weakref(parser)
			add_translation_parser_plugin(parser)
			await _frames(5)
		if step == "on0":
			var extensions: Variant = parser.call("_get_recognized_extensions")
			var packed: bool = typeof(extensions) == TYPE_PACKED_STRING_ARRAY and extensions == PackedStringArray(["ktr"])
			var kotlin := "@SCRIPT@".ends_with(".kt")
			var reflected := not kotlin
			if kotlin:
				for method in parser.get_script().get_script_method_list():
					if method.get("name") == &"_get_recognized_extensions":
						reflected = method.get("return", {}).get("type") == TYPE_PACKED_STRING_ARRAY
				print("KOTLIN_TRANSLATION_EXTENSIONS_METADATA packed=", reflected)
			print("CSHARP_TRANSLATION extensions_packed=", packed)
			_check(packed and reflected, "translation parser extension list must have the native packed type")
		var mark := _log().length()
		var pot_path := "res://i18n/template_%s.pot" % step
		generate.pressed.emit()
		await _frames(3)
		var shown := dialog.visible
		dialog.current_path = pot_path
		dialog.get_ok_button().pressed.emit()
		for frame in 100:
			if FileAccess.file_exists(pot_path) or step == "drop":
				break
			await get_tree().process_frame
		await _frames(3)
		if dialog.visible:
			dialog.hide()
		var activity := _log().substr(mark).split("\n", false)
		var callbacks := activity.is_empty()
		if entry[2]:
			var semantic := Array(activity).filter(func(event): return not event.begins_with("tr:extensions"))
			var expected := ["tr:parse:%s entries=%d" % [SOURCE, entry[5]], "tr:customize given=%d" % entry[6]]
			if step == "drop":
				expected.append("tr:customize dropped all")
			callbacks = semantic == expected
		var written := FileAccess.file_exists(pot_path)
		var pot := FileAccess.get_file_as_string(pot_path) if written else ""
		var messages_ok: bool = _messages(pot) == entry[4]
		if step in ["on0", "on1"]:
			messages_ok = messages_ok and pot.contains('#. TRANSLATORS: greeting\n#: i18n/strings.ktr\nmsgctxt "menu"\nmsgid "hello-kotlin"\nmsgid_plural "hello-kotlins"')
			messages_ok = messages_ok and pot.contains('#. TRANSLATORS: plain entry\n#: i18n/strings.ktr\nmsgid "BYE-KOTLIN"')
		if step in ["on0", "on1", "empty"]:
			messages_ok = messages_ok and pot.contains('#. TRANSLATORS: added by _customize_strings\nmsgid "from-customize"')
		var cleaned := true
		if parser != null:
			remove_translation_parser_plugin(parser)
			parser = null
			cleaned = await _collect_parser(weak)
		_check(shown and written == (step != "drop") and messages_ok and callbacks and cleaned, step + " POT or parser lifetime mismatch " + str(activity))
		print("CSHARP_TRANSLATION case=", step, " dialog=", shown, " written=", written,
			" messages=", messages_ok, " callbacks=", callbacks, " cleaned=", cleaned)
	print("CSHARP_TRANSLATION_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
