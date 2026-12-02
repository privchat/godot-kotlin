# Godot beta3 navigation in a generic author class

The official headless editor runs symbol lookup through its built-in CodeEdit. Both sides use the same unsaved fixtures, locked engine and native library. The baseline includes the verified R146 initialization change. The fixture exceeds the default file budget with unrelated Kotlin files.

The authored class has two upper bounds and inherits through a generic bridge with constructor arguments. The probe checks the most-specific overload in a constructor default and parent argument, generic substitution in a property initializer and ordinary members, bound member lookup in the init block, and exact locations for inline and where upper bounds. Three type uses point to the active class parameter even though the imported package contains a class with the same name. The four refusal cases cover a private member, an incompatible argument, malformed source and an omitted more-specific declaration. The active file and temporarily displaced declaration are checked against their initial disk contents.

Run `python3 parity/editor_tooling.py --only kbudgetpsigenericowners`. The non-generic shadowing control uses `GODOT_KOTLIN_EDITOR_PROBE_FOCUS=initializer_shadow python3 parity/editor_tooling.py --only kbudgetpsiinitialization`. The result records engine and sidecar hashes, exit codes and original output.
