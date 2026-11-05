# Kotlin Dodge — a small game written in Kotlin with godot-kotlin

A complete little game, not a probe: a title screen with the saved best score, a level where you dodge falling
enemies with the arrow keys, and a game-over screen. Every game rule is Kotlin:

| File (`kotlin/`)        | Engine base        | What it shows |
|-------------------------|--------------------|---------------|
| `dodge_player.kt`       | `CharacterBody2D`  | input actions (`Input.getVector`), `moveAndSlide`, an `AnimationPlayer` flash, an `AudioStreamPlayer` hit sound, a Kotlin `@Signal` |
| `dodge_enemy.kt`        | `Area2D`           | per-frame motion, `body_entered` handled by a Kotlin closure, a typed cast to the player script (`asDodgePlayer()`) |
| `game_root.kt`          | `Node2D`           | spawning from a `PackedScene?` export, score and HUD `Label`s, the game-over transition outside the physics callback |
| `dodge_settings.kt`     | `Resource`         | a `@GlobalClass` custom Resource authored as `data/normal.tres` and read through a typed export (`settings: DodgeSettings?`) |
| `title_screen.kt`, `game_over_screen.kt` | `Control` | buttons wired from Kotlin, scene changes (`changeSceneToFile`) |
| `records.kt`            | (helper)           | ordinary Kotlin: the best score saved to `user://` with `ResourceSaver` |

## Build, play, export

From the repository root:

```sh
python3 demo.py build    # compile this project's library and deploy sources + library into it
python3 demo.py play     # play it headless from title to game over and back (autoplay/autoplay.gd)
python3 demo.py export   # export the macOS app and play it inside the product
python3 demo.py check    # all of the above
```

The build is the binding's own (`binding/`), pointed at this project with
`-Pgodot.project=../examples/kotlin-dodge -Pgodot.scripts=../examples/kotlin-dodge/kotlin -Pgodot.buildDir=build-dodge`.
In the editor, the "Kotlin Build" panel runs the same command (`godot_kotlin/build/command` in `project.godot`).

`autoplay/autoplay.gd` is inert unless `GODOT_KOTLIN_DEMO_AUTOPLAY=1`; it drives the game the way a player would (a real
click on Start, the move actions, enemies dropped onto the player) and checks the Kotlin side's answers.
