# Default collection imports in callable-reference typealias wrappers

The official Godot beta3 CodeEdit project exceeds the 256-file snapshot budget. Its unsaved typed reference selects an overload whose expected type reaches project wrappers with ordinary Kotlin `Map`, `List` and `Set` default imports. The stock host refuses the jump. The amended host opens the exact `Map<Int, List<Set<String?>>>` overload in ZString.kt and preserves the caret, dirty buffer and disk script. A same-package collection shadow, a private alias and an omitted declaration still refuse lookup. The existing fully qualified multiline chain is a separate positive control.

The proof extends only to top-level wrapper declarations with accounted-for type parameters and a fully enumerated project scope. It refuses implicit collection binding when a same-name declaration, an explicit conflicting import, a star import, an unreadable scope or an external source root can participate. Binary scope must be standalone or have a pinned, matching and complete empty Gradle attachment manifest. A refused ordinary request performs no new attachment read. The new proof and the compiler share one attachment snapshot.

Run from the repository root after preparing the locked engine and build.

```sh
python3 -B parity/editor_tooling.py --only kbudgetdefaultcollectionchain
python3 -B parity/editor_tooling.py --only kbudgetmultilinealiaschain
python3 -B logs/development/beta3-p0-default-collection-reference-chain/scope.py . candidate
python3 -B logs/development/beta3-p0-default-collection-reference-chain/model.py .
```
