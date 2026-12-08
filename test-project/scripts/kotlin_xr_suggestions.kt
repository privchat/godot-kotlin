package test.project

import godot.api.XRInterfaceExtension
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinXrSuggestions : XRInterfaceExtension() {
    fun _get_name(): StringName = StringName("Kotlin XR Suggestions")

    fun _get_suggested_tracker_names(): List<StringName> =
        listOf(StringName("parity_head"), StringName("parity_head"), StringName("parity_hand"))

    fun _get_suggested_pose_names(trackerName: StringName): List<String> =
        if (trackerName == StringName("parity_hand")) listOf("parity_grip", "parity_aim") else emptyList()
}
