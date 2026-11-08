# Kotlin/Native K2 editor completion

Build the debug binding before enabling the optional analyzer. The debug deploy produces the project KLIB and the compiler-only checker JAR.

```sh
python3 dev.py build
export GODOT_KOTLIN_COMPLETION_HOST="$PWD/binding/compiler-tools/editor-completion/host.py"
tools/Godot.app/Contents/MacOS/Godot --editor --path test-project
```

Set `godot_kotlin/editor/use_builtin_editor` to `true` to edit Kotlin in Godot. The absolute host path selects a trusted executable from the launch environment. Use `GODOT_KOTLIN_COMPLETION_BUILD_DIR` for a custom Gradle build directory or `GODOT_KOTLIN_COMPLETION_KONANC` for the matching pinned Native compiler at a custom location.

The editor sends the current buffer and identifiable dirty Kotlin tabs to a short-lived external compiler process. The host snapshots closed Kotlin files under the deployed project's `res://scripts` tree. Active and dirty buffers take precedence over disk. K2 analyzes those sources against the deployed KLIB, and its source scope takes precedence over the compiled Godot table for classes it analyzed. Immediate completion remains available while K2 runs.

For source extensions, K2 checks the static receiver type against visible top-level declarations and direct generic receiver bounds in the current package and explicit, alias or star imports. Unique declarations in registered Kotlin script files can be opened from CodeEdit after the asynchronous completion result arrives. Before jumping to a closed source, the editor checks that its bytes still match the indexed snapshot. Ambiguous navigation targets are withheld. Helpers without a Godot script resource can contribute to analysis and completion. Their declarations cannot be opened by the stock ScriptTextEditor lookup API.

Each editor permits one in-flight compiler request and keeps the newest pending request. Requests use private temporary files. Closing the editor or reloading the language deletes the request, which cancels the compiler process. The compiler has a 15-second deadline. Results for an unchanged editor request are refreshed on demand after five seconds.

Open dirty Kotlin tabs are analyzed together when the editor can identify each tab and the snapshots fit within eight additional files and 256,000 total characters. The disk index is limited to 256 Kotlin files, 2 MiB, and 8,192 entries. Symlinks, hidden directories and `.gdignore` trees are excluded. If the index exceeds a bound, K2 still analyzes the active buffer and available dirty tabs against the last build. Third-party library sources, binary-library extensions, local or member extensions, and generic extension overload resolution remain separate work.

Run `python3 parity/editor_tooling.py --compiler` to verify unsaved inference, K2 library and source member completion, alias imports, and navigation to inherited, dirty and closed declarations in the real headless editor.
