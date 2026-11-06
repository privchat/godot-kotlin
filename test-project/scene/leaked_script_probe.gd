extends Node

# Matrix 6.17 (P5-74) — user code keeps the language's own extension objects alive past shutdown: a bare
# `KotlinScript.new()`, a `.kt` script loaded outside the cache, and a node that still carries that script's instance,
# all parked in `Engine` metadata, which nothing clears before the extension is torn down. The leaked-loader case
# (P2-12) crashed because the engine *released* its object after the class was gone; here the measurement is that
# these are never released at all — the engine counts them as leaked (a warning, as for any leaked GDScript object)
# and the process exits 0. dev.py pins the exit, the residue in the binding's own exit counters, and the warning.

func _ready() -> void:
	Engine.set_meta("leaked_language_script", KotlinScript.new())
	var script = ResourceLoader.load("res://scripts/leak_store.kt", "", ResourceLoader.CACHE_MODE_IGNORE)
	Engine.set_meta("leaked_kt", script)
	var host := Node2D.new()
	host.set_script(script)
	Engine.set_meta("leaked_host", host)
	print("LEAKED_SCRIPT_STATE ", host.call("kotlin_state"))
	print("LEAKED_SCRIPT_RESULT failures=0")
	get_tree().quit(0)
