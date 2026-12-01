# Top-level Kotlin extension accessor frames

The official beta3 remote debugger drives a real attached BreakStore instance. A synchronous top-level extension whose non-null receiver is the active Kotlin script stops in its own setter and getter. The receiver is compared by script object identity. The probe calls the same property on a foreign script instance, calls a nullable extension on both a value and null, and calls a scalar extension. Those bodies do not contribute frames. The property result and existing member and concrete-object cases pass.

The stock game and receiver exit successfully, with one caller stop and no top-level accessor frames. The first candidate captured all three expected frames. The fixture compared local value maps using the key set of the first frame; the final assertion includes the caller-local key and checks its absence in the accessor frames. The same candidate binary was reused for the corrected verifier.
