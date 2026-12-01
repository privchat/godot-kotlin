# Godot beta3 late-buffer CodeEdit

The official macOS arm64 beta3 context budget session reproduced P5-261. CodeEdit offered neither the inferred member nor its exact source coordinate after the long editor comment. The previous P5-260 short receiver probe had passed in the same session. The contextual editor later reached its original 1,080-second watchdog.

The focused repro used the same 1,116-file Gradle fixture and the original P5-261 active buffer. It sampled 366 times on the main thread for one second during completion. Every sample reached `gdVirtualCompleteCode` and `completionTarget` at `ScriptCompletion.kt:114`. The dominant stack was `Regex.find → NegativeLookBehindSet.tryToMatch → LookBehindSetBase.matchPrefix → AbstractSet.findBack`. The scan ran on the masked buffer before any Native compiler request could start.

Qualified annotation recognition now matches from the final authored `@` and label recognition checks the four possible keyword suffixes. The preceding token boundary uses the same Unicode letter and number classes, underscores and backticks, including supplementary code points. The compiler source, source-index inputs and original request deadlines stay intact.

[Earlier formal failure](formal-context-late-buffer-before.log) · [Focused main-thread sample](baseline-main-thread-sample.txt)

The repaired focused session on `d5108b8d` plus the source patch exited 0 in 11.0 seconds with both receiver completion and exact source lookup true. It used the same 800 decoy tokens inside the comment and 17,000-character padding with the original CodeEdit observation windows. The focused entry uses `GODOT_KOTLIN_EDITOR_PROBE_FOCUS=compiler_late_buffer python3 parity/editor_tooling.py --compiler --only kcompilercompletion` to exercise only the identical P5-261 workflow.

[Focused pass](scoped-fixed.log) · [Debug deployment](deployment.json)

All seven compatibility controls exited 0. The ordinary and qualified annotation menus, named argument menu, annotation argument labels, and return, loop and `this` label jumps each used their existing real CodeEdit workflow. The result lists per-session engine times, markers and log hashes.

[Recorded results](result.json)
