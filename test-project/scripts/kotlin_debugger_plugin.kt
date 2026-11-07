// Matrix 3.9 (P5-178) — an EditorDebuggerPlugin in Kotlin, registered by kotlin_debugger_host.kt. The editor hands it
// each debugger session (`_setup_session`; the plugin connects Kotlin handlers to the session's `started` / `stopped`
// signals), asks `_has_capture` for each message prefix a played game sends, and dispatches the `kotlin:` messages to
// `_capture` with their data. On `kotlin:ping` the plugin answers the game through the session (`kotlin:pong`).
package test.project

import godot.api.EditorDebuggerPlugin
import godot.scripting.Godot
import godot.scripting.Tool

@Tool
class KotlinDebuggerPlugin : EditorDebuggerPlugin() {
    fun _setup_session(sessionId: Long) {
        PipelineLog.note("dbg:setup:$sessionId")
        val session = getSession(this, sessionId) ?: return
        Godot.connectArgs(session, "started", this) { PipelineLog.note("dbg:started:$sessionId") }
        Godot.connectArgs(session, "stopped", this) { PipelineLog.note("dbg:stopped:$sessionId") }
        session.release()
    }

    fun _has_capture(prefix: String): Boolean {
        val captured = prefix == "kotlin"
        PipelineLog.note("dbg:has_capture:$prefix=$captured")
        return captured
    }

    fun _capture(message: String, data: Any?, sessionId: Long): Boolean {
        val items = (data as? List<*>).orEmpty()
        PipelineLog.note("dbg:capture:$message data=$items session=$sessionId")
        if (message == "kotlin:ping") {
            val value = items.firstOrNull() as? Long ?: -1L
            val session = getSession(this, sessionId)
            session?.sendMessage("kotlin:pong", listOf(value + 1, "from-kotlin"))
            session?.release()
        }
        return true
    }

    fun kotlin_state(): String = "script=KotlinDebuggerPlugin"
}
