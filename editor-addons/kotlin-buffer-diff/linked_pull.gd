@tool
extends RefCounted

const TOOL_ENV := "GODOT_KOTLIN_LINKED_PULL_TOOL"
const PYTHON_ENV := "GODOT_KOTLIN_LINKED_PULL_PYTHON"
const EDITABLE_EXTENSIONS := ["txt", "md", "kt", "gd", "cs"]
const RUN_TOOL := """
import json
from pathlib import Path
import runpy
import sys

try:
    project = Path(sys.argv[2]).resolve(strict=True)
    tool = Path(sys.argv[1]).resolve(strict=True)
    recovery = tool.with_name("linked_pull_recovery.py").resolve(strict=True)
    paths = (tool, recovery)
    allowed = (tool.name == "linked_pull_apply.py" and recovery.parent == tool.parent and
               all(path.is_file() and not any(parent.samefile(project) for parent in path.parents)
                   for path in paths))
except (OSError, ValueError):
    allowed = False
if not allowed:
    print(json.dumps({"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}))
    raise SystemExit(1)
sys.path.append(str(tool.parent))
sys.argv = [str(tool), *sys.argv[2:]]
runpy.run_path(str(tool), run_name="__main__")
"""


static func inspect(snapshot: PackedStringArray) -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var result := _run(tools, snapshot, "--preview")
	var changes: Variant = result.get("changes")
	if result.get("state") != "preview" or not changes is Array or changes.size() != 1:
		return {"reason": result.get("reason", "Git could not verify a single-file update.")}
	if result.get("branch") != snapshot[0] or result.get("tracker") != snapshot[1] \
		or result.get("old") != snapshot[2] or result.get("new") != snapshot[3]:
		return {"reason": "The branch or tracker changed. Preview the tracker again."}
	var change: Variant = changes[0]
	if not change is Dictionary or change.get("operation") != "replace" \
		or change.get("old_mode") != "100644" or change.get("incoming_mode") != "100644":
		return {"reason": "This action only replaces one existing ordinary root file."}
	var path: String = change.get("path", "")
	if not _can_replace(path):
		return {"reason": "Close the affected file and resolve any open text tabs before applying a supported file."}
	var digest: String = result.get("plan_sha256", "")
	if digest.length() != 64 or not digest.is_valid_hex_number(false):
		return {"reason": "The linked Pull tool returned an invalid confirmation ID."}
	return {"path": path, "digest": digest, "tools": tools, "snapshot": snapshot.duplicate()}


static func apply(confirmation: Dictionary) -> Dictionary:
	var tools := _tools()
	if tools.is_empty() or tools != confirmation["tools"]:
		return {"reason": "The linked Pull tool configuration changed. Verify the update again."}
	if not _can_replace(confirmation["path"]):
		return {"reason": "The affected file or a text tab opened after verification. Close it and verify again."}
	var snapshot: PackedStringArray = confirmation["snapshot"]
	var result := _run(tools, snapshot, "--expect-plan", confirmation["digest"])
	if result.get("state") == "published" and result.get("old") == snapshot[2] \
		and result.get("new") == snapshot[3] and result.get("retained_preimage") == true:
		return {"applied": true}
	return {"reason": result.get("reason", "Git could not confirm publication. Inspect the linked Pull recovery state.")}


static func _can_replace(path: String) -> bool:
	if path.is_empty() or path.contains("/") or path.contains("\\") \
		or not path.get_extension().to_lower() in EDITABLE_EXTENSIONS:
		return false
	var resource_path := "res://" + path
	var editor := EditorInterface.get_script_editor()
	var scripts := editor.get_open_scripts()
	# Beta3 exposes Script paths but no Resource path for a generic text tab.
	# Treat unknown tab types as potentially holding the affected file.
	if editor.get_open_script_editors().size() != scripts.size() or ResourceLoader.has_cached(resource_path):
		return false
	for script in scripts:
		var open_path := script.resource_path.get_slice("::", 0)
		if open_path.nocasecmp_to(resource_path) == 0:
			return false
	return true


static func _tools() -> PackedStringArray:
	if OS.get_name() != "macOS":
		return PackedStringArray()
	var project := ProjectSettings.globalize_path("res://").trim_suffix("/")
	var python := OS.get_environment(PYTHON_ENV)
	var tool := OS.get_environment(TOOL_ENV)
	for path in [python, tool]:
		if not path.begins_with("/") or path != path.simplify_path() \
			or path.to_lower().begins_with(project.to_lower() + "/") or not FileAccess.file_exists(path):
			return PackedStringArray()
	# Godot's Unix OS.execute passes the executable itself to popen.
	return PackedStringArray([python, tool])


static func _run(tools: PackedStringArray, snapshot: PackedStringArray, flag: String, digest: String = "") -> Dictionary:
	var project := ProjectSettings.globalize_path("res://").trim_suffix("/")
	var args := PackedStringArray([
		tools[0], "-I", "-S", "-B", "-c", RUN_TOOL, tools[1], project,
		"--tracker", snapshot[1], "--expect-old", snapshot[2], "--expect-incoming", snapshot[3],
		"--allow-utf8-paths", flag,
	])
	if not digest.is_empty():
		args.append(digest)
	var shell_quote := String.chr(96)
	for index in args.size():
		args[index] = args[index].replace("\\", "\\\\").replace("\"", "\\\"").replace("$", "\\$").replace(shell_quote, "\\" + shell_quote)
	var output: Array = []
	var status := OS.execute("/usr/bin/env", args, output)
	if output.size() != 1 or not output[0] is String or output[0].length() > 8192:
		return {}
	var parsed: Variant = JSON.parse_string(output[0])
	if not parsed is Dictionary:
		return {}
	if status == 0:
		return parsed
	return {"reason": parsed.get("reason", "The linked Pull tool did not authorize this update.")}
