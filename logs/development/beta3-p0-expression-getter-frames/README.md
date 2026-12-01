# Godot 4.8-beta3 expression-bodied getter frames

The official headless game and remote debugger exercised a multiline brace-less conditional getter and a single-line arithmetic getter. Both have compiler-resolved return expressions and lack statement hooks. The old library reaches the caller stop and produces the correct result but misses both getter stops. The new library reaches both getter operands before evaluation, using the matching script instance and the authored getter's frame. The caller's frame and four named values are intact on return. No extra stop occurs for another instance or for a getter invoked by debugger inspection.

Existing statement-bodied accessor, accessor continuation, nested inline callback and stored-callback scope probes also pass. The two builds use the same Kotlin fixture and pinned engine. [Engine identity, stacks, exits and raw log digests](result.json)
