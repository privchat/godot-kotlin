# Godot Kotlin

[English](README.md) · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **Deutsch** · [Français](README.fr.md) · [Tiếng Việt](README.vi.md)

Entwickle 2D- und 3D-Spiele, Szenenskripte und Editorwerkzeuge mit **Kotlin/Native**. Godot Kotlin integriert sich über die offizielle GDExtension-ABI und die ScriptLanguage-Schnittstelle in die Godot-Engine. Gradle kompiliert Skripte und Bindings zu einer nativen Bibliothek. Das exportierte Spiel benötigt keine JVM.

> **Integrationsvorschau für Macs mit Apple Silicon.** Ziel ist es, **100 % der Arbeitsabläufe von Godot mit C#** abzudecken. Diese unabhängige Implementierung weicht in einigen Punkten noch davon ab. Siehe [Funktionsvergleich](docs/CSHARP_PARITY_MATRIX.md) und [offene Aufgaben](TODO.md).

[Godot 4.8-stable](tools.lock.json) · macOS arm64 · Kotlin/Native · GDExtension · [Apache-2.0](LICENSE)

## Schnellstart

Installiere die Xcode Command Line Tools, Python 3 und JDK 17 oder neuer. Lade beide offiziellen Archive nach `~/Downloads` herunter und lasse sie ungeöffnet. Beim ersten Build werden bei Bedarf Gradle, Kotlin/Native und LLVM heruntergeladen.

- [Godot_v4.8-stable_macos.arm64.zip](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_macos.arm64.zip)
- [Godot_v4.8-stable_export_templates.tpz](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_export_templates.tpz)

```sh
git clone https://github.com/privchat/godot-kotlin.git
cd godot-kotlin
python3 dev.py setup --from "$HOME/Downloads"
python3 dev.py build
python3 dev.py run
```

`setup` prüft Dateigrößen und SHA-256-Prüfsummen. `build` installiert die Debug-Bibliothek und die Skripte in `test-project`. `run` startet die Basisszene ohne Fenster. Mit `python3 dev.py editor` öffnest du das Projekt im Editor.

**[Kotlin Dodge](examples/kotlin-dodge/README.md) ausprobieren.** Die folgenden Befehle bauen das Spiel, spielen automatisch vom Titelbildschirm bis zum Spielende und zurück und testen anschließend die exportierte macOS-App. Siehe [Eingaben und Kollisionen](examples/kotlin-dodge/kotlin/dodge_player.kt).

```sh
python3 demo.py build
python3 demo.py play
python3 demo.py export
```

## Kotlin ins eigene Spiel einbinden

### 1. Erstelle ein leeres Godot-Projekt und schließe den Editor. Setze `GAME` auf den absoluten Projektpfad. Führe alle Befehle im selben Terminal im Stammverzeichnis des Repositorys aus. Halte `scripts/` für die Bereitstellung frei.

```sh
GAME="$HOME/Games/MyGame"
test -f "$GAME/project.godot" && (
  set -e
  mkdir -p "$GAME/addons" "$GAME/kotlin"
  touch "$GAME/kotlin/.gdignore"
  rsync -a --exclude=bin/ test-project/addons/godot-kotlin/ "$GAME/addons/godot-kotlin/"
)
```

### 2. Speichere den Code unter `$GAME/kotlin/mover.kt`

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

### 3. Debug-Bibliothek bauen und bereitstellen

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployDebugMacos
```

Öffne dein Projekt, aktiviere **Godot Kotlin** unter Projekteinstellungen → Plugins und weise einem Node2D das Skript `res://scripts/mover.kt` zu. Füge einen Sprite2D mit Textur als Kind hinzu und platziere den Elternknoten im sichtbaren Bereich. Beim Start der Szene bewegt sich das Sprite mit 100 Pixeln pro Sekunde nach rechts. Ändere `speed` im Inspektor. Bearbeite die Quellen unter `kotlin/`, schließe Spiel und Editor, baue das Projekt neu und öffne es wieder. Dateien in `scripts/` können dabei überschrieben werden.

## Funktionen im Vergleich zu C#

| Modul | Verfügbare Funktionen | Unterschiede und Grenzen |
| --- | --- | --- |
| [Skripte](docs/M2_SCRIPT_LANGUAGE_ABI.md) | Skripte für Node und Resource, Lebenszyklus-Callbacks, Vererbung, Signale, RPCs und Aufrufe zwischen Kotlin und GDScript. | Für Godot sichtbare Überladungen müssen sich anhand der Argumentanzahl unterscheiden lassen. Der Generator weist mehrdeutige Deklarationen zurück. |
| [Engine-API](docs/API_SURFACE.md) | Typisierte Klassen, Eigenschaften, Enumerationen, Vektoren, Transformationen, Variant, gepackte Arrays sowie unterstützte List- und Map-Strukturen. | Prüfe die einzelnen Signaturen und virtuellen Methoden. Tief verschachtelte Container sind eingeschränkt. |
| [Spiellogik](examples/kotlin-dodge/README.md) | Szenen, Control, HUD, InputMap, 2D- und 3D-Physikabfragen, Navigation, Kachelkarten und Mehrspielerfunktionen. | Native Drag-and-drop-Interaktionen, Hover-Effekte und Fokuswechsel zwischen Fenstern erfordern weitere Desktop-Tests. |
| [Grafik und Medien](logs/development/stable-4.8-video-holds/README.md) | Kameras, Meshes, Shader, Animationsbäume, Skelette, Audio- und Videowiedergabe. | Ausgewählte Bilder wurden mit Metal ohne Fenster geprüft. Die tatsächliche Fensterausgabe und einige Gerätefunktionen sind noch offen. |
| [Ressourcen und Spielstände](parity/scene-transfer/README.md) | ResourceLoader, ResourceSaver, Laden im Hintergrund, Lokalisierung und Speicherung unter `user://`. | Prüfe bei der Übernahme von C#-Spielständen Integer-Breiten, Enum-Zuordnungen, leere Einträge und Standardwerte. |
| [Editor-Erweiterungen](docs/KOTLIN_RESOURCE_PREVIEW.md) | Exportierte Eigenschaften im Inspektor, Rückgängig/Wiederholen, Werkzeuge, Menüs, Importer, glTF-Callbacks und CPU-Vorschauen. | Einige plattformspezifische Importer, Gizmos und virtuelle Aufrufe müssen noch geprüft werden. |
| [Codeanalyse](binding/compiler-tools/editor-completion/README.md) | Kotlin PSI und K2/FIR, Vervollständigung, Typinferenz, Suche nach Erweiterungen und Navigation zu KLIB-Quellen. | Aktiviere für die semantische Analyse den Compiler-Host. Dateiänderungen während eines Sprungs können das Ziel ungültig machen. |
| [Debugging](docs/CSHARP_PARITY_MATRIX.md) | Haltepunkte im Quelltext, Einzelschritte, lokale Variablen, überwachte Ausdrücke und Profiling. | Einzelschritte in Inline-Funktionen, Auswertung in Worker-Threads, gemischte Aufrufstapel und CodeLLDB werden teilweise unterstützt. |
| [Git](docs/LINKED_PULL_RECOVERY.md) | Verlauf, Staging, Diffs, Konfliktvorschau und ausgewählte Fetch- und Pull-Abläufe. | Bei komplexen Verzeichniskonflikten und der Wiederherstellung von Submodulen gelten Einschränkungen. |
| [Auslieferung](docs/MACOS_SIGNOFF.md) | Native Debug- und Release-Builds, PCKs ohne Kotlin-Quellen und eigenständige macOS-Apps. | Developer-ID-Signatur, Notarisierung und Remote-CI müssen noch geprüft werden. Andere Plattformen sind derzeit nicht abgedeckt. |

## Export und Prüfung

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployReleaseMacos
```

Stelle für dein Spiel beide Bibliotheksvarianten bereit und exportiere mit einer macOS-arm64-Vorlage. Prüfe bei Ladefehlern die Bibliothek in `addons/godot-kotlin/bin/{debug,release}/` und die Pfade in `godot_kotlin.gdextension`. Die folgenden Befehle prüfen und exportieren das **Testprojekt des Repositorys**.

```sh
python3 dev.py check --headless
python3 dev.py verify-native-only
python3 dev.py verify-debugger-break
python3 dev.py build-release
python3 dev.py export-macos
python3 dev.py export-macos-release
```

Falls Godot 4.8 nach dem ersten abgeschlossenen Import ohne Fenster beim Beenden abstürzt, wiederhole den Import einmal wie in [dev.py](dev.py). Bei einem zweiten Absturz bewahre beide Protokolle auf und untersuche die Ursache.

## Migration von C#

Verwende bei gleicher Argumentanzahl unterschiedliche Methodennamen. Godot kann nur die erste C#-Signatur anzeigen. Für ausgelassene Argumente liest die [Migrationshilfe](examples/call-transfer/ExplicitArguments.cs) die kompilierten Standardwerte unterstützter primitiver Typen aus. Siehe [sprachübergreifende Tests](parity/call-transfer/run.py).

[Architektur](docs/SPEC.md) · [Geprüfte Funktionen](docs/COMPLETED_CAPABILITIES.md) · [Offene Aufgaben](TODO.md) · [Früherer ausführlicher Leitfaden (Chinesisch)](https://github.com/privchat/godot-kotlin/blob/ee6fd305556a36942e4a836622ab8e339bd0af01/README.md)

## Lizenz und Kontakt

Copyright 2026 Shanghai Boyu Information Technology Co., Ltd.（上海博予信息技术有限公司）

[Apache License, Version 2.0](LICENSE) · [NOTICE](NOTICE)

Ansprechpartner · 邹佳庆 (zoujiaqing) · [zoujiaqing@gmail.com](mailto:zoujiaqing@gmail.com)
