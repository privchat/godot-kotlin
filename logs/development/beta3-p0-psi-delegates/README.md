# Godot beta3 navigation in Kotlin delegated properties

The official headless editor drives symbol lookup through its built-in CodeEdit with an unsaved buffer and an over-budget source index. Both sides use the same fixtures and exact native library. The baseline is the exact integrated R147 source. The locked engine first parses the test plugin without running it.

The cases check the most-specific factory in explicitly typed top-level, mutable member and immutable local delegated initializers, including inherited `this` and `super`. Reads check the declaration of the top-level, member, shadowing local and imported cross-file property. The fixture separately displaces `provideDelegate`, `getValue`, and `setValue` beyond its priority header. Each displaced operator has a legal fallback proved by compiling the same fixture without that operator. The editor must refuse those lookups instead of interpreting the partial code. It also refuses an incompatible argument and preserves the authored buffer and original file bytes.

Run `python3 parity/editor_tooling.py --only kbudgetpsidelegates`. The neighboring non-delegated initializer control uses `GODOT_KOTLIN_EDITOR_PROBE_FOCUS=initializer_shadow python3 parity/editor_tooling.py --only kbudgetpsiinitialization`. The manifest records tool and artifact hashes, exact exit codes and original Godot output.
