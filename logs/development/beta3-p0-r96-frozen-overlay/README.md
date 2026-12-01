# Frozen Godot beta3 editor overlay failure

The ten-step headless run on `ac686e461d5e99eb0b90fb97469822b0f22cd7a7` passed setup, the Native build and the Kotlin/Native gate. Step four exited 1 in `editor-compiler-graph` after the separately budgeted editor process returned 1. The graph invocation took 778.3 seconds, including 716.5 seconds inside Godot.

The initial dirty-tab completion returned no options for `base_`. The subsequent revision of that tab and the independent graph of 1,116 source files passed, and the disk contents stayed unchanged. The acceptance run stopped before both exports, the official C# comparison and the Analysis API stages.

[Raw editor log](kcompilercompletion.log) · [Selected markers](markers.log) · [CI result](frozen-ci-results.json)
