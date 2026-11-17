package godot.scripting

/**
 * The color transitions for one line in a syntax highlighter. Each zero-based column starts a run of the
 * corresponding color. An empty map leaves the line uncolored, and a negative column is refused by the binder before
 * anything reaches the engine, which would stop the line's coloring at the first transition past the last glyph.
 *
 * This value is what a `_get_line_syntax_highlighting` answers, on the runtime `SyntaxHighlighter`
 * (scene/resources/syntax_highlighter.cpp:37-53) as well as on the editor's `@Tool` `EditorSyntaxHighlighter`.
 */
class SyntaxHighlighting(colors: Map<Int, Color>) {
    // TextEdit stops walking at the first transition beyond the current glyph.
    internal val colors = colors.entries.sortedBy { it.key }.associate { (column, color) -> column to color }
}
