# Nested inline upper bounds in the beta3 CodeEdit source index

An unsaved Kotlin function declared a receiver with the inline upper bound `T : ZGroupedBudgetGeneric<Map<String, List<ZGroupedBudgetPayload>?>>`. Its type parameter list also declared the unbounded `V`. The fixture wrote 260 unrelated same-package sources to exceed the existing 256-file index. The scoped command was `python3 parity/editor_tooling.py --only kbudgetinlinebound`.

On stock `30042ef2`, Godot 4.8.beta3.official.c51ff06e8 exited 1 in 112.1 seconds. The simple direct call found its declaration. The grouped receiver and its nullable safe call both failed to open a preview. The bounded header proof could not read nested angle brackets in an inline declaration.

With the bounded reader, the same official editor exited 0 in 76.5 seconds. CodeEdit opened the correct `Int` and substituted `T` method declarations in read-only previews. An invalid argument, a computed receiver and a nested type omitted from the compiler input all refused navigation. The refusals kept the active buffer and caret in place, and the authored disk source was unchanged. The comparison used the same installed debug Kotlin/Native binding and changed only the Python compiler helper plus the reproducible probe entry.

The reader uses the existing bounded anchor-type parser. It checks the inline list as a whole, retains the same closure and scanner budgets, and leaves annotations and function types in inline bounds outside this proof. Duplicate declarations and unreadable inline lists remain refused. Existing named and parameterized where-bound CodeEdit probes also passed. The source-index regression checked 111 cases and 790 assertions with zero failures.

[Baseline](before.log) · [After](after.log) · [Where-bound control](where-control.log) · [Plain and intersection control](plain-bound-control.log) · [Index control](index-control.log)

[Recorded exits and hashes](result.json)

The final explicit-only mode was rerun after its registration was limited to the named command. It returned the same successful results under the unchanged probe deadlines. [Final command](final-command.log)
