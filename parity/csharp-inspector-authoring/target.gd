@tool
extends Node

@export_group("Authored Values")
@export var score: int = 7
@export var frozen: int = 11

func _validate_property(property: Dictionary) -> void:
	if property.name == &"frozen":
		property.usage |= PROPERTY_USAGE_READ_ONLY
