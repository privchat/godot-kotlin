# Kotlin/Native K2 editor completion

Build the debug binding before enabling the optional analyzer. The debug deploy produces the project KLIB and the compiler-only checker JAR.

```sh
python3 dev.py build
export GODOT_KOTLIN_COMPLETION_HOST="$PWD/binding/compiler-tools/editor-completion/host.py"
tools/Godot.app/Contents/MacOS/Godot --editor --path test-project
```

Set `godot_kotlin/editor/use_builtin_editor` to `true` to edit Kotlin in Godot. The absolute host path selects a trusted executable from the launch environment. Use `GODOT_KOTLIN_COMPLETION_BUILD_DIR` for a custom Gradle build directory or `GODOT_KOTLIN_COMPLETION_KONANC` for the matching pinned Native compiler at a custom location.

The editor sends the current buffer and other dirty Kotlin script tabs to a short-lived external compiler process. The Kotlin/Native frontend resolves the receiver at the caret using those buffers and the deployed project's KLIB. The editor maps the resolved class to the compiled Godot script members and declaration locations. The existing immediate completion remains available while K2 runs or if the helper is unavailable.

Each editor permits one in-flight compiler request and keeps the newest pending request. Requests use private temporary files. Closing the editor or reloading the language deletes the request, which cancels the compiler process. The host enforces a 15-second deadline.

Open dirty Kotlin tabs are analyzed together when the editor can identify each tab and the snapshots fit within eight additional files and 256,000 total characters. The active buffer and the last built dependencies remain available when those bounds are exceeded. Rebuild to pick up changes from scripts outside the open dirty tabs. Completion exposes registered script members and locations from the compiled tables. General Kotlin library members and extension declarations are outside that list, even when the compiler uses them to infer a receiver.

Run `python3 parity/editor_tooling.py --compiler` to verify unsaved generic extension and lambda inference, automatic completion refresh, cross-buffer inference after another unsaved edit, and inherited declaration navigation in the real headless editor.
