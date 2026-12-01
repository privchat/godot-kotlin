# Callable reference through generically reordered function aliases

Baseline `1adbc836a`. A typed reference goes through a three-file explicitly
imported chain. Its intermediate declaration is
`typealias TextHop<Input, Output> = TextRoot<Output, Input>`. The
concrete use `ExternalText<Int, String> = ::referencePick` requires the
`(String) -> Int` overload. At the real 256-file source selection cap, the
baseline sees all three overloads and all alias files but refuses to proceed
to the compiler. The unpermuted Int reference still passes.

The patch permits exact permutations of the alias's declared parameters.
Each parameter must occur once and no fixed, nullable, nested or otherwise
transformed argument can enter this proof. The same candidate closure,
package checks, file budgets, eight-link cap and clean compiler acceptance
apply. The Kotlin compiler continues to determine the expected function
type and selected declaration.

The source-only driver exercises the production project index:
```sh
PYTHONDONTWRITEBYTECODE=1 python3 permutation-scope.py /path/to/checkout assert
```
The new String proof and prior Int proof both pass. Duplicate, decorated
and fixed parameters, a competing alias declaration, an omitted
intermediate alias, the omitted exact String overload and an untyped
reference still refuse. The earlier same-package index proof also passes.

The real CodeEdit fixture is ready for the pinned beta3 editor:
```sh
python3 parity/editor_tooling.py --only kbudgetpermutedhopsreference
```
It tests the unpermuted Int control and the exact permuted String destination.
It then checks that the opposite concrete argument order gives an
incompatible return type and cannot jump. A missing intermediate alias and
missing String overload must also refuse. The existing buffer, caret, disk
and budget checks are retained. The two runs used the same pinned beta3
editor, debug library and native compiler plugin copied from frozen
`bc2c4b30`. The fixture and harness were byte-identical and only the
editor host differed. The old engine returned 1 with the String case
missing. The patched engine returned 0 with both exact destinations
and every refusal and preservation check true. No native build ran.
The raw logs and input hashes are recorded in this directory.

The earlier same-package control also passed on the patched host with
the same native artifacts. Both destinations, all refusals and the
unchanged disk were observed, with engine exit 0 in 73.5 seconds.
