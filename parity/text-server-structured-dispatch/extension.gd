extends SceneTree

const FIXTURE := "res://scripts/kotlin_structured_text_server.kt"
const TEXT := "A😀אב"
const PARSER := TextServer.STRUCTURED_TEXT_CUSTOM

func _initialize() -> void:
	verify.call_deferred()

func typed(rows: Array) -> bool:
	return rows.is_typed() and rows.get_typed_builtin() == TYPE_VECTOR3I

func verify() -> void:
	var server := load(FIXTURE).new() as TextServerExtension
	if server == null:
		quit(1)
		return
	var original := TextServerExtension.new()
	var fallback := original.parse_structured_text(PARSER, [], TEXT)
	var expected_fallback: Array[Vector3i] = [Vector3i(0, 4, TextServer.DIRECTION_INHERITED)]
	var defaulted := typed(fallback) and fallback == expected_fallback
	original = null
	var rows := server.parse_structured_text(PARSER, [7], TEXT)
	var expected: Array[Vector3i] = [Vector3i(2, 4, TextServer.DIRECTION_RTL), Vector3i(0, 2, TextServer.DIRECTION_LTR)]
	var authored: bool = typed(rows) and rows == expected and server.call("authored_calls") == 1
	var typed_call: Array = server.call("through_public")
	var public_binding: bool = typed_call == expected and server.call("authored_calls") == 2
	var empty := server.parse_structured_text(PARSER, [], TEXT)
	var accepted_empty: bool = typed(empty) and empty.is_empty() and server.call("authored_calls") == 3
	var bypassed: bool = typed(rows) and rows == expected_fallback and typed_call == expected_fallback and server.call("authored_calls") == 0
	var patched := "--expect-dispatch" in OS.get_cmdline_user_args()
	var rejected := true
	if patched and FIXTURE.ends_with(".kt"):
		var invalid := server.parse_structured_text(PARSER, [8], TEXT)
		rejected = typed(invalid) and invalid.is_empty() and server.call("authored_calls") == 4
		print("STRUCTURED_TEXT_KOTLIN invalid_rejected=", rejected)
	var reference: WeakRef = weakref(server)
	if server.has_method("ReleaseManagedReference"):
		server.call("ReleaseManagedReference")
	server = null
	var released := reference.get_ref() == null
	print("STRUCTURED_TEXT_DISPATCH authored=", authored, " public_binding=", public_binding,
		" accepted_empty=", accepted_empty, " fallback=", defaulted, " bypassed=", bypassed, " released=", released)
	var success := defaulted and released and (authored and public_binding and accepted_empty and rejected if patched else bypassed)
	print("STRUCTURED_TEXT_RESULT failures=", int(not success))
	quit(int(not success))
