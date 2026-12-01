# Public Kotlin property accessor debugging on Godot beta3

The public getter and setter use the same frame contract as private authored instance accessors. The runtime verifies receiver identity, refuses debugger inspection reads, and restores the caller in a finally block.

The same headless editor debugger protocol and source run against both Kotlin/Native builds. The baseline reaches only the caller's final statement. The candidate stops at the setter's authored breakpoint, steps to the unmarked assignment, stops inside the getter, and returns to the caller on both the normal and throwing path. The calls on another Kotlin object complete without adding a stop. The unregistered object appears as a named NIL value in the caller snapshot, alongside its readable scalar locals. The intermediate build with only the frame change verifies that this is an independent snapshot defect. The exact stack, local values, order of effects and zero live instances are tested alongside five regressions.

Run `python3 parity/debugger_authored_conditions.py --case property-public-accessor-independent-frame --log <path>`. [Exits, source and artifact hashes](result.json)
