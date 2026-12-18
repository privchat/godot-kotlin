extends SceneTree

func _initialize():
	var classes := ClassDB.get_inheriters_from_class("ScriptEditorBase")
	classes.sort()
	print("BASE exists=", ClassDB.class_exists("ScriptEditorBase"), " constructible=", ClassDB.can_instantiate("ScriptEditorBase"))
	for id in classes:
		print("TAB ", id, " constructible=", ClassDB.can_instantiate(id))
	for method in ClassDB.class_get_method_list("ScriptEditor", true):
		print("METHOD ", method.name)
	quit()
