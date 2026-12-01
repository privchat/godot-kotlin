# Multiline type aliases in callable-reference expected types

The official Godot 4.8-beta3 CodeEdit probe uses an unsaved typed callable reference in a project beyond the 256-file budget. The selected alias starts on the next line after its equals sign. Its fully qualified forwarding hop, nested collection wrapper and terminal function type also span lines. The candidate follows the complete type through the selected source files and opens the exact `Map<Int, List<String?>>` overload in ZString.kt. The baseline refuses the jump.

Both engine runs check private, omitted and absent declarations and retain the original disk script, caret and dirty editor buffer. The 25 scope cases include the existing single-line proof, separate multiline forwarding, wrapper and terminal types, and conservative refusal of malformed, projected, unbounded, invisible and ambiguous dependencies. The engine, Native library, compiler plugin and input fixtures are identical.

Run from the repository root after preparing the locked engine and debug build.

```sh
python3 -B parity/editor_tooling.py --only kbudgetmultilinealiaschain
python3 -B logs/development/beta3-p0-multiline-reference-alias-chain/scope.py . candidate
```
