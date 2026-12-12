# StyleBox draw rectangle through native tabs

This probe uses the locked Godot 4.8-stable canvas path. It creates two real TabContainers, places one tab bar at the bottom and attaches script-backed StyleBoxes to their selected and unselected tab styles. Only the bottom tabs should request a draw rectangle. Replacing the styles stops requests and restoring them resumes requests. Releasing the controls and script-backed resources must release their native objects.

The public trigger is TabContainer.tabs_position. The pinned engine calls TabBar.set_tab_style_v_flip from scene/gui/tab_container.cpp:840. TabBar::_draw_tab invokes StyleBox::get_draw_rect at scene/gui/tab_bar.cpp:909, which calls the script virtual at scene/resources/style_box.cpp:99. CanvasItem::_redraw_callback dispatches the canvas notification when visible in the SceneTree, including the headless canvas path already exercised by extension_virtuals_probe.

After building the Kotlin library, run the shared probe with the locked official binary.

```sh
python3 dev.py build
python3 parity/stylebox-draw-rect/run.py --engine tools/Godot.app/Contents/MacOS/Godot --project test-project --log logs/development/stylebox-draw-rect-kotlin.log
```

For the .NET control, build parity/csharp-reference using the pinned .NET SDK and the official 4.8-stable .NET binary. Keep BuildProfileLifetime.cs available for wrapper collection. The runner substitutes only the script path in the exact shared probe.

```sh
python3 parity/stylebox-draw-rect/run.py --engine /absolute/path/to/Godot_mono.app/Contents/MacOS/Godot --project parity/csharp-reference --csharp --log logs/development/stylebox-draw-rect-csharp.log
```

The expected marker has all five fields true.

```text
STYLEBOX_DRAW_RECT dispatched=true positive=true replaced=true restored=true released=true
```

For actual Metal rendering, use the passive macOS comparison. It uses the
same `TabContainer` input with opt-in asymmetric color bands, verifies the
coordinates after the engine applies the returned height and compares four
frames across both languages. The [stable evidence](../../logs/development/stable-4.8-stylebox-metal/README.md)
has the command, the official headless controls and the observed release counts.
