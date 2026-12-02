package godot.scripting

/** Godot's names for one emitted file and its source. Progress counters are advisory and may repeat. */
data class EditorExportFile(val path: String, val sourcePath: String, val fileIndex: Int, val fileCount: Int)

/** A shared-library entry emitted by the exporter, with its feature tags and private output folder. */
data class EditorExportSharedObject(val path: String, val tags: List<String>, val targetFolder: String)
