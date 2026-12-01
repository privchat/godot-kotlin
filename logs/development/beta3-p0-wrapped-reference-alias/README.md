# Callable references through nullable and wrapped generic alias arguments

Baseline `2d72fbaac`. Under the existing 256-file selection cap, the
stock host refuses typed callable references with either of these alias hops.
The selected files contain the exact and wider overloads and the complete
three-file alias chain.

```kotlin
typealias IntHop<T> = IntRoot<T?, kotlin.Int>
typealias StringHop<T> = StringRoot<kotlin.collections.List<T>, kotlin.Int>
```

The repair reuses the bounded Kotlin type reader. The new argument admission
recognizes a declared formal, a fully qualified builtin, or a fully qualified
Kotlin List, Set, or Map with supported arguments. Kotlin determines the
resulting nullability and overload. Every declared formal must still appear.
The candidate closure, proof budgets, clean compiler requirement, package
checks and eight-alias limit are unchanged. The reader still declines
unqualified or custom wrappers, projections, star arguments, function types
inside forwarding arguments, and applying nullability to the whole alias.
Its existing type depth cap and top-level four-argument bound still apply.

The production index driver proves the nullable Int, List<String> and nested
Map/List cases with their corresponding selected overloads. It keeps an
omitted intermediate or winner, a file with a competing alias, an untyped
reference, a valid custom wrapper, unspecified wrapper qualification, a
projection, a star, excessive nesting and a dropped formal refused.
Prior indexed same-package, repeated and fixed-argument controls also passed.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 wrapped-scope.py /path/to/checkout assert
```

The prepared official beta3 CodeEdit fixture requires an exact read-only
source jump to the nullable Int and qualified List<String> overloads. A
defined custom alias that expands to the same List must remain refused.
It also checks omitted intermediate and omitted exact List overload with
a wider Any? candidate present, plus unchanged buffer, caret and saved text.

```sh
python3 parity/editor_tooling.py --only kbudgetwrappedhopsreference
```


Both engine runs used byte-identical copies of official Godot beta3,
the compiler plugin and the frozen `bc2c4b30` debug library. The fixture
and runner sources were also identical. Only the completion host changed.
The baseline missed both exact destinations and exited 1 in 110.2 seconds.
The fixed host opened both exact destinations and exited 0 in 74.2 seconds.
Refusal, editor, caret, disk and budget conditions passed in both runs.
The artifact hashes and wrapper exits are recorded in `result.json`.

The previous repeated and fixed-argument paths also passed on the patched
host. Both exact jumps and all refusals held from the real CodeEdit, with
engine and runner exit 0 in 73.1 seconds.
