extends Node

# Phase 1B acceptance driver: the six cases that decide whether the Kotlin/Native binding
# architecture holds. Prints PHASE1B_* lines and quits non-zero on the first failure.

var failures := 0

func _ready() -> void:
	print("PHASE1B_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	_b1_node2d_tree()
	_b2_refcounted()
	_b3_sprite2d()
	await _b4_signal()
	await _b5_lifecycle()
	await _b6_stress()
	_b7_reload()
	print("PHASE1B_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _fail(case: String, detail: String) -> void:
	failures += 1
	print("PHASE1B_FAIL ", case, ": ", detail)

func _b1_node2d_tree() -> void:
	if not ClassDB.class_exists("NativeNode2D"):
		_fail("B1", "NativeNode2D not registered")
		return
	var node = NativeNode2D.new()
	add_child(node)
	var log := node.notification_log()
	print("PHASE1B_B1_LOG=", log)
	# The engine sends CanvasItem/Node2D internal notifications too, so assert the ordering that
	# matters: POSTINITIALIZE (0, sent by our create_instance) precedes ENTER_TREE (10), which
	# precedes READY (13).
	var parts := log.split(",")
	var enter_index := parts.find("10")
	var ready_index := parts.find("13")
	if parts.is_empty() or parts[0] != "0" or enter_index < 0 or ready_index < 0 or enter_index > ready_index:
		_fail("B1", "notification order wrong: %s" % log)
	if node.get_class() != "NativeNode2D":
		_fail("B1", "get_class() returned " + node.get_class())
	if not node is Node2D:
		_fail("B1", "instance is not a Node2D")
	node.free()
	print("PHASE1B_B1_DONE")

func _b2_refcounted() -> void:
	if not ClassDB.class_exists("NativeCounter"):
		_fail("B2", "NativeCounter not registered")
		return
	var probe = NativeCounter.new()
	var created_before: int = probe.created()
	var freed_before: int = probe.freed()

	var c = NativeCounter.new()
	print("PHASE1B_B2_CLASS=", c.get_class(), " IS_REF_COUNTED=", c is RefCounted)
	print("PHASE1B_B2_REFCOUNT_HELD=", c.get_reference_count())
	c.bump()
	c.bump()
	c.bump()
	print("PHASE1B_B2_VALUE=", c.value())
	if c.value() != 3:
		_fail("B2", "value()=%d after 3 bumps" % c.value())
	var refs_held: int = c.refs()
	c = null
	var refs_after: int = probe.unrefs()
	print("PHASE1B_B2_REFS_HELD=", refs_held, " UNREFS_AFTER=", refs_after)
	if probe.freed() != freed_before + 1:
		_fail("B2", "instance was not freed when the last reference dropped (freed=%d)" % probe.freed())
	if probe.created() != created_before + 1:
		_fail("B2", "unexpected create count %d (expected %d)" % [probe.created(), created_before + 1])
	print("PHASE1B_B2_FREED_DELTA=", probe.freed() - freed_before)
	print("PHASE1B_B2_DONE")

func _b3_sprite2d() -> void:
	if not ClassDB.class_exists("NativeSprite"):
		_fail("B3", "NativeSprite not registered")
		return
	var sprite = NativeSprite.new()
	sprite.label = "kotlin-owned"
	print("PHASE1B_B3_LABEL=", sprite.label)
	if sprite.label != "kotlin-owned":
		_fail("B3", "extension property round-trip gave '%s'" % sprite.label)
	if not sprite.has_label():
		_fail("B3", "has_label() false after assignment")
	# Engine-inherited properties must still route to the native setter, not to us.
	sprite.hframes = 8
	sprite.frame = 5
	sprite.position = Vector2(30, 40)
	sprite.centered = false
	print("PHASE1B_B3_FRAME=", sprite.frame, " POS=", sprite.position, " CENTERED=", sprite.centered)
	if sprite.frame != 5 or sprite.position != Vector2(30, 40) or sprite.centered:
		_fail("B3", "engine property round-trip broken")
	var listed := false
	for property in sprite.get_property_list():
		if property.name == "label":
			listed = true
	if not listed:
		_fail("B3", "label missing from get_property_list()")
	sprite.free()
	print("PHASE1B_B3_DONE")

func _b4_signal() -> void:
	var node = NativeNode2D.new()
	add_child(node)
	node.reset()
	# SceneTree.process_frame is deterministic: one emission per frame. A wall-clock Timer was used
	# first and produced hits=1 in headless, which measured the harness rather than the binding.
	var tree := get_tree()
	var before: int = node.signal_hits()
	tree.process_frame.connect(node.on_signal)
	for i in 6:
		await tree.process_frame
	var hits: int = node.signal_hits() - before
	print("PHASE1B_B4_HITS=", hits)
	if hits < 5:
		_fail("B4", "signal never reached Kotlin callback (hits=%d over 6 frames)" % hits)
	tree.process_frame.disconnect(node.on_signal)
	node.reset()
	for i in 4:
		await tree.process_frame
	var hits_after_disconnect: int = node.signal_hits()
	print("PHASE1B_B4_HITS_AFTER_DISCONNECT=", hits_after_disconnect)
	if hits_after_disconnect != 0:
		_fail("B4", "callback still firing after disconnect")
	# A second, engine-driven signal source: the Timer fires from its own notification path.
	var timer := Timer.new()
	timer.wait_time = 0.01
	timer.one_shot = false
	add_child(timer)
	timer.timeout.connect(node.on_signal)
	timer.start()
	for i in 200:
		await tree.process_frame
		if node.signal_hits() >= 1:
			break
	timer.stop()
	var timer_hits: int = node.signal_hits()
	print("PHASE1B_B4_TIMER_HITS=", timer_hits)
	if timer_hits < 1:
		_fail("B4", "Timer.timeout did not reach Kotlin callback")
	timer.timeout.disconnect(node.on_signal)
	timer.free()
	node.free()
	print("PHASE1B_B4_DONE")

func _b5_lifecycle() -> void:
	var node = NativeNode2D.new()
	add_child(node)
	node.reset()
	node.set_process(true)
	for i in 6:
		await get_tree().process_frame
	var ticks: int = node.process_ticks()
	print("PHASE1B_B5_TICKS=", ticks)
	if ticks < 5:
		_fail("B5", "_process notifications did not arrive (ticks=%d)" % ticks)
	remove_child(node)
	var log_after_removal := node.notification_log()
	print("PHASE1B_B5_LOG_AFTER_REMOVAL=", log_after_removal)
	if not log_after_removal.contains(",11"):
		_fail("B5", "EXIT_TREE (11) missing after remove_child")
	var ticks_at_removal: int = node.process_ticks()
	add_child(node)
	for i in 4:
		await get_tree().process_frame
	var ticks_final: int = node.process_ticks()
	print("PHASE1B_B5_TICKS_FINAL=", ticks_final, " RESUMED=", ticks_final > ticks_at_removal)
	node.free()
	print("PHASE1B_B5_DONE")

func _b6_batch() -> void:
	var nodes := []
	for i in 2000:
		var node = NativeNode2D.new()
		node.set_process(false)
		nodes.append(node)
	for i in 2000:
		var sprite = NativeSprite.new()
		sprite.label = "stress-%d" % i
		sprite.free()
	for i in 2000:
		var counter = NativeCounter.new()
		counter.bump()
	for node in nodes:
		node.free()

func _b6_stress() -> void:
	# Probes are created first so their own construction lands in the baseline; each class then
	# reports create/free deltas that must match exactly, since every instance is dropped.
	var nodeProbe = NativeNode2D.new()
	var spriteProbe = NativeSprite.new()
	var probe = NativeCounter.new()
	probe.collect_garbage()
	await get_tree().process_frame

	var nodeCreated0: int = nodeProbe.created()
	var nodeFreed0: int = nodeProbe.freed()
	var spriteCreated0: int = spriteProbe.created()
	var spriteFreed0: int = spriteProbe.freed()
	var created0: int = probe.created()
	var freed0: int = probe.freed()
	var mem0 := OS.get_static_memory_usage()
	var heap0: int = probe.gc_heap_bytes()
	var stable0: int = probe.gc_stable_refs()

	_b6_batch()
	var mem1 := OS.get_static_memory_usage()
	var heapA: int = probe.gc_heap_bytes()
	_b6_batch()
	var mem2 := OS.get_static_memory_usage()
	var heapB: int = probe.gc_heap_bytes()
	_b6_batch()
	var mem3 := OS.get_static_memory_usage()
	var heapC: int = probe.gc_heap_bytes()

	probe.collect_garbage()
	await get_tree().process_frame
	var heap1: int = probe.gc_heap_bytes()
	var stable1: int = probe.gc_stable_refs()
	var mem4 := OS.get_static_memory_usage()

	var batch1: int = mem1 - mem0
	var batch2: int = mem2 - mem1
	var batch3: int = mem3 - mem2
	print("PHASE1B_B6_BATCH1_DELTA=", batch1, " BATCH2_DELTA=", batch2, " BATCH3_DELTA=", batch3)
	print("PHASE1B_B6_MEM_AFTER_GC=", mem4 - mem3, " MEM_NET=", mem4 - mem0)
	print("PHASE1B_B6_KN_HEAP_BEFORE=", heap0, " B1=", heapA, " B2=", heapB, " B3=", heapC)
	print("PHASE1B_B6_KN_HEAP_AFTER_GC=", heap1, " DELTA=", heap1 - heap0)
	print("PHASE1B_B6_STABLE_REFS_BEFORE=", stable0, " AFTER=", stable1, " DELTA=", stable1 - stable0)
	print("PHASE1B_B6_GC_EPOCH=", probe.gc_epoch(), " MARKED=", probe.gc_marked_count())

	var nodeCreated := nodeProbe.created() - nodeCreated0
	var nodeFreed := nodeProbe.freed() - nodeFreed0
	var spriteCreated := spriteProbe.created() - spriteCreated0
	var spriteFreed := spriteProbe.freed() - spriteFreed0
	var counterCreated := probe.created() - created0
	var counterFreed := probe.freed() - freed0
	print("PHASE1B_B6_NODES=", nodeCreated, "/", nodeFreed, " SPRITES=", spriteCreated, "/", spriteFreed,
		" COUNTERS=", counterCreated, "/", counterFreed)
	if nodeCreated != nodeFreed:
		_fail("B6", "NativeNode2D leaked %d of %d instances" % [nodeCreated - nodeFreed, nodeCreated])
	if spriteCreated != spriteFreed:
		_fail("B6", "NativeSprite leaked %d of %d instances" % [spriteCreated - spriteFreed, spriteCreated])
	if counterCreated != counterFreed:
		_fail("B6", "NativeCounter leaked %d of %d instances" % [counterCreated - counterFreed, counterCreated])
	# A live StableRef leak grows with every batch; GC lag does not, because the heap figure is
	# read after an explicit full cycle. 4 probes + call slots are the legitimate floor.
	if stable1 - stable0 > 100:
		_fail("B6", "StableRef count grew by %d across 18000 create/free cycles" % (stable1 - stable0))
	if batch2 > batch1 and batch1 > 0:
		_fail("B6", "second batch grew more memory (%d) than the first (%d) — growth is unbounded" % [batch2, batch1])
	if batch3 > batch1 and batch1 > 0:
		_fail("B6", "third batch grew more memory (%d) than the first (%d)" % [batch3, batch1])
	nodeProbe.free()
	spriteProbe.free()
	probe = null
	print("PHASE1B_B6_DONE")

func _b7_reload() -> void:
	# Not one of the six mandated cases. It exists because unregisterNativeClass now frees the
	# nativeHeap storage behind each registration, and that release path otherwise runs exactly
	# once, at shutdown, where a mistake would be invisible. B1-B6 have freed every instance.
	# The two calls are separate so ClassDB can be read between them.
	var hello = NativeHello.new()
	print("PHASE1B_B7_BEFORE_EXISTS=", ClassDB.class_exists("NativeNode2D"),
		" CAN=", ClassDB.can_instantiate("NativeNode2D"))
	hello.phase1b_unregister()
	print("PHASE1B_B7_AFTER_UNREG_EXISTS=", ClassDB.class_exists("NativeNode2D"),
		" CAN=", ClassDB.can_instantiate("NativeNode2D"))
	hello.phase1b_register()
	print("PHASE1B_B7_AFTER_REG_EXISTS=", ClassDB.class_exists("NativeNode2D"),
		" CAN=", ClassDB.can_instantiate("NativeNode2D"))
	hello.free()
	var node = NativeNode2D.new()
	if node == null:
		# Recorded, not failed: the six-case gate is B1-B6. This is an M2 constraint, because it
		# means in-process class re-registration is not a usable reload mechanism.
		print("PHASE1B_B7_VERDICT=class is listed but not instantiable after re-registration")
		print("PHASE1B_B7_DONE")
		return
	add_child(node)
	var sprite = NativeSprite.new()
	sprite.label = "after-reload"
	var counter = NativeCounter.new()
	counter.bump()
	print("PHASE1B_B7_CLASS=", node.get_class(), " LABEL=", sprite.label, " VALUE=", counter.value())
	if node.get_class() != "NativeNode2D" or sprite.label != "after-reload" or counter.value() != 1:
		_fail("B7", "classes behave differently after re-registration")
	node.free()
	sprite.free()
	counter = null
	print("PHASE1B_B7_VERDICT=ok")
	print("PHASE1B_B7_DONE")
