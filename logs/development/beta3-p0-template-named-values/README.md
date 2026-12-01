# Singleton and enum entries in multiline Kotlin templates

The same fixture, debugger driver, tool lock, and official Godot 4.8-beta3 macOS arm64 binary were used with the stock and repaired Kotlin/Native compiler. The stock plugin reached the eleven existing template stops, while missing authored singleton, qualified Unit and enum-entry lines. The candidate verifies a lexed long-template operand and an explicit identifier chain whose final name matches the resolved IR declaration. The gate keeps compiler-synthesized reads out of the authored location map. Kotlin/Native 2.4.21 gives the enum IR only the entry member span, as shown in the separate compiler witness. A token-proven dotted qualifier restores the first authored operand location on the same line.

The candidate reaches all fourteen stops. The singleton and Unit stop after the first interpolation's side effect, and the enum stops before the trailing interpolation. The unopened enum branch stays silent. Runner, game and remote receiver exits, exact local values, side-effect traces and artifact hashes are in the result. String concatenation and structured index reports are independent controls.

```sh
python3 dev.py build
python3 -B parity/debugger_authored_conditions.py --case structured-template-operands --log /tmp/kotlin-template-named-values.log
python3 -B parity/debugger_authored_conditions.py --case mixed-template-concat --log /tmp/kotlin-mixed-template.log
python3 -B parity/debugger_authored_conditions.py --case structured-index-operands --log /tmp/kotlin-structured-index.log
```
