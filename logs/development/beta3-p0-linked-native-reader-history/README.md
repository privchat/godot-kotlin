# Linked Pull with an active Kotlin or C# history tab

Official Godot 4.8-beta3 and the signed .NET edition ran headlessly against fresh native Git linked worktrees. In both baseline runs, a saved active Kotlin or C# tab with its own undo and redo branches prevented opening the Apply confirmation for another file. Both runs preserved the original active tab and exited 1 because the requested Pull did not proceed.

The verified change admits a built-in, saved script as an untouched reader when its cached resource, buffer and exact disk bytes match. Kotlin also verifies the compiled digest for the reader's exact path. Eight cases passed. The positive cases included a real mixed Pull of C#, Kotlin, and JSON with a separate active Kotlin reader. Each positive checked the original reader widget, caret, saved version, actual undo and redo text, and native file inode after a same-byte mtime change. The .NET cases checked that the running managed instance and its previously built assembly stayed in place.

Changing a reader's internal editor configuration or externally editing its file after the preview refused the operation without modifying Git branches, the linked index, or original affected bytes. An external reader edit was kept on disk at its original inode, and the original buffer and its undo and redo history remained available.

The verified code path refreshes only the affected pristine documents. Affected tabs with their own redo history stay subject to the existing guard, and the Pull does not invoke a build or a .NET assembly reload. In the pinned upstream source, `ScriptEditor.reload_open_files()` binds a global reload in `editor/script/script_editor_plugin.cpp`, and the per-tab modification timestamp is private. The signed .NET editor owns actual assembly monitoring and replacement in `HotReloadAssemblyWatcher.cs` and `csharp_script.cpp`. The control that retimes the same bytes on an unrelated tab demonstrates why the global reload remains unsuitable for the preserved-history path.

See [manifest.json](manifest.json) and [raw.zip](raw.zip) for commands, exits, logs, and hashes.
