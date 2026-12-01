# glTF export callback errors retain their domain before engine narrowing

The same official beta3 engine and Kotlin fixture reproduce two false successes when a texture extension returns plus or minus 2^32. Stock generates an in-memory GLB and writes another GLB to disk, both without the required texture source. The repair maps these values and four other invalid error values to FAILED. The official buffer method then returns no binary and the filesystem method returns FAILED without creating a file. Legal statuses OK, ERR_INVALID_DATA and ERR_PRINTER_ON_FIRE retain their distinct values at the Kotlin boundary. The positive GLB texture source and cleanup pass after rejection.

Godot duplicates registered script extensions for each document, so the test drives callback results through a process-local setting observed by each copy. Node-extension errors intentionally remain nonfatal in the engine. Both builds preserve the staged dictionary and the node extras when the callback rejects. The repaired node adapter reports FAILED for invalid values without changing Godot’s nonfatal behavior. Engine diagnostics from the explicit negative cases are expected. Existing node, image and editor import acceptance pass.

From the repository root after installing the pinned editor and running `python3 dev.py build`.

```sh
tools/Godot.app/Contents/MacOS/Godot --headless --disable-crash-handler --path test-project --script "$PWD/parity/gltf-export-errors/probe.gd"
```
