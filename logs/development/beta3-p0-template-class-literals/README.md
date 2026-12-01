# Class literal operands in multiline Kotlin templates

Both Kotlin/Native builds use the same script fixture, remote debugger driver, and locked official Godot 4.8-beta3 macOS arm64 engine. The stock compiler misses the authored operand line for the static class reference after inline comments and for the dynamic class reference inside a multiline group. The repair anchors each stop to the Kotlin lexer's actual template operand and verifies the compiler's expression span ends in `::class`.

The candidate retains all nine existing stops and reaches both new stops before operand evaluation. The dynamic receiver side effect runs once after the stop. Local values, existing return values, inactive branch behavior, and terminal ownership pass. Separate controls cover split dynamic class references and string concatenation.

```sh
python3 dev.py build
python3 -B parity/debugger_authored_conditions.py --case structured-template-operands --log /tmp/kotlin-template-class.log
python3 -B parity/debugger_authored_conditions.py --case split-class-references --log /tmp/kotlin-split-class.log
python3 -B parity/debugger_authored_conditions.py --case mixed-template-concat --log /tmp/kotlin-mixed-template.log
```
