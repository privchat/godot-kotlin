extends Node2D

# P5-109 — the GDScript side of the editor's method-display comparison: a method with a default argument, listed in
# the Connections dialog's method picker next to the Kotlin ones (the picker's signature never shows defaults).

func gd_default(a: int, b: int = 5) -> int:
	return a + b
