# Godot Kotlin

[English](README.md) · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Deutsch](README.de.md) · **Français** · [Tiếng Việt](README.vi.md)

Créez des jeux 2D et 3D, des scripts de scène et des outils pour l’éditeur en **Kotlin/Native**. Godot Kotlin s’intègre au moteur Godot via l’ABI officielle GDExtension et l’interface ScriptLanguage. Gradle compile les scripts et les liaisons dans une bibliothèque native. Le jeu exporté fonctionne sans JVM.

> **Version préliminaire pour Mac avec puce Apple.** Cette implémentation indépendante vise à **couvrir 100 % des flux de travail de la version C# officielle de Godot**. Des écarts subsistent. Consultez le [comparatif](docs/CSHARP_PARITY_MATRIX.md) et les [travaux en cours](TODO.md).

[Godot 4.8-stable](tools.lock.json) · macOS arm64 · Kotlin/Native · GDExtension · [Apache-2.0](LICENSE)

## Démarrage rapide

Installez les outils en ligne de commande de Xcode, Python 3 et le JDK 17 ou une version ultérieure. Téléchargez les deux archives officielles dans `~/Downloads` sans les décompresser. La première compilation peut télécharger Gradle, Kotlin/Native et LLVM.

- [Godot_v4.8-stable_macos.arm64.zip](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_macos.arm64.zip)
- [Godot_v4.8-stable_export_templates.tpz](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_export_templates.tpz)

```sh
git clone https://github.com/privchat/godot-kotlin.git
cd godot-kotlin
python3 dev.py setup --from "$HOME/Downloads"
python3 dev.py build
python3 dev.py run
```

`setup` vérifie la taille et l’empreinte SHA-256 des fichiers. `build` déploie la bibliothèque de débogage et les scripts dans `test-project`. `run` exécute la scène de base sans ouvrir de fenêtre. Pour ouvrir le projet dans l’éditeur, lancez `python3 dev.py editor`.

**Essayez [Kotlin Dodge](examples/kotlin-dodge/README.md).** Les commandes suivantes compilent le jeu, lancent une partie automatique de l’écran titre à la fin de partie puis reviennent au titre. Elles exportent ensuite l’application macOS et la testent. Consultez le [code des entrées et des collisions](examples/kotlin-dodge/kotlin/dodge_player.kt).

```sh
python3 demo.py build
python3 demo.py play
python3 demo.py export
```

## Intégrer Kotlin à votre jeu

### 1. Créez un projet Godot vide et fermez l’éditeur. Remplacez la valeur de `GAME` par le chemin absolu du projet. Exécutez les commandes dans le même terminal, à la racine du dépôt. Réservez `scripts/` au déploiement.

```sh
GAME="$HOME/Games/MyGame"
test -f "$GAME/project.godot" && (
  set -e
  mkdir -p "$GAME/addons" "$GAME/kotlin"
  touch "$GAME/kotlin/.gdignore"
  rsync -a --exclude=bin/ test-project/addons/godot-kotlin/ "$GAME/addons/godot-kotlin/"
)
```

### 2. Enregistrez ce code dans `$GAME/kotlin/mover.kt`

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

### 3. Compiler et déployer la bibliothèque de débogage

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployDebugMacos
```

Ouvrez votre projet et activez **Godot Kotlin** dans Paramètres du projet → Extensions. Attachez `res://scripts/mover.kt` à un Node2D. Ajoutez un Sprite2D enfant avec une texture et placez le parent dans la zone visible. Lancez la scène. Le sprite se déplace vers la droite à 100 pixels par seconde. Modifiez `speed` dans l’inspecteur. Éditez les sources dans `kotlin/`, fermez le jeu et l’éditeur, recompilez puis rouvrez le projet. Le déploiement peut écraser les fichiers de `scripts/`.

## Fonctionnalités et comparaison avec C#

| Module | Fonctions disponibles | Différences et limites |
| --- | --- | --- |
| [Scripts](docs/M2_SCRIPT_LANGUAGE_ABI.md) | Scripts Node et Resource, rappels de cycle de vie, héritage, signaux, RPC et appels entre Kotlin et GDScript. | Les surcharges exposées à Godot doivent se distinguer par le nombre d’arguments. Le générateur rejette les ambiguïtés. |
| [API du moteur](docs/API_SURFACE.md) | Classes typées, propriétés, énumérations, vecteurs, transformations, Variant, tableaux compactés et structures List et Map prises en charge. | Vérifiez chaque signature et méthode virtuelle. Les conteneurs profondément imbriqués ont des limites. |
| [Mécaniques de jeu](examples/kotlin-dodge/README.md) | Scènes, Control, HUD, InputMap, requêtes physiques 2D et 3D, navigation, cartes de tuiles et multijoueur. | Le glisser-déposer natif, le survol et la gestion du focus entre fenêtres restent à vérifier sur le bureau. |
| [Graphismes et médias](logs/development/stable-4.8-video-holds/README.md) | Caméras, maillages, shaders, arbres d’animation, squelettes, lecture audio et vidéo. | Certaines images ont été vérifiées hors écran avec Metal. L’affichage final et certaines opérations sur les périphériques restent à valider. |
| [Ressources et sauvegardes](parity/scene-transfer/README.md) | ResourceLoader, ResourceSaver, chargement en arrière-plan, localisation et stockage sous `user://`. | Avant de migrer des sauvegardes C#, contrôlez la largeur des entiers, les valeurs des énumérations, les cases vides et les valeurs par défaut. |
| [Extensions de l’éditeur](docs/KOTLIN_RESOURCE_PREVIEW.md) | Propriétés exportées dans l’inspecteur, annulation et rétablissement, outils, menus, importateurs, rappels glTF et aperçus sur CPU. | Certains importateurs propres aux plateformes, gizmos et rappels virtuels restent à valider. |
| [Analyse du code](binding/compiler-tools/editor-completion/README.md) | Kotlin PSI et K2/FIR, complétion, inférence de types, recherche d’extensions et navigation vers les sources KLIB. | Activez le processus hôte du compilateur pour l’analyse sémantique. Une modification du fichier pendant la navigation peut invalider la cible. |
| [Débogage](docs/CSHARP_PARITY_MATRIX.md) | Points d’arrêt, exécution pas à pas, variables locales, expressions surveillées et profilage. | La prise en charge des fonctions inline, de l’évaluation sur les threads de travail, des piles mixtes et de CodeLLDB est partielle. |
| [Git](docs/LINKED_PULL_RECOVERY.md) | Historique, indexation, différences, aperçu des conflits et certains flux Fetch et Pull. | La résolution des conflits complexes entre répertoires et la récupération des sous-modules sont limitées. |
| [Distribution](docs/MACOS_SIGNOFF.md) | Versions natives Debug et Release, PCK sans sources Kotlin et applications macOS autonomes. | La signature Developer ID, la notarisation et la CI distante restent à vérifier. Les autres plateformes ne sont pas couvertes actuellement. |

## Exporter et vérifier

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployReleaseMacos
```

Pour votre jeu, déployez les deux variantes de la bibliothèque puis exportez avec un préréglage macOS arm64. En cas d’échec du chargement, vérifiez la bibliothèque dans `addons/godot-kotlin/bin/{debug,release}/` et les chemins dans `godot_kotlin.gdextension`. Les commandes suivantes testent et exportent le **projet de test du dépôt**.

```sh
python3 dev.py check --headless
python3 dev.py verify-native-only
python3 dev.py verify-debugger-break
python3 dev.py build-release
python3 dev.py export-macos
python3 dev.py export-macos-release
```

Si Godot 4.8 plante à la fermeture après le premier import sans fenêtre, relancez l’import une seule fois comme dans [dev.py](dev.py). Si le problème persiste, conservez les deux journaux pour en rechercher la cause.

## Migration depuis C#

Donnez des noms distincts aux surcharges ayant le même nombre d’arguments. Godot peut n’exposer que la première signature C#. Pour les arguments omis, [l’utilitaire de migration](examples/call-transfer/ExplicitArguments.cs) lit les valeurs par défaut compilées des types primitifs pris en charge. Consultez les [tests entre langages](parity/call-transfer/run.py).

[Architecture](docs/SPEC.md) · [Fonctions vérifiées](docs/COMPLETED_CAPABILITIES.md) · [Travaux en cours](TODO.md) · [Ancien guide détaillé (chinois)](https://github.com/privchat/godot-kotlin/blob/ee6fd305556a36942e4a836622ab8e339bd0af01/README.md)

## Licence et contact

Copyright 2026 Shanghai Boyu Information Technology Co., Ltd.（上海博予信息技术有限公司）

[Apache License, Version 2.0](LICENSE) · [NOTICE](NOTICE)

Contact · 邹佳庆 (zoujiaqing) · [zoujiaqing@gmail.com](mailto:zoujiaqing@gmail.com)
