# Authored braced string interpolation breakpoints

Both builds run the same authored script against the locked official Godot 4.8-beta3 on macOS with a real remote debugger. The baseline misses four authored operand lines. The candidate reaches these stops before evaluation in a regular quoted template, two raw template entries and a scalar read. Locals and the accumulated trace verify which operands have already executed. The pre-existing five stops, output values, side-effect order and terminal ownership remain identical. The old inactive branch remains unhit. Independent controls exercise split string concatenation and structured indexing.

Use the locked beta3 editor with a freshly deployed Kotlin/Native debug binding.

```sh
python3 dev.py build
python3 parity/debugger_authored_conditions.py --case structured-template-operands --log /tmp/structured-template.log
python3 parity/debugger_authored_conditions.py --case mixed-template-concat --log /tmp/mixed-template-concat.log
python3 parity/debugger_authored_conditions.py --case structured-index-operands --log /tmp/structured-index.log
```
