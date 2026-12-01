# Mixed template and string-literal concatenation breakpoints

The locked Godot beta3 game and its remote debugger run the same authored Kotlin script before and after the compiler change. Stock misses the continuation line when a string template has a plain string literal on either side of a split plus. The candidate stops at both author lines with the expected local scalar and the already executed left operand trace. Both builds preserve the exact program results and side-effect order. The remaining cases check ordinary calls, two templates, grouped operands, a grouped chain and a same-line control. Independent controls exercise structured interpolation and earlier top-level accessors with a two-template return.

Run from the repository root with the locked beta3 editor installed and a freshly deployed Native binding.

```sh
python3 dev.py build
python3 parity/debugger_authored_conditions.py --case mixed-template-concat --log /tmp/mixed-template-concat.log
python3 parity/debugger_authored_conditions.py --case structured-template-operands --log /tmp/structured-template.log
python3 parity/debugger_authored_conditions.py --case property-top-level-extension-accessors --log /tmp/template-return.log
```
