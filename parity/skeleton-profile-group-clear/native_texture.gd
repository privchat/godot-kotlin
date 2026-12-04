extends Node

func assign(profile: SkeletonProfile, group: int, texture: Texture2D) -> void:
	profile.set_texture(group, texture)
