# Godot beta3 Kotlin constructor and initializer navigation

The official headless editor runs symbol lookup through its built-in CodeEdit with an unsaved buffer and enough unrelated Kotlin sources to exceed the default file budget. The frozen baseline and candidate use the same fixtures and native build. The probe checks exact source lines for calls and local parameter references inside primary constructor defaults, parent constructor arguments, secondary constructor delegation arguments, a member initializer, an init block, and a top-level initializer.

Lookups refuse an instance receiver before construction, a parameter declared after its default argument, incomplete syntax, and a more-specific source declaration omitted by the index header budget. The active file and the temporarily displaced candidate are restored and checked against disk copies. A focused init block shadows a constructor parameter with a local variable of the same name. The probe checks the local receiver inside the block and the constructor parameter after exiting it.

Run `python3 parity/editor_tooling.py --only kbudgetpsiinitialization`. Set `GODOT_KOTLIN_EDITOR_PROBE_FOCUS=initializer_shadow` to rerun the same-name case. The previous inherited-member control runs with `--only kbudgetpsiinheritance`. The checked-in results include exact tool hashes, exits and Godot output.
