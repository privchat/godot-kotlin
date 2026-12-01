# Godot 4.8-beta3 receiver navigation with literal defaults

The real headless ScriptEditor emits `CodeEdit.symbol_lookup` in an unsaved function while its project exceeds the default 256-file compiler budget. In the prior host, a String and Char default or a decimal and hexadecimal default prevented navigation after index selection. The fixed host proves these default shapes as dependency-free. FIR opens the matching `Int` and `String` declarations in a read-only preview. Both editor runs preserve the disk file and the in-memory script. The new host still declines a computed or interpolated default, a computed receiver and an invalid argument. [Before and after logs and digests](result.json)

The index suite also verifies a binary literal, String concatenation refusal and continued enforcement of the file budget. All 103 cases and 737 checks pass. [Index log](index.log)
