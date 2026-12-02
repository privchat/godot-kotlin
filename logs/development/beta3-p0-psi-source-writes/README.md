# Godot beta3 navigation to authored Kotlin write targets

Both sessions drive symbol lookup through official headless CodeEdit on the same over-budget project fixture and unsaved buffers. The frozen baseline includes the verified R150 source-analysis patch. The Kotlin/Native binding and KLIBs match byte for byte. The pinned editor parses the test fixture before the paired tests.

The probe checks direct, compound, prefix and postfix writes in top-level, member and local declarations. Overload resolution points to the actual authored delegate `setValue` or the written ordinary `set(value)` accessor. Four nested local writes check shadowing and restoration, and a typed receiver reaches an external delegate. Kotlin FIR verifies the assignment and local binding before publishing the source location.

Five refusal cases cover a read-only property, an incompatible value, an invisible setter, a valid in-place operation without a setter write, and an omitted most-specific `setValue`. The fixture checks unchanged buffer and file contents. The earlier inferred delegate workflow is rerun as a non-regression control.

Run `python3 parity/editor_tooling.py --only kbudgetpsisourcewrites`. The inferred-delegate control uses `--only kbudgetpsiinferreddelegates`. The manifest includes pinned tool and sidecar hashes, command lines, exit codes and original logs.
