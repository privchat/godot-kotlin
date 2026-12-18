extends SceneTree

const EVENT := &"kotlin_pinged"
const METHOD := &"kotlin_on_ping"
# 4.8 PackedScene adds this internal Object flag on ordinary instantiation.
const INHERITED_FLAG := 32
const LABEL := "闸门 · 214"
var failures := 0

func check(ok: bool, item: String) -> void:
	if not ok:
		failures += 1
		print("FAIL ", item)

func _initialize() -> void:
	call_deferred("exercise")

func compatible(source: Node, receiver: Node, method: StringName) -> bool:
	for sig in source.get_signal_list():
		if sig.name != EVENT or sig.args.size() != 1 or sig.args[0].type != TYPE_INT:
			continue
		for entry in receiver.get_method_list():
			if entry.name == method and entry.args.size() == 1 and entry.args[0].type == TYPE_INT:
				return true
	return false

func check_links(source: Node, count: int, loaded := true) -> void:
	var seen := {}
	for link in source.get_signal_connection_list(EVENT):
		var cb: Callable = link.callable
		if cb.is_custom() or cb.get_method() != METHOD:
			check(not (int(link.flags) & CONNECT_PERSIST), "unexpected persisted relay")
			continue
		var i := source.get_children().find(cb.get_object())
		check(i >= 0 and i < count and not seen.has(i), "unique receiver")
		if i < 0:
			continue
		seen[i] = true
		check(link.signal == Signal(source, EVENT), "emitter")
		check(int(link.flags) == (CONNECT_PERSIST | (INHERITED_FLAG if loaded else 0) | [0, CONNECT_DEFERRED, CONNECT_ONE_SHOT, CONNECT_DEFERRED | CONNECT_ONE_SHOT][i]), "flags")
	check(seen.size() == count, "connection count")
	print("LINKS loaded=", loaded, " persistent=", seen.size(), " total=", source.get_signal_connection_list(EVENT).size())

func exercise() -> void:
	var args := OS.get_cmdline_user_args()
	var mode := args[0]
	var path := args[1]
	if mode == "save":
		var source := Node2D.new()
		source.name = "Emitter"
		source.set_script(load(args[2]))
		source.set("label", LABEL)
		root.add_child(source)
		for i in 4:
			var target := Node.new()
			target.name = "Receiver%d" % i
			target.set_script(load(args[3]))
			source.add_child(target)
			target.owner = source
			check(compatible(source, target, METHOD), "reflect")
			check(not compatible(source, target, &"kotlin_click"), "reject zero arity")
			check(not compatible(source, target, &"missing"), "reject absent")
			var flags: int = CONNECT_PERSIST | [0, CONNECT_DEFERRED, CONNECT_ONE_SHOT, CONNECT_DEFERRED | CONNECT_ONE_SHOT][i]
			check(source.connect(EVENT, Callable(target, METHOD), flags) == OK, "connect")
		check_links(source, 4, false)
		var packed := PackedScene.new()
		check(packed.pack(source) == OK, "pack")
		check(ResourceSaver.save(packed, path) == OK, "save")
		check(ResourceSaver.save(packed, "res://wire.scn") == OK, "binary save")
		source.free()
	else:
		var mapped := []
		if args.size() > 2:
			# Only map both known dependencies in this isolated process.
			var deps := ResourceLoader.get_dependencies(path)
			var paths := []
			for dependency in deps:
				paths.append(dependency.get_slice("::", dependency.get_slice_count("::") - 1))
			if args.size() != 6 or paths.size() != 2 or args[2] == args[4] or not paths.has(args[2]) or not paths.has(args[4]):
				print("REFUSED dependencies")
				quit(1)
				return
			for i in [2, 4]:
				var script := load(args[i + 1]) as Script
				var entries := script.get_script_signal_list() if i == 2 else script.get_script_method_list()
				var expected := EVENT if i == 2 else METHOD
				var valid := false
				for entry in entries:
					if entry.name == expected and entry.args.size() == 1 and entry.args[0].type == TYPE_INT:
						valid = true
						print("META ", expected, " name=", entry.args[0].name, " hint=", entry.args[0].hint)
				if not valid:
					print("REFUSED signature")
					quit(1)
					return
				mapped.append(script)
			for i in 2:
				mapped[i].take_over_path(args[2 + 2 * i])
		var scene := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
		if scene == null:
			quit(1)
			return
		check(scene.get_state().get_connection_count() == 4, "stored connections")
		for round_id in 3:
			var source := scene.instantiate()
			root.add_child(source)
			check(source.get("label") == LABEL, "property")
			var peer := scene.instantiate()
			root.add_child(peer)
			var ids := [source.get_instance_id(), peer.get_instance_id()]
			if not mapped.is_empty():
				check(source.get_script() == mapped[0], "mapped emitter")
				for target in source.get_children():
					check(target.get_script() == mapped[1], "mapped receiver")
			check_links(source, 4)
			var callbacks := []
			for i in 4:
				var target := source.get_child(i)
				ids.append(target.get_instance_id())
				ids.append(peer.get_child(i).get_instance_id())
				var cb := Callable(target, METHOD)
				check(compatible(source, target, METHOD) and source.is_connected(EVENT, cb), "loaded")
				callbacks.append(cb)
			for amount in [5, 7]:
				check(source.emit_signal(EVENT, amount) == OK, "emit")
			check_links(source, 2)
			check(hits(source) == [2, 0, 1, 0], "immediate")
			await process_frame
			await process_frame
			check(hits(source) == [2, 2, 1, 1], "deferred")
			for i in 4:
				check(source.is_connected(EVENT, callbacks[i]) == (i < 2), "one shot")
				if i < 2:
					source.disconnect(EVENT, callbacks[i])
			check_links(source, 0)
			check(source.emit_signal(EVENT, 9) == OK, "after disconnect")
			await process_frame
			await process_frame
			check(hits(source) == [2, 2, 1, 1] and hits(peer) == [0, 0, 0, 0], "isolation")
			source.free()
			check(peer.emit_signal(EVENT, 11) == OK, "queue before exit")
			check(hits(peer) == [1, 0, 1, 0], "pending")
			peer.free()
			var replacement := scene.instantiate()
			root.add_child(replacement)
			ids.append(replacement.get_instance_id())
			for child in replacement.get_children():
				ids.append(child.get_instance_id())
			await process_frame
			await process_frame
			check(hits(replacement) == [0, 0, 0, 0], "no stale delivery")
			check(replacement.emit_signal(EVENT, 13) == OK, "new event")
			await process_frame
			await process_frame
			check(hits(replacement) == [1, 1, 1, 1], "re-entry")
			replacement.free()
			for id in ids:
				check(not is_instance_id_valid(id), "release")
			print("TRANSFER ", round_id, " released=", ids.size())
	print("RESULT ", mode, " failures=", failures)
	quit(int(failures != 0))

func hits(source: Node) -> Array:
	return source.get_children().map(func(child): return child.call("kotlin_hits"))
