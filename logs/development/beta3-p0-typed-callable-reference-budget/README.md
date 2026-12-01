# Typed callable-reference navigation within a partial index

The official Godot 4.8-beta3 macOS arm64 headless editor emitted real CodeEdit `symbol_lookup` signals from its active unsaved Kotlin tab. The disposable project includes 260 unrelated sources and three overloads with `Int`, `String`, and `Any` input. The `Int` and `String` function types must open the corresponding declaration in a read-only CodeEdit preview. The untyped overloaded expression and an incompatible return type must refuse. Moving the `Int` declaration past the scanner's 16 KiB header leaves the `Any` fallback in the selected corpus and requires refusal. The probe also checks the original tab's source and caret, the on-disk active script, and restoration of the fixture.

Run `python3 parity/editor_tooling.py --only kbudgetcallablereference` from the project root. The base for the two headless runs was `4866dbf1`. Both runs used the same fixture and identical Godot, native extension and compiler plugin binaries. The candidate changes the Python editor host. The original host uses the same version of the probe as the candidate.

The selection check observed exactly 256 selected files. When the exact source was present, native FIR returned its declaration. When it was absent, the index proof rejected the response despite the surviving `Any` fallback. `python3 parity/editor_index_selection.py` completed 111 cases and 790 checks with zero failures.

This workflow covers a written ordinary function type on a direct top-level `val`. Bound, wrapped, inferred, suspend and other reference forms still require a complete source index. Completion menus keep their existing coverage requirement. The file, byte and depth budgets and editor timeouts are unchanged.
