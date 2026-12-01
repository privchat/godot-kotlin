# Fully qualified custom collection aliases in callable-reference arguments

Baseline `1463a76d4`. A typed callable reference expands through an
explicitly imported function typealias chain. Its argument uses a separately
declared `proof.wrapper.ProjectList<T>`. That declaration directly expands
to `kotlin.collections.List<T>`. Under the real 256-file selection cap the
baseline selects every required source file and both the exact and wider
overloads, but still refuses the custom wrapper argument.

The repair admits a fully qualified wrapper only once the source index
proves a unique selected, top-level, externally visible definition with a
readable package and imports. Its body must be a single direct alias to a
supported Kotlin List, Set, or Map, with the same positional parameters.
The declaration and its dependencies remain part of the existing closure.
The generic parameter and depth caps, candidate closure, clean compiler
requirement and file and byte limits are unmodified. The Kotlin compiler
still checks the resolved expected type and exact overload.

The production index now proves the qualified wrapper and retains the prior
nullable Int path. A hidden omitted wrapper, missing exact overload, an
unqualified wrapper, private or competing declaration, unknown terminal
classifier, unreadable package and wrong arity still refuse. The previous
builtin wrapper source controls also pass.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 custom-wrapper-scope.py /path/to/checkout assert
```

The prepared real beta3 CodeEdit scenario verifies an exact read-only
List<String> overload reached through the qualified wrapper with a nullable
Int control. It also checks an otherwise valid unqualified custom wrapper,
a deliberately omitted wrapper definition, and a deliberately omitted exact
List overload with an Any? overload still present. The buffer, caret and
saved sources must remain unchanged. The fixture selection was also
independently exercised using the real runner's source construction. The
positive snapshots do not include the failure-only chain.

```sh
python3 parity/editor_tooling.py --only kbudgetcustomhopsreference
```


Both engine runs used byte-identical copies of official Godot beta3,
the compiler plugin and the frozen `bc2c4b30` debug library. The fixture
and runner sources were also identical. Only the completion host changed.
The baseline passed nullable Int, missed the custom List destination and exited 1 in 92.2 seconds.
The fixed host opened both exact destinations and exited 0 in 73.3 seconds.
Refusal, editor, caret, disk and budget conditions passed in both runs.
The artifact hashes and wrapper exits are recorded in `result.json`.

The earlier qualified builtin wrapper and nullable formal also passed on the patched
host. Both exact jumps and all refusals held from the real CodeEdit, with
engine and runner exit 0 in 72.9 seconds.
