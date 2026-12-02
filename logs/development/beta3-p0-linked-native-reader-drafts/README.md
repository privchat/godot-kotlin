# Linked Pull with an unrelated unsaved script draft

Official Godot beta3 and its signed .NET editor ran the native Tools workflow headlessly against disposable linked Git worktrees. Each baseline refused to apply to a separate supported document while a Kotlin or C# draft reader remained active.

The scoped path now verifies the buffer, saved disk bytes, cached script source and history versions independently. The active reader and its real undo and redo entries survive. Verified in Kotlin with both original disk source and a native cached draft, in GDScript, and in the signed C# editor. The C# assembly and existing instance stay in place. When the native ScriptTextEditor caches the same already witnessed draft during a tab switch, the existing CodeEdit and its histories remain unchanged. There is no write to the reader's disk file. In the pinned source, `ScriptTextEditor::apply_code()` and `_validate_script()` explain why the native cache can represent either saved text or a validated draft.

The Git Pull refuses a new draft edit, a changed disk file, or unrelated cached source after preview. Controlled late changes and the reader inode survive. Success and refusal both verify real Git state and the original reader buffer. The Kotlin reader's compiled digest must still match the saved disk file. Existing restrictions remain for affected tabs with redo history, unknown external readers, and actual managed assembly replacement.

See [manifest.json](manifest.json) for commands, exit codes, per-case markers, and hashes and [raw.zip](raw.zip) for original logs.
