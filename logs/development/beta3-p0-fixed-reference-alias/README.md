# Callable references with repeated or fixed generic alias arguments

Baseline `45ec38e95`. The active unsaved Kotlin source declares the expected
function type through a bounded chain of aliases. One hop repeats a
declared parameter, turning `IntRoot<N, N>` into `(Int) -> Int` for the Int
case. Another hop supplies `kotlin.Int` explicitly, turning
`TextRoot<String, kotlin.Int>` into `(String) -> Int` for the String case.
The original host declines both jumps at the actual 256-file selection
cap even when the full alias chain and the exact and wider overloads fit.

A forwarding hop may now reuse its declared parameters or add fully
qualified types from the existing builtin list. Every formal parameter
must still be represented. The proof carries the witnessed hop's actual
arity to the next declaration and leaves the type expansion to Kotlin.
The file and byte budgets, eight-link cap, visibility rules, complete
candidate closure and clean Kotlin compiler requirement are unchanged.
Wrapped, nullable, arbitrary fixed classifiers and dropped parameters are
outside this proof.

The source selection driver checks three positive forms, including a
fully fixed zero-formal alias. It also checks omission of an intermediate
alias or exact overload, competing aliases, untyped references, and the
unsupported argument forms. Run it on a disposable checkout with:
```sh
PYTHONDONTWRITEBYTECODE=1 python3 fixed-scope.py /path/to/checkout assert
```

The real beta3 CodeEdit fixture checks repeated and partially fixed
generic arguments in the two successful destinations. It also checks an
incompatible return type after repetition, a missing intermediate alias,
and an omitted exact String overload with a wider Any overload present.
Both the saved content and current editor must remain unchanged.
```sh
python3 parity/editor_tooling.py --only kbudgetfixedhopsreference
```

Both engine runs used byte-identical copies of official Godot beta3,
the compiler plugin and the frozen `bc2c4b30` debug library. The fixture
and runner sources were also identical. Only the completion host changed.
The baseline missed both exact destinations and exited 1 in 109.7 seconds.
The fixed host opened both exact destinations and exited 0 in 74.1 seconds.
Refusal, editor, caret, disk and budget conditions passed in both runs.
The artifact hashes and wrapper exits are recorded in `result.json`.

The previous generic parameter permutation also passed on the patched
host. Both exact jumps and all refusals held from the real CodeEdit, with
engine and runner exit 0 in 73.1 seconds.
