# glTF error codes at the remaining import and export callbacks

The official macOS arm64 beta3 engine was exercised through document import, scene generation, scene export, buffer generation, and on-disk export. Ten callback signatures were tested with nine return values each. The Kotlin fixture and Godot calls were identical before and after.

The stock bridge returned six malformed values verbatim at each callback. For the two values equal to either sign of 2^32, Godot treated export preflight as successful and reported success from export post. The amended bridge preserves the three valid codes and converts all six malformed values to FAILED before engine narrowing. Each of the 90 cases reached the actual engine callback. Preflight fallback, parsed pixels and textures, scene generation, file and buffer behavior, external PNG bytes, unregister, and cleanup passed.

The engine preserves its stage-specific policy. Preflight skips an extension on a non-OK result. Some import callbacks log errors and continue. Export post rejects GLB production while a failed external image save leaves no PNG and the glTF export continues. These results were checked by product or status and by expected diagnostics. Four shared workflows matched official .NET beta3 markers. The existing Kotlin-only image output guard is also verified and recorded separately.

Run with the locked editor and built addon from the repository root.

```sh
tools/Godot.app/Contents/MacOS/Godot --headless --disable-crash-handler --path test-project --script "$PWD/parity/gltf-error-edges/probe.gd"
```
