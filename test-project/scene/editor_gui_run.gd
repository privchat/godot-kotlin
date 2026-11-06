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
	var loadout = scene.get_node("Loadout")
	player.call("kotlin_damaged", 5)
	var after := str(holder.call("kotlin_state"))
	print("EDITOR_GUI_RUN holder=", after)
	_check(after.contains("hits=5 calls=1"), "the Connections-dock connection did not call kotlin_hit: %s" % after)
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
