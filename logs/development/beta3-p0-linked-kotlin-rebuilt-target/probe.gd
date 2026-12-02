@tool
extends EditorPlugin

const EXTENSION_PATH := "res://addons/godot-kotlin/godot_kotlin.gdextension"
const TARGET := "res://scripts/break_store.kt"
const READER := "res://reader.gd"
const PREVIEW := "Preview Linked Git Pull"
const ACTION := "Verify and Apply Linked Git Files"
const NEW_METHOD := "kotlin_debug_store_object_receiver_callback"

var facts: Dictionary
var state := 0
var ticks := 0
var target: Script
var target_code: CodeEdit
var reader_code: CodeEdit
var reader_tab: ScriptEditorBase

func _enter_tree() -> void:
    facts = JSON.parse_string(FileAccess.get_file_as_string("res://facts.json"))
    set_process(true)

func menu(label: String) -> bool:
    for candidate in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
        var popup := candidate as PopupMenu
        for index in popup.item_count:
            if popup.get_item_text(index) == label:
                popup.index_pressed.emit(index)
                return true
    return false

func review() -> bool:
    if not menu(PREVIEW):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitPullPreview", true, false) as ConfirmationDialog
    if dialog == null:
        return false
    var input := dialog.find_child("KotlinGitTrackerInput", true, false) as LineEdit
    input.text = "refs/remotes/origin/linked"
    dialog.get_ok_button().pressed.emit()
    return menu(ACTION)

func finish(ok: bool) -> void:
    state = 2
    clean_finish.call_deferred(ok)

func clean_finish(ok: bool) -> void:
    var editor := EditorInterface.get_script_editor()
    var closed: bool = editor.close_file(TARGET) == OK and editor.close_file(READER) == OK
    EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
    for frame in 15:
        await get_tree().process_frame
    print("KT_REBUILT_PULL_RESULT ok=", ok and closed)
    get_tree().quit(int(not ok or not closed))

func _process(_delta: float) -> void:
    ticks += 1
    if state == 0 and ticks >= 15:
        state = 1
        ticks = 0
        before_reload()
    elif state == 1 and ticks >= 5:
        state = 2
        after_reload()

func before_reload() -> void:
    EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
    var scripting := EditorInterface.get_script_editor()
    var settings := EditorInterface.get_editor_settings()
    settings.set_setting("text_editor/external/use_external_editor", false)
    settings.set_setting("text_editor/behavior/files/auto_reload_scripts_on_external_change", true)
    var reader: Script = load(READER)
    EditorInterface.edit_script(reader, 0, 0)
    reader_tab = scripting.get_current_editor()
    reader_code = reader_tab.get_base_editor() as CodeEdit
    reader_code.insert_text_at_caret("# saved reader history\n")
    reader_code.insert_text_at_caret("# a newer reader draft\n")
    var reader_redo := reader_code.text
    while reader_code.has_undo() and reader_code.text != FileAccess.get_file_as_string(READER):
        reader_code.undo()
    target = load(TARGET)
    EditorInterface.edit_script(target, 0, 0)
    target_code = scripting.get_current_editor().get_base_editor() as CodeEdit
    var kdigest: String = target.call("kotlin_compiled_source_digest", TARGET)
    var closed := review()
    var modal := EditorInterface.get_base_control().find_child("KotlinGitApplyFile", true, false) as ConfirmationDialog
    var panel := EditorInterface.get_base_control().find_child("KotlinGitBufferDiff", true, false) as TextEdit
    var refused: bool = closed and modal == null and panel != null and "Close the affected file" in panel.text
    var hint: bool = panel != null and "Incoming source SHA-256: " + String(facts.new_sha) in panel.text
    print("KT_REBUILT_PULL_BEFORE hint=", hint, " old_table=", kdigest == facts.old_sha, " old_disk=", FileAccess.get_sha256(TARGET) == facts.old_sha,
        " history=", reader_code.has_redo(), " refused=", refused, " panel=", panel.text if panel != null else "missing")
    if kdigest != facts.old_sha or not refused or not reader_code.has_redo() or (facts.get("require_hint", false) and not hint):
        finish(false)
        return
    Engine.set_meta("kt_rebuild_witness", [target.get_instance_id(), target_code.get_instance_id(),
        reader_code.get_instance_id(), reader_code.text, reader_code.get_version(), reader_code.get_saved_version(), reader_redo])
    var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
    var result := OS.execute(python, ["-I", "-S", "-c", "import os,sys; os.symlink('hot/after.dylib',sys.argv[1]+'.candidate'); os.replace(sys.argv[1]+'.candidate',sys.argv[1])", facts.library])
    var reload := GDExtensionManager.reload_extension(EXTENSION_PATH) if result == 0 else -1
    print("KT_REBUILT_PULL_RELOAD publish=", result, " reload=", reload)
    if result != 0 or reload != GDExtensionManager.LOAD_STATUS_OK:
        finish(false)

func after_reload() -> void:
    var witness: Array = Engine.get_meta("kt_rebuild_witness", [])
    if witness.size() != 7:
        finish(false)
        return
    var scripting := EditorInterface.get_script_editor()
    var kotlin := instance_from_id(witness[0]) as Script
    var active := scripting.get_current_editor()
    var active_code := active.get_base_editor() as CodeEdit if active != null else null
    var reader := instance_from_id(witness[2]) as CodeEdit
    var digest: String = kotlin.call("kotlin_compiled_source_digest", TARGET) if is_instance_valid(kotlin) else ""
    var code_was_preserved: bool = active_code != null and active_code.get_instance_id() == witness[1] and active_code.text.sha256_text() == facts.old_sha
    var reader_was_preserved: bool = is_instance_valid(reader) and reader.has_redo() and reader.text == witness[3] \
        and reader.get_version() == witness[4] and reader.get_saved_version() == witness[5]
    var method_found: bool = kotlin != null and kotlin.get_script_method_list().any(func(meta): return String(meta.name) == NEW_METHOD)
    print("KT_REBUILT_PULL_AFTER new_table=", digest == facts.new_sha, " new_method=", method_found,
        " same_target=", code_was_preserved, " same_reader=", reader_was_preserved,
        " old_disk=", FileAccess.get_sha256(TARGET) == facts.old_sha,
        " old_resource_source=", is_instance_valid(kotlin) and kotlin.source_code.sha256_text() == facts.old_sha)
    var reopened := review()
    var modal := EditorInterface.get_base_control().find_child("KotlinGitApplyFile", true, false) as ConfirmationDialog
    if not reopened or modal == null or not modal.visible:
        var panel := EditorInterface.get_base_control().find_child("KotlinGitBufferDiff", true, false) as TextEdit
        print("KT_REBUILT_PULL_REFUSED panel=", panel.text if panel != null else "missing")
        finish(false)
        return
    modal.get_ok_button().pressed.emit()
    var panel := EditorInterface.get_base_control().find_child("KotlinGitBufferDiff", true, false) as TextEdit
    var after := scripting.get_current_editor().get_base_editor() as CodeEdit
    var reader_final: bool = is_instance_valid(reader) and reader.has_redo() and reader.text == witness[3] \
        and reader.get_version() == witness[4] and reader.get_saved_version() == witness[5]
    var final: bool = panel.text.begins_with("Applied verified linked Pull") and after.text.sha256_text() == facts.new_sha \
        and after.get_version() == after.get_saved_version() and FileAccess.get_sha256(TARGET) == facts.new_sha
    var reader_replayed := false
    if reader_final:
        while reader.has_redo():
            reader.redo()
        reader_replayed = reader.text == witness[6]
        while reader.has_undo() and reader.text != witness[3]:
            reader.undo()
        reader_replayed = reader_replayed and reader.text == witness[3] and reader.get_version() == witness[4]
    var scoped: bool = ResourceLoader.get_cached_ref(TARGET) == kotlin and after.get_instance_id() != witness[1]
    print("KT_REBUILT_PULL_APPLY same_reader=", reader_final, " replayed=", reader_replayed, " scoped=", scoped,
        " targeted=", final, " panel=", panel.text)
    Engine.remove_meta("kt_rebuild_witness")
    finish(final and scoped and reader_replayed and reader_was_preserved and code_was_preserved and method_found and digest == facts.new_sha)
