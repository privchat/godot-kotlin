package test.project

import godot.api.Logger
import godot.api.ScriptBacktrace

// CoreBind::OS::LoggerBind invokes these methods synchronously. This fixture records only its own markers and
// keeps scalar snapshots of the borrowed ScriptBacktrace arguments. The callbacks do not write to the log.
class KotlinProbeLogger : Logger() {
    private val events = mutableListOf<String>()

    fun _log_message(message: String, error: Boolean) {
        val text = message.trimEnd('\r', '\n')
        if (text == "KOTLIN_LOGGER_PROBE_STDOUT" || text == "KOTLIN_LOGGER_PROBE_STDERR") {
            events.add("message|$text|$error")
        }
    }

    fun _log_error(
        function: String,
        file: String,
        line: Long,
        code: String,
        rationale: String,
        editorNotify: Boolean,
        errorType: Long,
        backtraces: List<ScriptBacktrace>,
    ) {
        if (code != "KOTLIN_LOGGER_PROBE_WARNING") return
        val frames = backtraces.joinToString(",") { trace ->
            "${trace.getLanguageName()}=${trace.getFrameCount()}"
        }
        events.add("error|$function|$file|$line|$code|$rationale|$editorNotify|$errorType|$frames")
    }

    fun kotlin_logger_events(): String = events.joinToString("\n")
}
