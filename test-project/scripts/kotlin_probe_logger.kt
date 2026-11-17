package test.project

import godot.api.Logger
import godot.api.ScriptBacktrace
import godot.api.Thread
import kotlin.concurrent.atomics.AtomicReference
import kotlin.concurrent.atomics.ExperimentalAtomicApi

// LoggerBind dispatches synchronously on each caller's thread. Store immutable event snapshots so concurrent
// callbacks never mutate shared storage. Capture borrowed ScriptBacktrace data before publishing the event.
class KotlinProbeLogger : Logger() {
    fun kotlin_state(): String = "script=KotlinProbeLogger"

    private val events = LoggerProbeEvents()

    fun _log_message(message: String, error: Boolean) {
        val text = message.trimEnd('\r', '\n')
        if (text == "KOTLIN_LOGGER_PROBE_STDOUT" || text == "KOTLIN_LOGGER_PROBE_STDERR") {
            record("message|$text|$error")
        } else if (text.startsWith("KOTLIN_LOGGER_PROBE_CONCURRENT_")) {
            record("concurrent|$text|$error|${Thread.isMainThread()}")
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
        record("error|$function|$file|$line|$code|$rationale|$editorNotify|$errorType|$frames")
    }

    fun kotlin_logger_events(): String = events.text()

    private fun record(event: String) = events.add(event)
}

@OptIn(ExperimentalAtomicApi::class)
internal class LoggerProbeEvents {
    private val entries = AtomicReference<List<String>>(emptyList())

    fun text(): String = entries.load().joinToString("\n")

    fun add(event: String) {
        do {
            val previous = entries.load()
        } while (!entries.compareAndSet(previous, previous + event))
    }
}
