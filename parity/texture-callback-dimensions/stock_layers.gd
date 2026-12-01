extends TextureLayered


var first: int
var second: int
var third: int


func kotlin_set_fixture_dimensions(width: int, height: int, last: int) -> void:
	first = width
	second = height
	third = last


func _get_width() -> int:
	return first


func _get_height() -> int:
	return second


func _get_layers() -> int:
	return third
