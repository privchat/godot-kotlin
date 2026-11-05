extends Node2D

# P5-18 — matrix 3.4: the eight remaining container export spellings, each checked on the metadata the Inspector
# reads, a write the Kotlin field then holds, a refused write of the wrong element type (field unchanged), and a
# save → reload round trip through a `.tscn` (node elements come back as the new scene's nodes).

var failures := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("CONTAINER_EXPORT_FAIL ", detail)

func _prop(object: Object, name: String) -> Dictionary:
	for property in object.get_property_list():
		if property["name"] == name:
			return property
	return {}

func _ready() -> void:
	var root := Node2D.new()
	root.name = "Root"
	var holder := Node2D.new()
	holder.name = "Holder"
	holder.set_script(load("res://scripts/container_exports.kt"))
	root.add_child(holder)
	holder.owner = root
	var a := Node2D.new()
	a.name = "A"
	root.add_child(a)
	a.owner = root
	var b := Node.new()
	b.name = "B"
	root.add_child(b)
	b.owner = root
	add_child(root)
	var expected := {
		"ratios": [TYPE_ARRAY, "3:"], "flags": [TYPE_ARRAY, "1:"], "words": [TYPE_ARRAY, "4:"],
		"members": [TYPE_ARRAY, "24/34:Node"], "counts": [TYPE_DICTIONARY, "4:;2:"],
		"switches": [TYPE_DICTIONARY, "4:;1:"], "labels": [TYPE_DICTIONARY, "4:;4:"],
		"anchors": [TYPE_DICTIONARY, "4:;24/34:Node2D"],
	}
	for name in expected:
		var info := _prop(holder, name)
		_check(info.get("type") == expected[name][0] and info.get("hint") == PROPERTY_HINT_TYPE_STRING
				and info.get("hint_string") == expected[name][1], "%s metadata %s" % [name, str(info)])
	holder.set("ratios", [0.5, 1.25])
	holder.set("flags", [true, false, true])
	holder.set("words", ["red", "green"])
	holder.set("members", [a, b])
	holder.set("counts", {"x": 2, "y": 5})
	holder.set("switches", {"on": true, "off": false})
	holder.set("labels", {"k": "v"})
	holder.set("anchors", {"home": a})
	var summary := "ratios=1.75 flags=2/3 words=red+green members=A+B counts=x:2,y:5 switches=off:false,on:true labels=k:v anchors=home:A"
	_check(holder.call("kotlin_summary") == summary, "Kotlin read %s" % holder.call("kotlin_summary"))
	_check(holder.get("words") == ["red", "green"] and holder.get("members") == [a, b] and holder.get("counts") == {"x": 2, "y": 5},
		"the reads back are %s / %s / %s" % [holder.get("words"), holder.get("members"), holder.get("counts")])
	# Wrong element types: each refused, every field unchanged.
	holder.set("ratios", ["x"])
	holder.set("flags", [1])
	holder.set("words", [3])
	holder.set("members", [Resource.new()])
	holder.set("counts", {"x": "two"})
	holder.set("switches", {"on": 1})
	holder.set("labels", {"k": 9})
	holder.set("anchors", {"home": b})
	_check(holder.call("kotlin_summary") == summary, "a wrong element type was written: %s" % holder.call("kotlin_summary"))
	var packed := PackedScene.new()
	_check(packed.pack(root) == OK and ResourceSaver.save(packed, "user://container_exports.tscn") == OK, "saving failed")
	root.free()
	var again = ResourceLoader.load("user://container_exports.tscn", "", ResourceLoader.CACHE_MODE_IGNORE).instantiate()
	add_child(again)
	var reloaded = again.get_node("Holder")
	_check(reloaded.call("kotlin_summary") == summary, "after reload Kotlin read %s" % reloaded.call("kotlin_summary"))
	_check(reloaded.get("members")[0] == again.get_node("A") and reloaded.get("anchors")["home"] == again.get_node("A"),
		"the node elements did not resolve into the reloaded scene")
	again.free()
	DirAccess.remove_absolute(ProjectSettings.globalize_path("user://container_exports.tscn"))
	print("CONTAINER_EXPORT_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "container_export_probe", failures)
