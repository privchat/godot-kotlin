extends SceneTree
# P5-304 investigation probe (pure engine built-ins, no Kotlin).
# Only register_server / set_default_server are script-bound on the Manager.
# Proves: the creation callback never fires in-process; the active PhysicsServer2D
# stays the startup default; a duplicate name errors => the first registration stored.

var created := false

func _make_server() -> Object:
	created = true
	return PhysicsServer2DExtension.new()

func _init() -> void:
	PhysicsServer2DManager.register_server("KotlinCustomProbe", _make_server)
	var fired_on_register: bool = created
	PhysicsServer2DManager.set_default_server("KotlinCustomProbe", 1000)
	var fired_on_default: bool = created
	var rid: RID = PhysicsServer2D.body_create()
	var active_ok: bool = rid.is_valid()
	PhysicsServer2D.free_rid(rid)
	# Duplicate name must trip ERR_FAIL_COND(find_server_id != -1) => first was stored.
	PhysicsServer2DManager.register_server("KotlinCustomProbe", _make_server)
	print("P5304_CALLBACK fired_on_register=%s fired_on_default=%s active_ok=%s" % [fired_on_register, fired_on_default, active_ok])
	quit()