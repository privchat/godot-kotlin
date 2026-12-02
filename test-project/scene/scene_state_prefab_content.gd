extends Node

signal advance(amount: int)

@export var single: Resource
@export var compound: Dictionary
@export var scalar: int
@export var unsupported: Array

var observed: Array = []

func record_advance(amount: int, resource: Resource, packet: PackedByteArray, data: Dictionary) -> void:
	observed = [amount + data["offset"], resource.resource_name, packet, data["resource"].resource_name]
