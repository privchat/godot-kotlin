package test.project

import godot.api.Animation
import godot.api.AnimationPlayer

class KotlinAnimationKeyDictionary : AnimationPlayer() {
    private var transformed = 0L
    private var identity = false

    fun set_identity(enabled: Boolean) {
        identity = enabled
    }

    fun _post_process_key_value(animation: Animation, track: Long, value: Any?, objectId: Long, objectSubIdx: Long): Any? {
        if (value is Double) return value * 2.0
        val data = value as? Map<*, *> ?: return value
        val title = data["title"] as? String ?: return value
        val details = data["details"] as? Map<*, *> ?: return value
        val tags = details["tags"] as? List<*> ?: return value
        val score = details["score"] as? Long ?: return value
        transformed++
        if (identity) return value
        return mapOf("title" to title, "details" to mapOf("tags" to (tags + "visited"), "score" to score + 1L))
    }

    fun transformed_count(): Long = transformed
}
