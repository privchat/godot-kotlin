# Callable-reference selection through a renamed expected type

The official Godot 4.8 beta3 CodeEdit looks up `::referencePick` with the annotated expected type `Selected<String>`. The active buffer imports `proof.reference.ExternalString as Selected` alongside one explicit import of `referencePick`. More than 256 Kotlin files make the source snapshot incomplete, so a jump needs the candidate-closure proof.

The stock host declines the jump. The candidate host opens the exact `Map<Int, List<String?>>` overload in `ZString.kt`. The caret, unsaved buffer and on-disk active script are preserved. Both hosts refuse private, absent and omitted alias declarations or dependencies, and an alias occurrence outside the expected annotation. The index-only checks cover conflicting imports, an additional use, a declaration collision, wrong arity, and an unsupported projection.

The official Godot binary, compiler plug-in, Kotlin/Native artifacts, fixture and runner are byte-identical across the two runs. The host and the source baseline are independent of the earlier native build used in both runs. The real engine exit status and the runner's status are recorded separately.

```sh
python3 -B parity/editor_tooling.py --only kbudgetrenamedexpectedalias
python3 -B renamed-fixture-scope.py /path/to/checkout after
```
