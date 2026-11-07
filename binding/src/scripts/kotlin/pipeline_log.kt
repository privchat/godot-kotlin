// Matrix 3.9 (P5-174/175) — the event log the Kotlin import and export plugins write: one line per callback, appended to
// the file named by GODOT_KOTLIN_PIPELINE_LOG (export runs in its own engine process, so the driver reads a file, not
// in-process state). No variable set: nothing is written. Not a script class (no Godot base), so the generator leaves
// it to the Kotlin compiler like generic_helpers.kt.
package test.project

import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.toKString

@OptIn(ExperimentalForeignApi::class)
object PipelineLog {
    fun note(event: String) {
        val path = platform.posix.getenv("GODOT_KOTLIN_PIPELINE_LOG")?.toKString().orEmpty()
        if (path.isEmpty()) return
        val file = platform.posix.fopen(path, "a") ?: return
        platform.posix.fputs(event + "\n", file)
        platform.posix.fclose(file)
    }
}
