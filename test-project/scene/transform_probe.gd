extends Node

# P5-329 — matrix 1.3 (2D/3D nodes and transform types) parity, run in BOTH the Kotlin project and the official C#
# reference project by parity/csharp_reference.py, which swaps res://scripts/transform_store.kt ->
# res://scripts/TransformStore.cs and compares every XFORM line.
#
# The C# baseline column said only "全", a document inference. The measurement pins what each language's typed
# transform surface actually reaches:
#   * C# emits every member as a property delegating to the generated accessor — `get => GetRotation();` /
#     `set => SetRotation(value);` (modules/mono/editor/bindings_generator.cpp:2792-2827), typed from the getter's
#     return (:2733) with real_t -> float (:3745-3757). The accessor ptrcalls, where float is marshalled as double
#     (:4812-4817). ONE channel per member.
#   * Kotlin's Node2D is SPLIT: position/rotation/scale/globalPosition are hand-written over a raw ptrcall
#     (godot/scripting/Node.kt -> godot/binding/NodeAccess.kt:371-408, :660-676), while eight more properties and
#     34 functions are generated over the Variant path. Node3D is entirely generated. XFORM_CHANNEL2D is the cell
#     that measures whether the two routes agree on the same engine value.
#
# There is no GDScript twin class here: the driver's OWN node reads are the language-neutral witness. Every
# engine-computed value (global position/rotation/scale, the local and global Transform2D/Transform3D, the degrees
# conversion, the float32 narrowing) is read in GDScript and handed IN, so no cell embeds a formula the two
# languages could evaluate differently. Write/readback cells use literals that are exact in float32 because both
# Node2D and Node3D cache rotation/scale/skew as members (scene/2d/node_2d.cpp:168-205,
# scene/3d/node_3d.cpp:788-826) instead of recomputing them from the matrix.
#
# Every cell below must hold in BOTH languages and increments `failures` when it does not.

const STORE_PATH := "res://scripts/transform_store.kt"

var failures := 0
var store_res = null
var store = null
var frame: Node2D = null
var frame3d: Node3D = null
var child3d: Node3D = null
var scratch: Node2D = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("XFORM_FAIL ", detail)

func _ready() -> void:
	print("XFORM_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load(STORE_PATH)
	_check(store_res != null, "the transform script resource did not load")
	if store_res == null:
		print("XFORM_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "transform_probe", failures)
		return
	# The store hangs under a TRANSFORMED parent so global != local, and the 3D subtree is built the same way.
	# Node3D.get_global_transform refuses outside the tree (scene/3d/node_3d.cpp:640-641), so both are added first.
	frame = Node2D.new()
	frame.name = "Frame"
	add_child(frame)
	frame.position = Vector2(100.0, 50.0)
	frame.rotation = 0.5
	frame.scale = Vector2(2.0, 3.0)
	store = Node2D.new()
	store.name = "Store"
	store.set_script(store_res)
	frame.add_child(store)
	frame3d = Node3D.new()
	frame3d.name = "Frame3D"
	add_child(frame3d)
	frame3d.position = Vector3(10.0, 20.0, 30.0)
	frame3d.rotation = Vector3(0.3, 0.4, 0.5)
	frame3d.scale = Vector3(2.0, 2.0, 2.0)
	child3d = Node3D.new()
	child3d.name = "Child3D"
	frame3d.add_child(child3d)
	scratch = Node2D.new()
	_local2d()
	_channel2d()
	_global2d()
	_transform2d()
	_skew2d()
	_write_global2d()
	_roundtrip2d()
	_local3d()
	_global3d()
	_transform3d()
	_roundtrip3d()
	_precision()
	frame.remove_child(store)
	store.free()
	frame.free()
	frame3d.free()
	scratch.free()
	print("XFORM_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "transform_probe", failures)

# --- 1.3 the hand-written local properties: write, read back, then the engine re-read (shared) ------------------
func _local2d() -> void:
	var pos := Vector2(7.5, -4.25)
	var rot := 0.25
	var size := Vector2(1.5, 0.5)
	var answer := str(store.call("kotlin_local2d", pos, rot, size))
	_check(answer == "pos=true rot=true scale=true",
		"the local 2D write/readback round trip failed: %s" % answer)
	_check(store.position == pos, "the engine's own position is %s want=%s" % [store.position, pos])
	_check(store.rotation == rot, "the engine's own rotation is %s want=%s" % [store.rotation, rot])
	_check(store.scale == size, "the engine's own scale is %s want=%s" % [store.scale, size])
	print("XFORM_LOCAL2D ", answer)

# --- 1.3 the channel cell: raw ptrcall property vs generated Variant method vs generated property (shared) ------
# In C# all three are the same ptrcall channel; in Kotlin the first is NodeAccess and the rest are EngineCall.
func _channel2d() -> void:
	var answer := str(store.call("kotlin_channel2d", store.rotation_degrees, store.global_rotation,
		store.global_scale))
	_check(answer == "rot=true pos=true scale=true gpos=true deg=true grot=true gscale=true",
		"the language's transform channels disagree with each other or with the engine: %s" % answer)
	print("XFORM_CHANNEL2D ", answer)

# --- 1.3 the global reads under a transformed parent (shared) ---------------------------------------------------
func _global2d() -> void:
	var answer := str(store.call("kotlin_global2d", store.global_position, store.global_rotation,
		store.global_scale))
	_check(answer == "pos=true rot=true scale=true",
		"the global 2D reads differ from the engine's own: %s" % answer)
	_check(store.global_position != store.position,
		"the parent transform did not separate global from local: %s" % store.global_position)
	print("XFORM_GLOBAL2D ", answer)

# --- 1.3 Transform2D as a whole, local and global (shared) ------------------------------------------------------
func _transform2d() -> void:
	var answer := str(store.call("kotlin_transform2d", store.transform, store.global_transform))
	_check(answer == "local=true global=true origin=true gorigin=true",
		"the Transform2D channel differs from the engine's own: %s" % answer)
	print("XFORM_TRANSFORM2D ", answer)

# --- 1.3 skew: a generated extension property in Kotlin, a plain property in C# (shared) ------------------------
func _skew2d() -> void:
	var answer := str(store.call("kotlin_skew2d", 0.25))
	_check(answer == "wrote=true restored=true changed=true",
		"the skew write/restore round trip failed: %s" % answer)
	_check(store.skew == 0.0, "the store left skew at %s want=0.0" % store.skew)
	print("XFORM_SKEW2D ", answer)

# --- 1.3 writing the global position moves the local one (shared) -----------------------------------------------
# Node2D::set_global_position is `parent->get_global_transform().affine_inverse().xform(p_pos)`
# (scene/2d/node_2d.cpp:298-307), so the LOCAL expectation is the engine's own inverse and is asserted exactly.
# The global readback is NOT exact in the engine: a GDScript-only witness (no Kotlin loaded) measured
# global_position=(250.0, 125.00000762939453125) for target=(250,125), i.e. one float32 ULP at 125.0, while the
# local comparison stayed exact. So the landing is checked within tolerance, and the exact engine-value witness is
# re-run afterwards through kotlin_global2d, which compares the language's read against GDScript's own bit for bit.
func _write_global2d() -> void:
	var target := Vector2(250.0, 125.0)
	var expected_local: Vector2 = frame.global_transform.affine_inverse() * target
	var answer := str(store.call("kotlin_write_global2d", target, expected_local))
	_check(answer == "local=true moved=true",
		"the global-position write did not land where the engine's own inverse says: %s" % answer)
	_check(store.position == expected_local,
		"the engine's own local position is %s want=%s" % [store.position, expected_local])
	_check(store.global_position.distance_to(target) < 1e-4,
		"the engine's own global position is %s want=%s" % [store.global_position, target])
	var readback := str(store.call("kotlin_global2d", store.global_position, store.global_rotation,
		store.global_scale))
	_check(readback == "pos=true rot=true scale=true",
		"the post-write global readback differs from the engine's own: %s" % readback)
	print("XFORM_WRITEGLOBAL2D ", answer, " readback=", readback)

# --- 1.3 toGlobal/toLocal round trip (shared) -------------------------------------------------------------------
func _roundtrip2d() -> void:
	var answer := str(store.call("kotlin_roundtrip2d", Vector2(3.0, -2.0)))
	_check(answer == "back=true moved=true", "the 2D toGlobal/toLocal round trip failed: %s" % answer)
	print("XFORM_ROUNDTRIP2D ", answer)

# --- 1.3 Node3D: entirely generated in Kotlin, all properties in C# (shared) ------------------------------------
func _local3d() -> void:
	var pos := Vector3(1.5, -2.25, 3.75)
	var rot := Vector3(0.125, 0.25, 0.375)
	var size := Vector3(1.5, 1.5, 1.5)
	var answer := str(store.call("kotlin_local3d", child3d, pos, rot, size))
	_check(answer == "pos=true rot=true scale=true chan=true",
		"the local 3D write/readback round trip failed: %s" % answer)
	_check(child3d.position == pos, "the engine's own 3D position is %s want=%s" % [child3d.position, pos])
	_check(child3d.rotation == rot, "the engine's own 3D rotation is %s want=%s" % [child3d.rotation, rot])
	_check(child3d.scale == size, "the engine's own 3D scale is %s want=%s" % [child3d.scale, size])
	print("XFORM_LOCAL3D ", answer)

# --- 1.3 the 3D global reads under a transformed parent (shared) ------------------------------------------------
func _global3d() -> void:
	var answer := str(store.call("kotlin_global3d", child3d, child3d.global_position, child3d.global_rotation))
	_check(answer == "pos=true rot=true chan=true",
		"the global 3D reads differ from the engine's own: %s" % answer)
	_check(child3d.global_position != child3d.position,
		"the 3D parent transform did not separate global from local: %s" % child3d.global_position)
	print("XFORM_GLOBAL3D ", answer)

# --- 1.3 Transform3D as a whole, local and global (shared) ------------------------------------------------------
func _transform3d() -> void:
	var answer := str(store.call("kotlin_transform3d", child3d, child3d.transform, child3d.global_transform))
	_check(answer == "local=true global=true origin=true gorigin=true",
		"the Transform3D channel differs from the engine's own: %s" % answer)
	print("XFORM_TRANSFORM3D ", answer)

# --- 1.3 the 3D toGlobal/toLocal round trip (shared) ------------------------------------------------------------
func _roundtrip3d() -> void:
	var answer := str(store.call("kotlin_roundtrip3d", child3d, Vector3(1.0, 2.0, 3.0)))
	_check(answer == "back=true moved=true", "the 3D toGlobal/toLocal round trip failed: %s" % answer)
	print("XFORM_ROUNDTRIP3D ", answer)

# --- 1.3 the float32 storage cell: Kotlin Double and C# float must land on the same narrowed value (shared) -----
# The expectation is what GDScript itself read back from a scratch node after writing the same literals, so it is
# the engine's float32 answer and not either language's rounding.
func _precision() -> void:
	scratch.position = Vector2(0.1, 0.2)
	scratch.rotation = 0.1
	var answer := str(store.call("kotlin_precision", scratch.position, scratch.rotation))
	_check(answer == "pos=true rot=true narrowed=true",
		"the float32 narrowing differs between the language and the engine: %s" % answer)
	print("XFORM_PRECISION ", answer)