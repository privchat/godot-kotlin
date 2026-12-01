# Closed collection-alias forwarding in callable-reference navigation

The official Godot 4.8 beta3 CodeEdit fixture resolves a callable reference from the unsaved buffer through a fully qualified wrapper chain. Its outer alias adds `kotlin.Int`. Its inner alias reverses the value and key type positions. The expected overload takes `Map<Int, String>`, and a wider `Any?` overload is present.

The stock host misses the exact map overload and passes the nullable Int control. With the same engine, Native library, compiler plugin and fixtures, the candidate reaches both exact overloads. CodeEdit still refuses the unqualified wrapper, an omitted inner alias and an omitted exact overload. The saved source, current text and caret remain in place.

The partial-index proof accepts a hop when every formal occurs in its arguments and each other argument is a fully qualified Kotlin built-in. Named wrappers remain limited to eight qualified, unique, visible and selected declarations, ending in a Kotlin List, Set or Map with the expected arity. Additional index tests cover reordered and repeated formals, fixed built-ins and arity changes, as well as dropped formals, unknown or unqualified types, projections and open dependency chains. The file and byte budgets are unchanged. The Kotlin compiler chooses the overload.

```sh
python3 -B parity/editor_tooling.py --only kbudgetmappedhopsreference
python3 -B wrapper-forwarding-scope.py /path/to/checkout after
python3 -B fixture-scope.py /path/to/checkout after
```
