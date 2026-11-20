# Stock beta3 export resource and scene customization

This fixture prepares a Kotlin EditorExportPlugin and a real PCK workflow. Build the debug binding before running it. The stock official macOS Godot 4.8-beta3 exporter controls file selection, resource remapping, cache lookup, pack serialization and plugin cleanup.

The fixture registers the plugin through a standard EditorPlugin addon in a temporary project. Its authored inputs are a plain Resource and a PackedScene that references that resource. The Kotlin resource callback duplicates the Resource with an explicit script owner, changes its name and returns the copy. The scene callback changes metadata on the exporter's temporary instantiated root and returns that root. The plugin releases its owned duplicate at the end of resource customization, after the engine has serialized the payload. Before making another duplicate it releases its previous ticket, while references already accepted by the engine remain engine-owned.

Run after the exact frozen regression has finished.

    python3 dev.py build
    python3 parity/export-customization/run.py

For a different already-built checkout, pass absolute paths.

    python3 parity/export-customization/run.py --engine /absolute/path/to/Godot.app/Contents/MacOS/Godot --binding-project /absolute/path/to/test-project --logs /absolute/path/to/evidence

The runner performs four actual stock --export-pack operations. It launches each PCK from a directory outside the authoring project and uses the same reader to verify the Resource, the scene root and the linked scene resource. It compares source SHA-256 values and separately reloads the original authoring inputs. The registration host also holds the original editor-cached Resource and PackedScene across each export and verifies that both remain unchanged at plugin shutdown.

1. Mode one customizes both payloads.
2. A second export with identical sources and mode/hash must return the same PCK bytes without invoking resource or scene customization again. Begin/end callbacks still run.
3. Mode two changes only the customization setting and returned hash. It must create another stock cache directory and publish different values.
4. Disabling the addon must publish the original values and invoke no customization callbacks.

The final editor-only run enables and disables the registration addon twice and checks script instance and ownership counters. Each export process separately checks balanced shutdown counters. Output includes raw engine logs, callback logs, pack hashes, authored hashes, cache directory names and the native library digest in evidence.json.

The expected final marker is

    EXPORT_CUSTOMIZATION_RESULT source=true cache=true hash=true disabled=true lifecycle=true

Pinned source contracts are editor/export/editor_export_platform.cpp:1414-1426 for opt-in and configuration hashing, :1013-1042 for cache reuse, :1067-1098 for temporary scene ownership and repacking, :1101-1133 for resource copies and remapping, and :1707-1714 for end callbacks. EditorExportPlugin invokes the script methods in editor_export_plugin.cpp:200-237.

Preparation status is static only. Kotlin/Native compilation, GDScript parsing in the official engine, the eight callback signatures, actual PCK execution and the cache/lifetime assertions remain to be run. No global marshalling rules were changed.
