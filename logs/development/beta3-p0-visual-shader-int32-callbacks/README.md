# Godot 4.8-beta3 VisualShader callback widths

A real CanvasItem VisualShader graph exercises input and output connection eligibility, option enumeration and the public default-port query. The previous Kotlin dispatcher aliased all eight overwide callback returns to valid-looking positive values. The guarded dispatcher applies zero to such returns, preventing extra graph ports, spurious properties and selection of the wrong default port.

Official Kotlin and .NET runs agree on ordinary and empty graphs, valid signed minimum and maximum default-port values, and recovery. The existing shader hooks test passes in both languages, including saving, loading, removal and reference cleanup. No GPU output is required. [Exit codes and artifact digests](result.json)
