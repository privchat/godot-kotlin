# Imported collection wrappers in over-budget CodeEdit navigation

The host follows ordinary imports and same-package top-level aliases inside an established collection alias chain. A bare wrapper must resolve to a single witnessed source alias or a pinned standard collection. The proof still requires its entire bounded dependency closure, a source census with no unresolved library models, and a compiler-confirmed coordinate. Star imports, competing imports or declarations, missing and omitted targets, private dependencies, cycles and unsupported arguments remain outside this proof.

The real CodeEdit probe indexes more than 256 files. Its typed callable reference traverses an explicitly imported generic wrapper, a same-package typealias in another file and an explicit Kotlin collection import. It then accepts the visible `Map<Int, List<Set<String?>>>` overload in `ZString.kt`, preserves the caret, dirty buffer and disk file, and repeats the private, omitted and shadow declaration refusals. The previous default-import collection workflow is also rerun on the candidate.

Reproduce after preparing the pinned artifacts. Projection, declaration collisions, closed-scope controls and absent declarations have supplementary host-level cases.

```sh
python3 -B parity/editor_tooling.py --only kbudgetimportedcollectionchain
python3 -B parity/editor_tooling.py --only kbudgetdefaultcollectionchain
python3 -B logs/development/beta3-p0-imported-collection-reference-chain/scope.py "$PWD" candidate
```
