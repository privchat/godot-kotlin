extends Node

func assign(tree: SceneTree, path: NodePath, api: MultiplayerAPI) -> void:
	tree.set_multiplayer(api, path)
