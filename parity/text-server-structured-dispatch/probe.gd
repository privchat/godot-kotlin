extends SceneTree


class Parser extends TextServerExtension:
	var calls := 0

	func _parse_structured_text(
			_parser_type: TextServer.StructuredTextParser, _args: Array, _text: String) -> Array[Vector3i]:
		calls += 1
		return [Vector3i(2, 4, TextServer.DIRECTION_RTL), Vector3i(0, 2, TextServer.DIRECTION_LTR)]


func _initialize() -> void:
	var server := Parser.new()
	var text := "A😀אב"
	var expected: Array[Vector3i] = [Vector3i(0, 4, TextServer.DIRECTION_INHERITED)]
	var from_engine := server.parse_structured_text(TextServer.STRUCTURED_TEXT_CUSTOM, [], text)
	var skipped := server.calls == 0 and from_engine.get_typed_builtin() == TYPE_VECTOR3I and from_engine == expected
	var authors := server._parse_structured_text(TextServer.STRUCTURED_TEXT_CUSTOM, [], text)
	var positive := server.calls == 1 and authors.get_typed_builtin() == TYPE_VECTOR3I and authors != expected
	var reference: WeakRef = weakref(server)
	server = null
	var released := reference.get_ref() == null
	print("TEXT_SERVER_STRUCTURED_DISPATCH public_base=", skipped, " direct_override=", positive, " released=", released)
	quit(0 if skipped and positive and released else 1)
