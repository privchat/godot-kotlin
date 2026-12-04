@tool
extends EditorPlugin

const PATH := "res://scripts/kotlin_translation_row_guard.kt"

func _enter_tree() -> void:
	run.call_deferred()

func frames(count: int = 8) -> void:
	for step in range(count):
		await get_tree().process_frame

func find_dialog() -> EditorFileDialog:
	for editor in get_tree().root.find_children("*", "LocalizationEditor", true, false):
		for node in editor.find_children("*", "EditorFileDialog", true, false):
			var dialog := node as EditorFileDialog
			if dialog.file_mode == EditorFileDialog.FILE_MODE_SAVE_FILE and Array(dialog.filters).any(func(filter): return filter.begins_with("*.pot")):
				return dialog
	return null

func run() -> void:
	await frames(20)
	var dialog := find_dialog()
	if dialog == null:
		print("TRANSLATION_ROWS_RESULT no_dialog")
		get_tree().quit(1)
		return
	ProjectSettings.set_setting("internationalization/locale/translations_pot_files", PackedStringArray(["res://i18n/source.gd"]))
	ProjectSettings.set_setting("internationalization/locale/translation_add_builtin_strings_to_pot", false)
	ProjectSettings.set_setting("internationalization/locale/translation_add_project_title_to_translation_template", false)
	var observations := []
	for mode in ["off", "valid", "context-empty", "empty-row", "empty-id", "drop", "recovered"]:
		OS.set_environment("GODOT_KOTLIN_TRANSLATION_ROW_CASE", mode)
		var parser: EditorTranslationParserPlugin
		var witness: WeakRef
		if mode != "off":
			parser = EditorTranslationParserPlugin.new()
			parser.set_script(load(PATH))
			witness = weakref(parser)
			add_translation_parser_plugin(parser)
		var path := "res://i18n/%s.pot" % mode
		dialog.file_selected.emit(path)
		await frames()
		var dispatched: bool = parser.call("dispatched") == true if parser != null else true
		if parser != null:
			remove_translation_parser_plugin(parser)
			parser = null
		await frames()
		var released := witness == null or witness.get_ref() == null
		var pot := FileAccess.get_file_as_string(path) if FileAccess.file_exists(path) else ""
		var extra := pot.contains('msgctxt "menu"\nmsgid "added-message"\nmsgid_plural "added-messages"')
		var contextual := pot.contains('msgctxt "intentional context"\nmsgid ""')
		var headers := pot.split("\n").count('msgid ""') - int(contextual)
		observations.append([headers, pot.contains('msgid "author-message"'),
			extra, pot.contains('msgid "partial-change"'), contextual, dispatched, released])
	var expected := [
		[1,true,false,false,false,true,true],
		[1,true,true,false,false,true,true],
		[1,true,false,false,true,true,true],
		[1,true,false,false,false,true,true],
		[1,true,false,false,false,true,true],
		[0,false,false,false,false,true,true],
		[1,true,true,false,false,true,true],
	]
	var headless := DisplayServer.get_name() == "headless"
	print("TRANSLATION_ROWS headless=", headless, " observations=", JSON.stringify(observations))
	var passed := headless and observations == expected
	print("TRANSLATION_ROWS_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
