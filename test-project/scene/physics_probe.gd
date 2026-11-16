extends Node

# P5-335 — matrix 1.6 (物理) parity, run in BOTH the Kotlin project and the official C# reference project by
# parity/csharp_reference.py, which swaps res://scripts/physics_store.kt -> res://scripts/PhysicsStore.cs and
# compares every PHYS_ line.
#
# The row's C# criterion column said "信号参数为对象的引擎声明信号已能接收（S 组测非物理信号）；物理信号实测缺".
# The second half is STALE: the shared game_probe already MEASURED Area2D.body_entered receiving an object
# parameter (entered=Runner) and Area3D.body_entered (entered=Faller) on this same harness
# (logs/qoder-parity/p5334-csharp-reference.json). This driver turns that one-off witness into the row's own
# four-signal cell, and adds the surfaces the census pinned
# (logs/qoder-parity/p5335-inventory.log, 29 classes / 951 generated + 108 skipped members / 719 Kotlin funs
# == 719 C# engine-method names, 34 engine-declared signals, 16 nested enums in three shapes: 11 Enum-suffixed,
# 1 renamed without a suffix — RigidBody2D.CCDMode -> C# CcdMode — and 4 unchanged):
#   * PHYS_SIGNALS_2D / PHYS_SIGNALS_3D — Area2D/Area3D receive body_entered, body_exited, area_entered and
#     area_exited with the parameter OBJECT a script language can use: the handler captures the collider, and
#     the store answers a TYPED read of it (CollisionObject2D/CollisionObject3D class name, liveness and
#     collision_layer) against the engine's own answer for the same object.
#   * PHYS_SLIDE / PHYS_SLIDE3D — CharacterBody2D/3D.move_and_slide() is synchronous (it advances by the physics
#     delta itself), so one call from a resting pose reaches the floor: is_on_floor, is_on_wall,
#     get_slide_collision_count(0), get_slide_collision(0)'s collider class and upward normal, and the zeroed
#     vertical velocity. No engine float enters a criterion: the normal is answered as a boolean on both sides —
#     y < -0.9 in 2D (the 2D Y axis points DOWN, so an upward normal is negative y) and y > 0.9 in 3D.
#   * PHYS_ACCESSORS — eight physics properties round-trip through the engine's real property channel:
#     collision_layer/collision_mask/monitoring/monitorable on Area2D and gravity_scale/freeze/lock_rotation/
#     sleeping on RigidBody2D, set and read back in one synchronous cell.
#   * PHYS_MATERIAL — PhysicsMaterial.friction/bounce use float32-exact values (0.5, 0.25), so the equality the
#     cell asserts is exact on both sides; absorbent/rough and the 2D/3D override identity are booleans.
#   * PHYS_ENUM — nine nested-enum constants print their ENGINE integers under the ENGINE names, one from each
#     measured shape (Area2D.SpaceOverride unchanged, RigidBody2D.FreezeModeEnum suffixed, RigidBody2D.CcdMode
#     renamed), so no cell embeds a language-specific spelling.
#
# Headless facts this driver depends on: Area2D/Area3D monitoring flushes during the physics step, so every
# signal cell waits three physics frames before reading its counters and moves the collider out before waiting
# for the exited half (freeing a node does NOT deliver exited, so the counters are captured before teardown).
# The slide cell places the floor's top face at y=0 and the slider's bottom face 6 px above it, so the 16.7 px
# a 1000 px/s step advances is guaranteed to contact.

const STORE_PATH := "res://scripts/physics_store.kt"

var failures := 0
var store: Node = null

var sig_body_entered := 0
var sig_body_exited := 0
var sig_area_entered := 0
var sig_area_exited := 0
var last_body: Node = null
var last_area: Node = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHYS_FAIL ", detail)

func _same(answer: String, expected: String, label: String) -> void:
	_check(answer == expected, "%s: got %s want %s" % [label, answer, expected])

func _on_body_entered(b: Node) -> void:
	sig_body_entered += 1
	last_body = b

func _on_body_exited(b: Node) -> void:
	sig_body_exited += 1

func _on_area_entered(a: Node) -> void:
	sig_area_entered += 1
	last_area = a

func _on_area_exited(a: Node) -> void:
	sig_area_exited += 1

func _ready() -> void:
	print("PHYS_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var store_res = load(STORE_PATH)
	_check(store_res != null, "the physics script resource did not load")
	if store_res == null:
		print("PHYS_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "physics_probe", failures)
		return
	store = Node.new()
	store.name = "Store"
	store.set_script(store_res)
	add_child(store)
	await get_tree().process_frame
	await _signals_2d()
	await _signals_3d()
	_slide()
	await _slide3d()
	_accessors()
	_material()
	_enum()
	remove_child(store)
	store.free()
	print("PHYS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "physics_probe", failures)

# --- shared rigs -----------------------------------------------------------------------------------------------
func _shape2d(parent: Node, size: Vector2) -> void:
	var cs := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = size
	cs.shape = rect
	parent.add_child(cs)

func _shape3d(parent: Node, size: Vector3) -> void:
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	cs.shape = box
	parent.add_child(cs)

func _wait_frames(n: int) -> void:
	for i in n:
		await get_tree().physics_frame

# --- 1.6 the Area2D signal family, object parameters included ---------------------------------------------------
func _signals_2d() -> void:
	sig_body_entered = 0
	sig_body_exited = 0
	sig_area_entered = 0
	sig_area_exited = 0
	last_body = null
	last_area = null
	var a1 := Area2D.new()
	a1.name = "Area1"
	_shape2d(a1, Vector2(20, 20))
	var a2 := Area2D.new()
	a2.name = "Area2"
	_shape2d(a2, Vector2(20, 20))
	var b := StaticBody2D.new()
	b.name = "Body"
	_shape2d(b, Vector2(20, 20))
	add_child(a1)
	add_child(a2)
	add_child(b)
	a1.body_entered.connect(_on_body_entered)
	a1.body_exited.connect(_on_body_exited)
	a1.area_entered.connect(_on_area_entered)
	a1.area_exited.connect(_on_area_exited)
	await _wait_frames(3)
	_check(last_body != null, "2D: body_entered never fired, so the object parameter was never captured")
	_check(last_area != null, "2D: area_entered never fired, so the area object was never captured")
	var body_cls := last_body.get_class() if last_body != null else "?"
	var body_layer: int = last_body.get("collision_layer") if last_body != null else -1
	var area_cls := last_area.get_class() if last_area != null else "?"
	var typed := str(store.call("kotlin_signal_object", last_body)) if last_body != null else "none"
	var typed_expected := "cls=%s alive=%s layer=%d" % [body_cls, is_instance_valid(last_body), body_layer]
	b.position = Vector2(2000, 0)
	await _wait_frames(3)
	(a2 as Area2D).position = Vector2(2000, 0)
	await _wait_frames(3)
	var expected := "body=%s entered=%d exited=%d area=%s ain=%d aout=%d" % [
		body_cls, sig_body_entered, sig_body_exited, area_cls, sig_area_entered, sig_area_exited]
	var answer := str(store.call("kotlin_signals_2d", body_cls, sig_body_entered, sig_body_exited,
		area_cls, sig_area_entered, sig_area_exited))
	a1.free()
	a2.free()
	b.free()
	_same(answer, expected, "the Area2D signal family differs from the engine's own")
	_same(typed, typed_expected, "the 2D signal object parameter the store read differs from the engine's own")
	print("PHYS_SIGNALS_2D ", answer, " typed=", typed)

# --- 1.6 the Area3D signal family, object parameters included ---------------------------------------------------
func _signals_3d() -> void:
	sig_body_entered = 0
	sig_body_exited = 0
	sig_area_entered = 0
	sig_area_exited = 0
	last_body = null
	last_area = null
	var a1 := Area3D.new()
	a1.name = "Area1"
	_shape3d(a1, Vector3(20, 20, 20))
	var a2 := Area3D.new()
	a2.name = "Area2"
	_shape3d(a2, Vector3(20, 20, 20))
	var b := StaticBody3D.new()
	b.name = "Body"
	_shape3d(b, Vector3(20, 20, 20))
	add_child(a1)
	add_child(a2)
	add_child(b)
	a1.body_entered.connect(_on_body_entered)
	a1.body_exited.connect(_on_body_exited)
	a1.area_entered.connect(_on_area_entered)
	a1.area_exited.connect(_on_area_exited)
	await _wait_frames(3)
	_check(last_body != null, "3D: body_entered never fired, so the object parameter was never captured")
	_check(last_area != null, "3D: area_entered never fired, so the area object was never captured")
	var body_cls := last_body.get_class() if last_body != null else "?"
	var body_layer: int = last_body.get("collision_layer") if last_body != null else -1
	var area_cls := last_area.get_class() if last_area != null else "?"
	var typed := str(store.call("kotlin_signal_object_3d", last_body)) if last_body != null else "none"
	var typed_expected := "cls=%s alive=%s layer=%d" % [body_cls, is_instance_valid(last_body), body_layer]
	b.position = Vector3(2000, 0, 0)
	await _wait_frames(3)
	(a2 as Area3D).position = Vector3(2000, 0, 0)
	await _wait_frames(3)
	var expected := "body=%s entered=%d exited=%d area=%s ain=%d aout=%d" % [
		body_cls, sig_body_entered, sig_body_exited, area_cls, sig_area_entered, sig_area_exited]
	var answer := str(store.call("kotlin_signals_3d", body_cls, sig_body_entered, sig_body_exited,
		area_cls, sig_area_entered, sig_area_exited))
	a1.free()
	a2.free()
	b.free()
	_same(answer, expected, "the Area3D signal family differs from the engine's own")
	_same(typed, typed_expected, "the 3D signal object parameter the store read differs from the engine's own")
	print("PHYS_SIGNALS_3D ", answer, " typed=", typed)

# --- 1.6 CharacterBody2D.move_and_slide, synchronous ------------------------------------------------------------
func _slide() -> void:
	var body := CharacterBody2D.new()
	body.name = "Slider"
	body.position = Vector2(0, -10)
	_shape2d(body, Vector2(8, 8))
	var floor := StaticBody2D.new()
	floor.name = "Floor"
	floor.position = Vector2(0, 4)
	_shape2d(floor, Vector2(40, 8))
	add_child(body)
	add_child(floor)
	body.velocity = Vector2(0, 1000)
	body.move_and_slide()
	var on_floor := body.is_on_floor()
	var on_wall := body.is_on_wall()
	var count := body.get_slide_collision_count()
	var collider := "?"
	var up := false
	if count > 0:
		var col := body.get_slide_collision(0)
		collider = col.get_collider().get_class()
		up = col.get_normal().y < -0.9
	var vyzero := body.velocity.y == 0.0
	var expected := "floor=%s wall=%s count=%d collider=%s up=%s vyzero=%s" % [
		on_floor, on_wall, count, collider, up, vyzero]
	body.free()
	floor.free()
	var answer := str(store.call("kotlin_slide", on_floor, on_wall, count, collider, up, vyzero))
	_same(answer, expected, "move_and_slide differs from the engine's own")
	print("PHYS_SLIDE ", answer)

# --- 1.6 CharacterBody3D.move_and_slide, synchronous; 3D Y points UP, so the upward normal is +y -----------------
func _slide3d() -> void:
	var body := CharacterBody3D.new()
	body.name = "Slider3D"
	body.position = Vector3(0, 10, 0)
	_shape3d(body, Vector3(8, 8, 8))
	var floor := StaticBody3D.new()
	floor.name = "Floor3D"
	floor.position = Vector3(0, -4, 0)
	_shape3d(floor, Vector3(40, 8, 40))
	add_child(body)
	add_child(floor)
	body.velocity = Vector3(0, -1000, 0)
	body.move_and_slide()
	var on_floor := body.is_on_floor()
	var on_wall := body.is_on_wall()
	var count := body.get_slide_collision_count()
	var collider := "?"
	var up := false
	if count > 0:
		var col := body.get_slide_collision(0)
		collider = col.get_collider().get_class()
		up = col.get_normal().y > 0.9
	var vyzero := body.velocity.y == 0.0
	var expected := "floor=%s wall=%s count=%d collider=%s up=%s vyzero=%s" % [
		on_floor, on_wall, count, collider, up, vyzero]
	body.free()
	floor.free()
	var answer := str(store.call("kotlin_slide", on_floor, on_wall, count, collider, up, vyzero))
	_same(answer, expected, "move_and_slide 3D differs from the engine's own")
	print("PHYS_SLIDE3D ", answer)

# --- 1.8 eight physics properties round-trip through the engine's property channel -------------------------------
func _accessors() -> void:
	var a := Area2D.new()
	a.name = "AccessorArea"
	_shape2d(a, Vector2(10, 10))
	var rb := RigidBody2D.new()
	rb.name = "AccessorBody"
	_shape2d(rb, Vector2(10, 10))
	add_child(a)
	add_child(rb)
	a.collision_layer = 5
	a.collision_mask = 9
	a.monitoring = false
	a.monitoring = true
	a.monitorable = false
	a.monitorable = true
	rb.gravity_scale = 2.5
	rb.freeze = true
	rb.lock_rotation = true
	rb.sleeping = true
	var layer := a.collision_layer
	var mask := a.collision_mask
	var monitoring := a.monitoring
	var monitorable := a.monitorable
	var gravity := rb.gravity_scale
	var freeze := rb.freeze
	var lock := rb.lock_rotation
	var sleeping := rb.sleeping
	var expected := "layer=%d mask=%d monitoring=%s monitorable=%s gravity=%s freeze=%s lock=%s sleeping=%s" % [
		layer, mask, monitoring, monitorable, gravity == 2.5, freeze, lock, sleeping]
	a.free()
	rb.free()
	var answer := str(store.call("kotlin_accessors", layer, mask, monitoring, monitorable,
		gravity, freeze, lock, sleeping))
	_same(answer, expected, "the physics property round-trip differs from the engine's own")
	print("PHYS_ACCESSORS ", answer)

# --- 1.6 PhysicsMaterial and the 2D/3D override channel ----------------------------------------------------------
func _material() -> void:
	var m := PhysicsMaterial.new()
	m.friction = 0.5
	m.bounce = 0.25
	m.absorbent = true
	m.rough = true
	var sb := StaticBody2D.new()
	sb.name = "MatBody"
	_shape2d(sb, Vector2(10, 10))
	var sb3 := StaticBody3D.new()
	sb3.name = "MatBody3D"
	_shape3d(sb3, Vector3(10, 10, 10))
	add_child(sb)
	add_child(sb3)
	sb.physics_material_override = m
	sb3.physics_material_override = m
	var ov2d := sb.physics_material_override == m
	var ov3d := sb3.physics_material_override == m
	var indirect := sb.physics_material_override.friction == 0.5
	var expected := "friction=%s bounce=%s absorbent=%s rough=%s ov2d=%s ov3d=%s indirect=%s" % [
		m.friction == 0.5, m.bounce == 0.25, m.absorbent, m.rough, ov2d, ov3d, indirect]
	sb.free()
	sb3.free()
	var answer := str(store.call("kotlin_material", m.friction, m.bounce, m.absorbent, m.rough,
		ov2d, ov3d, indirect))
	_same(answer, expected, "PhysicsMaterial differs from the engine's own")
	print("PHYS_MATERIAL ", answer)

# --- 1.6 the family's nested enums, one from each measured shape, under their ENGINE integers ---------------------
func _enum() -> void:
	var expected := "space=%d freeze=%d ccd=%d damp=%d com=%d disable=%d motion=%d platform=%d build=%d" % [
		Area2D.SPACE_OVERRIDE_REPLACE, RigidBody2D.FREEZE_MODE_STATIC, RigidBody2D.CCD_MODE_CAST_RAY,
		RigidBody2D.DAMP_MODE_COMBINE, RigidBody2D.CENTER_OF_MASS_MODE_AUTO, CollisionObject2D.DISABLE_MODE_REMOVE,
		CharacterBody2D.MOTION_MODE_GROUNDED, CharacterBody2D.PLATFORM_ON_LEAVE_ADD_VELOCITY,
		CollisionPolygon2D.BUILD_SOLIDS]
	var answer := str(store.call("kotlin_enum", Area2D.SPACE_OVERRIDE_REPLACE, RigidBody2D.FREEZE_MODE_STATIC,
		RigidBody2D.CCD_MODE_CAST_RAY, RigidBody2D.DAMP_MODE_COMBINE, RigidBody2D.CENTER_OF_MASS_MODE_AUTO,
		CollisionObject2D.DISABLE_MODE_REMOVE, CharacterBody2D.MOTION_MODE_GROUNDED,
		CharacterBody2D.PLATFORM_ON_LEAVE_ADD_VELOCITY, CollisionPolygon2D.BUILD_SOLIDS))
	_same(answer, expected, "the physics enum constants differ from the engine's own")
	print("PHYS_ENUM ", answer)
