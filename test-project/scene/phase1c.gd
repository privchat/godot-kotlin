extends Node

# M2 spike 1 acceptance driver: does a Kotlin-implemented script language survive the whole
# lifecycle the engine owns — register, enumerate, engine-side virtual calls, duplicate rejection,
# and clean shutdown? Prints PHASE1C_* lines and quits non-zero on the first failure.
#
# The decisive part is not `probe_state` echoing our own strings back: the engine reads the language
# name/type/extension through `_get_name`/`_get_type`/`_get_extension` and compares them against the
# languages already in ScriptServer, so `probe_duplicate_register`'s return code tells us whether the
# values the engine received are the values we intended.

var failures := 0

func _ready() -> void:
	print("PHASE1C_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var base_count := Engine.get_script_language_count()
	print("PHASE1C_LANGUAGE_COUNT_BASE=", base_count)

	_s1a_class()
	var lang = _find_language("KotlinScriptLanguage")
	if lang == null:
		_fail("S1-a", "KotlinScriptLanguage is not enumerated by Engine.get_script_language()")
		_finish()
		return
	if not lang.has_method("probe_state"):
		_fail("S1-a", "language object has no probe_state")
		_finish()
		return

	var state: String = lang.probe_state()
	print("PHASE1C_STATE=", state)
	_check(state.contains("register_error=0"), "S1-a", "register_error missing or non-zero: %s" % state)
	# The engine's own register_language() reads the three name virtuals; nothing in Kotlin calls them.
	for key in ["name_calls=", "type_calls=", "ext_calls=", "init="]:
		_check(_counter(state, key) >= 1.0, "S1-b", "engine never called the %s virtual: %s" % [key, state])
	_check(_counter(state, "null_instance=") == 0.0, "S1-b", "a virtual arrived with a null instance pointer")

	# S1-d + value correctness: both language objects below answer with the same base names, so the
	# engine must reject the second; after the first switches to Alt names it must accept it.
	var dup_same: int = lang.probe_duplicate_register()
	print("PHASE1C_DUP_BASE_NAMES=", dup_same, " expected=", Error.ERR_ALREADY_EXISTS)
	_check(dup_same == Error.ERR_ALREADY_EXISTS, "S1-d", "duplicate names were not rejected (%d)" % dup_same)

	var switched: bool = lang.probe_switch_names()
	print("PHASE1C_SWITCHED=", switched)
	_check(switched, "S1-b", "probe_switch_names did not report the flipped state")
	var state_alt: String = lang.probe_state()
	print("PHASE1C_STATE_ALT=", state_alt)
	_check(state_alt.contains("name=KotlinAlt"), "S1-b", "Kotlin state not live: %s" % state_alt)

	var dup_alt: int = lang.probe_duplicate_register()
	print("PHASE1C_DUP_AFTER_SWITCH=", dup_alt, " expected=", Error.OK)
	_check(dup_alt == Error.OK, "S1-d", "distinct names were not accepted (%d)" % dup_alt)

	lang.probe_switch_names()
	var count_after := Engine.get_script_language_count()
	print("PHASE1C_LANGUAGE_COUNT_AFTER=", count_after)
	_check(count_after == base_count, "S1-d", "probe leaked a language into the list")

	_check(ClassDB.class_exists("KotlinScriptLanguage"), "S1-a", "class disappeared")
	print("PHASE1C_STATE_FINAL=", lang.probe_state())
	_finish()

func _finish() -> void:
	print("PHASE1C_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _fail(case: String, detail: String) -> void:
	failures += 1
	print("PHASE1C_FAIL ", case, ": ", detail)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		_fail(case, detail)

func _s1a_class() -> void:
	_check(ClassDB.class_exists("KotlinScriptLanguage"), "S1-a", "class not registered")
	if ClassDB.class_exists("KotlinScriptLanguage"):
		print("PHASE1C_PARENT=", ClassDB.get_parent_class("KotlinScriptLanguage"))
		_check(ClassDB.get_parent_class("KotlinScriptLanguage") == "ScriptLanguageExtension",
			"S1-a", "wrong parent class")
		_check(ClassDB.is_parent_class("KotlinScriptLanguage", "ScriptLanguage"),
			"S1-a", "not a ScriptLanguage")

func _find_language(class_name_: String):
	for i in Engine.get_script_language_count():
		var lang = Engine.get_script_language(i)
		if lang != null and is_instance_valid(lang) and lang.get_class() == class_name_:
			print("PHASE1C_ENUMERATED index=", i, " class=", lang.get_class())
			return lang
	return null

# `probe_state` is "name=Kotlin ... init=3 ..."; pull the integer out of one key.
func _counter(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	var word := rest.split(" ")[0]
	return float(word)
