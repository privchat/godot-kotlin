extends SceneTree

const STORE := "res://scripts/signal_ownership_store.kt"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var host := Node.new()
	var source := load(STORE)
	host.set_script(source)
	root.add_child(host)
	var ok := bool(host.call("kotlin_callback_guards"))
	var old: Callable = host.call("kotlin_handler_callable")
	var zero: Callable = host.call("kotlin_click_callable")
	for i in range(256):
		ok = ok and host.call("kotlin_handler_callable") == old and host.call("kotlin_click_callable") == zero
	ok = ok and bool(host.call("kotlin_release_handler")) and not old.is_valid() and zero.is_valid()
	var replacement: Callable = host.call("kotlin_handler_callable")
	ok = ok and replacement != old and replacement.is_valid()
	replacement.call(9)
	zero.call()
	ok = ok and host.call("kotlin_hits") == 11
	host.set_script(null)
	ok = ok and not replacement.is_valid() and not zero.is_valid()
	host.set_script(source)
	var current: Callable = host.call("kotlin_handler_callable")
	ok = ok and current != replacement and current.is_valid() and host.call("kotlin_hits") == 0
	current.call(7)
	ok = ok and host.call("kotlin_hits") == 1 and not replacement.is_valid()
	host.free()
	await process_frame
	ok = ok and not current.is_valid()
	print("METHOD_LIFETIME passed=", ok, " lookups=512 released=", not current.is_valid())
	quit(0 if ok else 1)
