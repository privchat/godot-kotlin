@tool
extends Node2D

@export var skill_level: int = 7

func payload_stamp() -> String:
	return "custom-type:" + str(skill_level)
