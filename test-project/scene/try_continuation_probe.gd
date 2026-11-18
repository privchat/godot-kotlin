extends Node

func _ready() -> void:
	var store := Node.new()
	store.set_script(load("res://scripts/try_continuation_store.kt"))
	var actual := [
		store.call("kotlin_argument", false), store.call("kotlin_argument", true),
		store.call("kotlin_initializer", false), store.call("kotlin_initializer", true),
		store.call("kotlin_elvis", true), store.call("kotlin_elvis", false),
		store.call("kotlin_and", false), store.call("kotlin_and", true),
		store.call("kotlin_or", true), store.call("kotlin_or", false),
	]
	var expected := ["3:LTF:12", "5:LTCF:12", "7:TF", "8:TCF", "9:", "6:TF",
		"false:", "true:TF", "true:", "false:TF"]
	var failures := 0
	if actual != expected:
		failures = 1
		print("TRY_CONTINUATION_FAIL actual=", actual, " expected=", expected)
	print("TRY_CONTINUATION_VALUES ", actual)
	store.free()
	print("TRY_CONTINUATION_RESULT failures=", failures)
	get_tree().quit(failures)
