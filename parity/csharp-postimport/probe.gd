@tool
extends EditorPlugin

const SOURCE := "res://escn/sample.escn"
var failures := 0
var callback_log := ""

func _enter_tree() -> void:
    _run.call_deferred()

func _frames(count: int = 6) -> void:
    for i in count:
        await get_tree().process_frame

func _check(ok: bool, detail: String) -> void:
    if not ok:
        failures += 1
        print("CSHARP_POSTIMPORT_FAIL ", detail)

func _log() -> String:
    return FileAccess.get_file_as_string(callback_log) if FileAccess.file_exists(callback_log) else ""

func _tree() -> String:
    var packed: PackedScene = ResourceLoader.load(SOURCE, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE)
    if packed == null:
        return "<missing>"
    var root := packed.instantiate()
    var parts := [str(root.name), root.get_class()]
    for child in root.get_children():
        parts.append(str(child.name) + "/" + str(child.owner == root))
    root.free()
    return ",".join(parts)

func _params(values: Dictionary) -> void:
    var config := ConfigFile.new()
    _check(config.load(SOURCE + ".import") == OK, "load import options")
    for key in values:
        config.set_value("params", key, values[key])
    _check(config.save(SOURCE + ".import") == OK, "save import options")

func _import() -> void:
    get_editor_interface().get_resource_filesystem().reimport_files(PackedStringArray([SOURCE]))
    await _frames()

func _scripts_cleaned() -> bool:
    if ResourceLoader.exists("res://scripts/ScenePostImportWitness.cs"):
        var witness: RefCounted = load("res://scripts/ScenePostImportWitness.cs").new()
        return witness.call("collect_scripts")
    return load("res://addons/postimport_probe/kotlin_ledger.gd").live_scripts() == 0

func _run() -> void:
    callback_log = OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
    var fs := get_editor_interface().get_resource_filesystem()
    for i in 2400:
        if not fs.is_scanning() and FileAccess.file_exists(SOURCE + ".import"):
            break
        await get_tree().process_frame
    var plain := "EscnRoot,Node3D,ChildA/true"
    _check(_tree() == plain, "plain baseline")
    print("CSHARP_POSTIMPORT baseline=", _tree() == plain)
    for round in 2:
        var mark := _log().length()
        _params({"import_script/path": "@POST_SCRIPT@"})
        await _import()
        var during := _log().substr(mark).strip_edges()
        var scripted := _tree() == plain + ",Script_sample/true"
        var callback := during == "postscript:res://escn/sample.escn root=EscnRoot"
        _params({"import_script/path": ""})
        mark = _log().length()
        await _import()
        var cleared := _tree() == plain and _log().substr(mark) == ""
        var cleaned := _scripts_cleaned()
        _check(scripted and callback and cleared and cleaned, "script round " + str(round))
        print("CSHARP_POSTIMPORT script_round=", round, " artifact=", scripted, " callback=", callback, " cleared=", cleared, " cleaned=", cleaned)
    var mark := _log().length()
    _params({"import_script/path": "@WRONG_SCRIPT@"})
    await _import()
    var refused := false
    for label in get_tree().root.find_children("*", "RichTextLabel", true, false):
        if label.get_parsed_text().contains("Script is not a subtype of EditorScenePostImport: @WRONG_SCRIPT@"):
            refused = true
            var dialog: Node = label
            while dialog != null and not (dialog is Window):
                dialog = dialog.get_parent()
            if dialog != null:
                dialog.hide()
    refused = refused and _tree() == plain and _log().substr(mark) == ""
    _check(refused, "wrong base must be rejected before callback")
    print("CSHARP_POSTIMPORT wrong_base_refused=", refused)
    _params({"import_script/path": ""})
    await _import()
    for round in 2:
        _params({"kotlin/marker": "post"})
        var plugin := EditorScenePostImportPlugin.new()
        plugin.set_script(load("@POST_PLUGIN@"))
        var weak := weakref(plugin)
        add_scene_post_import_plugin(plugin)
        mark = _log().length()
        await _import()
        var configured := ConfigFile.new()
        configured.load(SOURCE + ".import")
        var with_default: bool = _tree() == plain + ",Kotlin_post/true" and configured.get_value("params", "kotlin/marker", "") == "post"
        var first := _log().substr(mark)
        var first_callbacks := first.contains("post:pre:EscnRoot marker=post") and first.contains("post:post:EscnRoot marker=post nodes=2") and first.find("post:pre:") < first.find("post:post:")
        _params({"kotlin/marker": "edited%d" % round})
        mark = _log().length()
        await _import()
        var edited := _tree() == plain + ",Kotlin_edited%d/true" % round
        var second := _log().substr(mark)
        var callbacks := first_callbacks and second.contains("post:pre:EscnRoot marker=edited%d" % round) and second.contains("post:post:EscnRoot marker=edited%d nodes=2" % round)
        remove_scene_post_import_plugin(plugin)
        plugin = null
        await _frames(12)
        if weak.get_ref() != null and ResourceLoader.exists("res://scripts/MixerPostProcessGc.cs"):
            var collector: RefCounted = load("res://scripts/MixerPostProcessGc.cs").new()
            collector.call("collect_wrappers")
            await _frames(12)
        var cleaned := weak.get_ref() == null
        mark = _log().length()
        await _import()
        var unregistered := _tree() == plain and _log().substr(mark) == ""
        _check(with_default and edited and callbacks and cleaned and unregistered, "plugin round " + str(round))
        print("CSHARP_POSTIMPORT plugin_round=", round, " default=", with_default, " edited=", edited, " callbacks=", callbacks, " cleaned=", cleaned, " unregistered=", unregistered)
    print("CSHARP_POSTIMPORT_RESULT failures=", failures)
    get_tree().quit(1 if failures else 0)
