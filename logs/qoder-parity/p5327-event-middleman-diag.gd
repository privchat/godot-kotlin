extends Node

func _ready() -> void:
	var res = load("res://scripts/SignalOwnershipStore.cs")
	print("DIAG res=", res)
	var host := Node.new()
	host.set_script(res)
	add_child(host)
	print("DIAG zero=", host.get_signal_connection_list("kotlin_ping").size())
	print("DIAG zero_dump=", host.get_signal_connection_list("kotlin_ping"))
	var cb := Callable(host, "kotlin_on_ping")
	print("DIAG connect=", host.connect("kotlin_ping", cb))
	print("DIAG one=", host.get_signal_connection_list("kotlin_ping").size())
	print("DIAG one_dump=", host.get_signal_connection_list("kotlin_ping"))
	print("DIAG incoming=", host.get_incoming_connections().size())
	var plain := Node.new()
	add_child(plain)
	print("DIAG plain_zero=", plain.get_signal_connection_list("kotlin_ping").size())
	get_tree().quit(0)