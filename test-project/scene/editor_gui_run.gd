extends Node

# P5-15 — the game half of the editor-GUI phase: the scene the editor saved after the Connections dock and the
# Inspector's typed pickers were driven by input events is instanced at run time, and what those clicks made has to
# work in Kotlin: the connection calls kotlin_hit, the picked KotlinItem is a live Kotlin resource, the picked node is
# the CharacterBody2D the Kotlin field reads.

var failures := 0

func _ready() -> void:
	var packed = load("res://scene/editor_gui.tscn")
	_check(packed != null, "the editor-saved GUI scene does not load")
	if packed == null:
		_done()
		return
	var scene = packed.instantiate()
	add_child(scene)
	await get_tree().process_frame
	var player = scene.get_node("Player")
	var holder = scene.get_node("Holder")
	player.call("kotlin_damaged", 5)
	var after := str(holder.call("kotlin_state"))
	print("EDITOR_GUI_RUN holder=", after)
	_check(after.contains("hits=5 calls=1"), "the Connections-dock connection did not call kotlin_hit: %s" % after)
	if "--connections-only" in OS.get_cmdline_user_args():
		scene.queue_free()
		await get_tree().process_frame
		_done()
		return
	var loadout = scene.get_node("Loadout")
	var describe := str(loadout.call("kotlin_item_describe"))
	print("EDITOR_GUI_RUN item=", describe)
	_check(describe != "none" and loadout.get("item").get_script().get_global_name() == &"KotlinItem",
		"the Inspector-picked KotlinItem did not arrive: %s" % describe)
	_check(loadout.call("kotlin_body_name") == "Rider" and loadout.get("body") == scene.get_node("Rider"),
		"the node-picked body is %s" % loadout.call("kotlin_body_name"))
	_check(loadout.call("kotlin_squad") == "Rider", "the Inspector-edited squad row is %s" % loadout.call("kotlin_squad"))
	var nick = loadout.get("nicknames")
	print("EDITOR_GUI_RUN nicknames=", nick, " posts=", loadout.call("kotlin_posts"))
	_check(nick == {"ace": &"captain"} and typeof(nick.get("ace")) == TYPE_STRING_NAME, "the Inspector-edited nicknames row is %s" % str(nick))
	_check(loadout.call("kotlin_posts") == "gate=<empty>", "the Inspector-added posts slot is %s" % loadout.call("kotlin_posts"))
	var chain_state := str(scene.get_node("Chain").call("kotlin_state"))
	print("EDITOR_GUI_RUN chain=", chain_state)
	_check(chain_state.contains("tier=9") and chain_state.contains("note=edited"), "the Inspector-edited inherited exports ran as %s" % chain_state)
	# P5-108 — the accessor export assigned in the Inspector: its setter ran once at load and the property owns the
	# resource; the Resource rows: one LabelSettings in `looks`, and `strictLooks` refused the empty slot the editor
	# stored (Kotlin's non-null contract), leaving it empty. Clearing from Kotlin gives the references back.
	var accessor := str(loadout.call("kotlin_accessor_state"))
	var looks := str(loadout.call("kotlin_looks"))
	print("EDITOR_GUI_RUN accessor=", accessor, " looks=", looks)
	_check(accessor.begins_with("themeSets=1 ") and accessor.contains(" theme=16 "), "the Inspector-assigned accessor export ran as %s" % accessor)
	_check(looks == "looks=16 strict=0", "the Inspector-edited resource rows ran as %s" % looks)
	# P5-124 — the Inspector-filled script-class row: Kotlin reads the element as its own KotlinItem object.
	var kit := str(loadout.call("kotlin_kit"))
	print("EDITOR_GUI_RUN kit=", kit)
	_check(kit == "kit=item:1", "the Inspector-edited script rows ran as %s" % kit)
	var kit_res: Resource = loadout.get("kit")[0]
	var weak_kit: WeakRef = weakref(kit_res)
	kit_res = null
	var theme_res: LabelSettings = loadout.get("theme")
	var row_res: LabelSettings = loadout.get("looks")[0]
	packed = null
	var weak_theme: WeakRef = weakref(theme_res)
	var weak_row: WeakRef = weakref(row_res)
	var theme_refs := theme_res.get_reference_count()
	var row_refs := row_res.get_reference_count()
	theme_res = null
	row_res = null
	_check(loadout.call("kotlin_clear_looks") == "cleared", "kotlin_clear_looks did not run")
	await get_tree().process_frame
	print("EDITOR_GUI_RUN refs before clear theme=", theme_refs, " row=", row_refs, " alive after clear theme=", weak_theme.get_ref() != null, " row=", weak_row.get_ref() != null)
	_check(weak_theme.get_ref() == null and weak_row.get_ref() == null, "clearing from Kotlin did not release the Inspector-assigned resources")
	_check(weak_kit.get_ref() == null, "clearing from Kotlin did not release the Inspector-assigned KotlinItem")
	scene.queue_free()
	await get_tree().process_frame
	_done()

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("EDITOR_GUI_RUN_FAIL ", detail)

func _done() -> void:
	print("EDITOR_GUI_RUN_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
