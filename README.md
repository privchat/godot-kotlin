# Godot Kotlin

**English** · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Tiếng Việt](README.vi.md)

Build 2D and 3D games, scene scripts and editor tools in **Kotlin/Native**. Godot Kotlin integrates with the official Godot engine through its GDExtension ABI and ScriptLanguage interfaces. Gradle compiles your scripts and the bindings into a native library. The exported game needs no JVM.

> **Integration preview for Apple Silicon Macs.** Our goal is **100% workflow parity with official Godot C#**. Some workflows still differ. This is an independent implementation. See the [comparison matrix](docs/CSHARP_PARITY_MATRIX.md) and [open work](TODO.md).

[Godot 4.8-stable](tools.lock.json) · macOS arm64 · Kotlin/Native · GDExtension · [Apache-2.0](LICENSE)

## Quick start

Install Xcode Command Line Tools, Python 3 and JDK 17+. Download both official archives into `~/Downloads` without unpacking them. The first build may download Gradle, Kotlin/Native and LLVM.

- [Godot_v4.8-stable_macos.arm64.zip](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_macos.arm64.zip)
- [Godot_v4.8-stable_export_templates.tpz](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_export_templates.tpz)

```sh
git clone https://github.com/privchat/godot-kotlin.git
cd godot-kotlin
python3 dev.py setup --from "$HOME/Downloads"
python3 dev.py build
python3 dev.py run
```

`setup` checks file sizes and SHA-256 digests. `build` deploys the debug library and scripts to `test-project`. `run` runs its basic scene headlessly. To inspect the project visually, run `python3 dev.py editor`.

**Try [Kotlin Dodge](examples/kotlin-dodge/README.md).** The commands below build the game, play automatically from the title screen to game over and back, then export and test the macOS app. See [player input and collision handling](examples/kotlin-dodge/kotlin/dodge_player.kt).

```sh
python3 demo.py build
python3 demo.py play
python3 demo.py export
```

## Add Kotlin to your own game

### 1. Create an empty Godot project, close the editor and set `GAME` to its absolute path. Run the commands from the repository root in one shell. Reserve `scripts/` for deployment.

```sh
GAME="$HOME/Games/MyGame"
test -f "$GAME/project.godot" && (
  set -e
  mkdir -p "$GAME/addons" "$GAME/kotlin"
  touch "$GAME/kotlin/.gdignore"
  rsync -a --exclude=bin/ test-project/addons/godot-kotlin/ "$GAME/addons/godot-kotlin/"
)
```

### 2. Save this as `$GAME/kotlin/mover.kt`

```kotlin
package game

import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.Vector2

class Mover : Node2D() {
    @Export var speed: Double = 100.0

    override fun _ready() {
        setProcess(true)
    }

    override fun _process(delta: Double) {
        position = Vector2(position.x + speed * delta, position.y)
    }
}
```

### 3. Build and deploy the debug library

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployDebugMacos
```

Open your project in Godot, enable **Godot Kotlin** in Project Settings → Plugins, and attach `res://scripts/mover.kt` to a Node2D. Add a Sprite2D child with a texture and place the parent inside the viewport. Run the scene. The sprite moves right at 100 pixels per second. Change `speed` in the Inspector. Edit the source in `kotlin/`, close the running game and editor, rebuild and reopen. Deployment can replace files under `scripts/`.

## Capabilities and C# compatibility

| Module | What you can use today | Differences and limits |
| --- | --- | --- |
| [Scripts](docs/M2_SCRIPT_LANGUAGE_ABI.md) | Node and Resource scripts, lifecycle callbacks, inheritance, signals, RPCs and GDScript calls. | Godot-facing overloads need distinct argument counts. Kotlin rejects ambiguous calls during generation. |
| [Engine API](docs/API_SURFACE.md) | Typed classes, properties, enums, vectors, transforms, Variant, packed arrays and supported List/Map shapes. | Check individual signatures and virtual methods. Deeply nested containers have additional restrictions. |
| [Gameplay](examples/kotlin-dodge/README.md) | Scenes, Control and HUDs, InputMap, 2D/3D physics queries, navigation, tile maps and multiplayer. | Native drag and drop, hover and multi-window focus still need desktop verification. |
| [Graphics and media](logs/development/stable-4.8-video-holds/README.md) | Cameras, meshes, shaders, animation trees, skeletons, audio and video playback. | Offscreen Metal checks cover selected frames. Final window output and some device paths remain open. |
| [Resources and saves](parity/scene-transfer/README.md) | ResourceLoader, ResourceSaver, background loading, localization and `user://` storage. | Check integer widths, enum mappings, null slots and defaults before migrating C# saves. |
| [Editor extensions](docs/KOTLIN_RESOURCE_PREVIEW.md) | Inspector exports, undo/redo, tools, menus, importers, glTF callbacks and CPU previews. | Some platform importers, Gizmos and virtual callbacks still need validation. |
| [Code intelligence](binding/compiler-tools/editor-completion/README.md) | Kotlin PSI and K2/FIR, completion, type inference, extension lookup and KLIB source navigation. | Enable the compiler host for semantic tools. Changes during navigation can invalidate a target. |
| [Debugging](docs/CSHARP_PARITY_MATRIX.md) | Source breakpoints, stepping, locals, Watch expressions and profiling. | Inline stepping, worker-thread evaluation, mixed stacks and CodeLLDB integration remain partial. |
| [Git](docs/LINKED_PULL_RECOVERY.md) | History, staging, diffs, conflict previews and selected fetch/pull workflows. | Complex directory conflicts and submodule recovery have limits. |
| [Distribution](docs/MACOS_SIGNOFF.md) | Native Debug and Release builds, PCKs without Kotlin source and standalone macOS apps. | Developer ID signing, notarization and remote CI still need verification. Other platforms are outside this support baseline. |

## Export and verify

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployReleaseMacos
```

For your game, deploy both library variants before exporting with a macOS arm64 preset. If loading fails, check the matching library under `addons/godot-kotlin/bin/{debug,release}/` and the paths in `godot_kotlin.gdextension`. The commands below test and export the repository's **test project**.

```sh
python3 dev.py check --headless
python3 dev.py verify-native-only
python3 dev.py verify-debugger-break
python3 dev.py build-release
python3 dev.py export-macos
python3 dev.py export-macos-release
```

If Godot 4.8 crashes on exit after the first headless import finishes, retry the import once as in [dev.py](dev.py). If it crashes again, keep both logs and investigate before continuing.

## Migration from C#

Use distinct names for overloads with the same argument count. Godot may expose only the first C# signature. For omitted arguments, the [migration helper](examples/call-transfer/ExplicitArguments.cs) reads compiled defaults for supported primitive types. See the [cross-language tests](parity/call-transfer/run.py).

[Architecture](docs/SPEC.md) · [Verified capabilities](docs/COMPLETED_CAPABILITIES.md) · [Open work](TODO.md) · [Previous detailed guide (Chinese)](https://github.com/privchat/godot-kotlin/blob/ee6fd305556a36942e4a836622ab8e339bd0af01/README.md)

## License and contact

Copyright 2026 Shanghai Boyu Information Technology Co., Ltd.（上海博予信息技术有限公司）

[Apache License, Version 2.0](LICENSE) · [NOTICE](NOTICE)

Contact · 邹佳庆 (zoujiaqing) · [zoujiaqing@gmail.com](mailto:zoujiaqing@gmail.com)
