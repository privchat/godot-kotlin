extends RichTextEffect

# P5-159 — the GDScript twin of kotlin_char_fx.kt, for comparing what RichTextLabel hands each glyph.
var bbcode := "gfx"
var max_index := -1

func _process_custom_fx(char_fx: CharFXTransform) -> bool:
	max_index = max(max_index, char_fx.relative_index)
	char_fx.color = Color(1, 0, 0, 1)
	char_fx.offset = Vector2(0, 2)
	return true
