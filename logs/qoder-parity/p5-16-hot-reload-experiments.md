# P5-16 — editor GDExtension hot reload: the experiments behind the design (2026-11-06)

A scratch project (one `@Tool` Kotlin node, `hot_tool.kt`, built with `-Pgodot.project/-Pgodot.scripts/-Pgodot.buildDir`)
opened in a headless editor; the library reloaded while the node was live. Each row is one run.

| Shape | Reload trigger | Result |
|---|---|---|
| HEAD binding, `reloadable = true` | editor start | `ERROR: Extension marked as reloadable, but attempted to register class 'KotlinScript' which doesn't support reloading … Reloading disabled for this extension.` |
| + `recreate_instance_func` on KotlinScript/loader/saver, same library | `GDExtensionManager.reload_extension` | status 0, no crash; same image re-initialised (`init=2`); tool node keeps running |
| new library under a **new file name** in `.gdextension` | `reload_extension` | new node answers `v2`, but the live tool node still answers `v1` — the old image stays mapped (K/N has TLV, dyld never unloads it) and its instance keeps running old code |
| + park/restore of live instances (old library's deinit → engine metadata → new library's `_reload_all_scripts`) | `reload_extension` | parked 1, but `_reload_all_scripts` never ran: only the plural `reload_extensions()` (EditorNode, on focus-in) queues it |
| same, focus-in notification | `APPLICATION_FOCUS_IN` | parked 1 / restored 1, tool node answers `v2`, label kept, new method 42 |
| library rewritten **in place** (same path, same inode) | focus-in | reload runs, everything answers `v1` |
| library replaced by **rename** (same path, new inode) | focus-in | reload runs, everything answers `v1` — dyld returns the image it already has for that path |
| `.gdextension` names a **symlink**, retargeted to a new file | focus-in | tool node `v2`, label kept, `kotlin_added()=42`, new node `v2` — dyld keys on the real file |

Conclusion shipped: `build-staged` publishes the debug library as `bin/debug/hot/<name>.<stamp>.dylib` and makes the
deployed path a symlink to it; `reloadable = true`; the language parks/restores real instances.
