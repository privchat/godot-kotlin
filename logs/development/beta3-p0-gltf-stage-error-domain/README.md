# glTF stage error codes

On the pinned official Godot 4.8-beta3, both append_from_buffer and append_from_file returned OK when the Kotlin import callback produced either sign of 2^32. The fixture and public engine calls are the same throughout. The repaired binding validates the full Kotlin value before the engine's conversion to Error. Six malformed values become FAILED. OK, ERR_INVALID_DATA and ERR_PRINTER_ON_FIRE retain their values.

The engine propagates failures from import_post_parse. It logs and continues after errors from export_post_convert and export_preserialize. We verify the exact callback returns, diagnostics at both engine sites, GLB file and buffer production, the source scene, unregister behavior and extension cleanup. The two shared import and export workflows also passed on official .NET beta3 with the same markers as Kotlin.

Run the new probe after setting up the locked editor and building.

```sh
tools/Godot.app/Contents/MacOS/Godot --headless --disable-crash-handler --path test-project --script "$PWD/parity/gltf-stage-errors/probe.gd"
```
