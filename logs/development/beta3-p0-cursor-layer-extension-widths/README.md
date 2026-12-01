# Cursor and layered texture callback widths

The same Godot beta3 arm64 headless driver called `Control.get_cursor_shape(Vector2)` and `TextureLayered.get_layered_type()` against Kotlin/Native and .NET scripts. Stock Kotlin truncated all seven invalid values. The candidate uses the control's configured cursor default and the layered texture's 2D array default when the integer cannot fit the native callback result. Both languages agree on normal enum results, position forwarding, recovery and lifetime. The 2D and 3D physics callback control also passed.
