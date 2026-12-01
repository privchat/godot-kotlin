# Same-package typealiases across Kotlin source files

Baseline `486278ff`. A typed reference in an unsaved buffer declares
`val chosen: ExternalInt<Int> = ::referencePick` inside package
`proof.reference`. Another file in that package declares `ExternalInt`.
A second file in the same package declares `IntHop`. The intermediate
alias explicitly imports the terminal ordinary function type. The project
index selects the expected aliases and all exact and wider overloads,
but the stock host rejects the jump under its 256-file selection cap.

The repair uses the complete package and declaration census to follow a
same-package alias across files. It requires one selected witness outside
the requesting buffer, rejects file-private witnesses, preserves the
original visibility and uniqueness checks, and refuses unreadable package
directives before using the census as a proof. The reader still requires
supported explicit type arguments, unchanged positional generic forwarding,
a complete candidate closure, the eight-alias limit and a clean Kotlin
compiler result. It does not expand wildcard-only aliases, implicit hops
starting from an alias declared in the requesting buffer, or broader
receiver and data-flow shapes.

The source-only driver exercises the actual index budget and input paths:
```sh
PYTHONDONTWRITEBYTECODE=1 python3 package-hop-scope.py /path/to/checkout assert
```
The index now proves both Int and String selections. An omitted
intermediate alias, omitted exact overload, private first or intermediate
alias, wildcard-only alias in another package, competing visible alias,
unreadable package directive and untyped reference still refuse. The
previous explicit generic chain also passes the independent source-only
control. The two existing thresholds were not changed.

The patch prepares a real beta3 CodeEdit scenario:
```sh
python3 parity/editor_tooling.py --only kbudgetpackagehopsreference
```
It checks both read-only source destinations and preserves rejection for a
private alias, an omitted intermediate alias and an omitted exact overload.
The two focused sessions reused byte-identical copies of the frozen
`bc2c4b30` beta3 editor, native library and compiler plugin. The fixture
and runner were identical, and the host was the only implementation
difference. No native build ran. The baseline engine failed both exact
jumps and exited 1. The patched engine opened both exact source locations
and exited 0. Both sessions refused the private alias, missing intermediate
and missing overload. The editor and disk were preserved. See `result.json`
and the raw CodeEdit logs for durations and input hashes.

The existing explicit generic import-chain CodeEdit test also passed with
the patched host. Both destinations and all three refusals were observed
with an unchanged buffer and disk. The engine and runner exited 0 in 73.4
seconds of engine time. The raw output is in `codeedit-explicit-chain-control.log`.
