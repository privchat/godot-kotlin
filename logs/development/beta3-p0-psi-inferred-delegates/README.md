# Godot beta3 navigation through inferred Kotlin delegates

Both runs drive symbol lookup through official headless CodeEdit using the same unsaved buffer fixtures and over-budget source index. The frozen baseline has the verified R149 editor analysis patch. The fixture passes the pinned engine's script parse check. The native, KLIB and interop files match between both runs.

The positive cases cover inferred top-level, member and local delegates, mutable top-level property types, Kotlin standard-library `lazy` with trailing and named initializer lambdas, captured constructor input, and reads through inferred property types. Member and local bindings of the same name are distinguished. For the zero-argument supplier, the compiler verifies the standard-library call and its exact source span.

The refusal cases use an imported same-name `lazy` with a different lambda receiver, a more-specific producer returning a different authored class, and an omitted implicit delegate getter. The source buffers and displaced file bytes are checked. The previous explicit-type delegation workflow is rerun as a control.

Run `python3 parity/editor_tooling.py --only kbudgetpsiinferreddelegates`. The explicit-type control uses `--only kbudgetpsidelegates`. The manifest records exact engine and sidecar hashes, exits and original output.
