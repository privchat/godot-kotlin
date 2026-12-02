# Renamed collection imports in over-budget CodeEdit navigation

The real CodeEdit fixture imports two project collection wrappers under renamed identifiers. One wrapper imports `kotlin.collections.Map` under another renamed identifier. The index proves that each short name binds to its unique source dependency or a pinned Kotlin collection. The compiler then resolves the expected `Map<Int, List<Set<String?>>>` callable reference to the exact overload in `ZString.kt`.

The stock host and candidate use identical official beta3 Godot, runner, test GDScript, compiler plug-in and native artifacts, with independent temporary editor projects. The CodeEdit checks preserve the dirty buffer, caret and disk contents and still refuse private, omitted and shadowed references. The ordinary-import regression is rerun against the candidate. The input hashes identify the retained Native artifacts. This host-only change runs against both sides without a native rebuild.

The accompanying proof cases exercise collisions, private, omitted and missing rename targets, star imports, unused aliases, qualifiers and external root scope. Any renamed binding in this workflow must be used in the proved alias right-hand side, with its source and standard imports checked in the established closed project scope.

```sh
python3 -B parity/editor_tooling.py --only kbudgetrenamedcollectionchain
python3 -B parity/editor_tooling.py --only kbudgetimportedcollectionchain
python3 -B logs/development/beta3-p0-renamed-collection-reference-chain/scope.py "$PWD" candidate
```
