# Frozen beta3 compiler tooling results

Candidate `9bb34b5543376e5824389a9cf04ed9fdd994b74f` ran against the locked official macOS arm64 Godot `4.8.beta3.official.c51ff06e8`. The recorded clean-copy run passed setup, build and the Kotlin/Native gate. The fourth step, `dev.py check --headless`, exited 1 after 4,357 seconds. The ten-step suite did not reach subsequent gates.

- The core CodeEdit session exited 1 after 698.7 seconds. The (1,116-file) graph probe failed to obtain `p5243LeafResult` for `p5243LeafR`. It observed the competing dirty tab. Declaration lookup depends on successful completion in this probe and was therefore skipped.
- The contextual CodeEdit session reached its original 1,080-second watchdog. The last recorded group was the contextual, generic and vararg argument proof with source prefix-budget coverage. This timeout is a separate observation from the core graph failure.

[Recorded CI result](ci-results.json) · [Compiler tooling output](kcompilercompletion.log)
