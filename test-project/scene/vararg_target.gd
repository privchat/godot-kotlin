extends Node

# P5-156 — constructed by Kotlin through the generated `GDScript.new(vararg)`: the constructor's arguments are
# what the vararg tail carried.
var made_with := []

func _init(a = 0, b = 0) -> void:
	made_with = [a, b]
