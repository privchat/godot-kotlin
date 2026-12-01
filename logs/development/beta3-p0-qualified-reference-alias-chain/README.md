# Fully qualified hops in callable-reference expected types

In the official Godot 4.8-beta3 CodeEdit, an unsaved buffer declares an expected `QualifiedChain<String>` for `::referencePick`. The imported alias reaches its function type through two fully qualified typealias RHS hops. More than 256 Kotlin files make the source snapshot incomplete. The baseline refuses the jump. The repaired host selects the exact `Map<Int, List<String?>>` overload on the declaration in ZString.kt while preserving the active caret, dirty editor buffer and disk script.

Both engine runs check that the private, absent and omitted alias targets remain refused. The proof fixture also checks same-file qualified hops, nongeneric hops, a shadowing package prefix, duplicate declarations, wrong arity, private and absent intermediate hops, a cycle and unchanged explicit and renamed import behavior. Engine, Kotlin/Native inputs, compiler plugin and fixtures are identical between the two engine runs.

Run from the repository root with the locked engine and debug build prepared.

```sh
python3 -B parity/editor_tooling.py --only kbudgetqualifiedaliaschain
python3 -B logs/development/beta3-p0-qualified-reference-alias-chain/scope.py . candidate
```
