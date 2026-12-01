# Render view count and shaped run font size

The locked Godot beta3 arm64 builds ran the same public `RenderSceneData.get_view_count()` and `TextServer.shaped_get_run_font_size()` calls against Kotlin/Native and C# extension implementations. Stock Kotlin truncated all seven invalid returns. The fixed Kotlin dispatcher returns the engine defaults for out-of-range UInt32 view counts and Int32 font sizes. Both implementations agreed on native extremes, a 64-bit run index, wrong RID and index, recovery and lifetime cleanup. The peer callback regression also passed on the fixed build.

The test allocates and releases an engine shaped-text RID. The rendering query uses a custom RenderSceneDataExtension and runs headlessly.
