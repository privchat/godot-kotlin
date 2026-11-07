package godot.scripting

/**
 * The color transitions for one line in an editor syntax highlighter. Each zero-based column starts a run of
 * the corresponding color. An empty map leaves the line uncolored.
 *
 * This value is returned by an `@Tool` script's `EditorSyntaxHighlighter._get_line_syntax_highlighting`.
 */
class SyntaxHighlighting(colors: Map<Int, Color>) {
    // TextEdit stops walking at the first transition beyond the current glyph.
    internal val colors = colors.entries.sortedBy { it.key }.associate { (column, color) -> column to color }
}
