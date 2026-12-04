package test.project

import godot.api.SkeletonProfile
import godot.api.Texture2D
import godot.scripting.Node

class KotlinSkeletonProfileGroupClear : Node() {
    fun assign(profile: SkeletonProfile, group: Long, texture: Texture2D?) {
        profile.setTexture(group, texture)
    }
}
