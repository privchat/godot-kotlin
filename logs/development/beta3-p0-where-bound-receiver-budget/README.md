# Source navigation to upper bounds in a Kotlin where clause

The official Godot beta3 headless editor exercises a real CodeEdit symbol lookup in an unsaved buffer. The same-package fixture adds 260 unrelated files and places the receiver class and a second upper bound in separate files. The default Kotlin/Native FIR compiler still sees at most 256 closed source files.

The baseline misses a grouped member call constrained by a single where bound and a nullable intersection receiver's Double overload on the second bound. The candidate opens both exact declarations. Both hosts find the direct non-generic control, decline a wrong argument, computed receiver and parameterized upper bound, and leave the active disk file unchanged.

The separate census control forces each bound out of the compiler snapshot one at a time and verifies that the candidate refuses both incomplete closures. The source-index regression passes all 99 cases and 711 checks.

Run the engine probe with `python3 parity/editor_tooling.py --only kbudgetboundedreceiver`.
