# Frame ownership for stored Kotlin callbacks

A Kotlin lambda can outlive the engine call that created it. On the prior runtime, its statement breakpoint repainted a different active method in the same source file. At the next operand breakpoint in that method, the debugger returned the old lambda's parameters and locals. The bug reproduced for both normal callback completion and a caught throw.

For a non-suspend stored Unit lambda with statement hooks, the compiler now captures an opaque identity for its author invocation. It refers to no Godot object, frame or borrowed argument. A callback cannot report its statements as a different invocation's lines. A nested registered method entered through Godot still gets a real frame and stops independently. The caller's line, locals and mask are restored on exit. This preserves supported same-invocation stops; it does not synthesize a Godot frame for detached callbacks.

The official macOS beta3 headless game and remote receiver record the entire stack. The fixture stops in a nested real engine call and at the invoker's next grouped operand, on normal and exceptional paths. Its stored callback's breakpoint is registered and must not fire under the unrelated invoker. The lower frame keeps the last pre-callback line already reported by the private getter; only actual Godot method entries get independent frames. The old reproducer borrowed the nested engine Callable during registration so it intentionally does not count a nested engine call; it reproduces the false stop and local contamination independently of that call. The final fixture supplies the engine Callable during the invoker's lifetime. The separate compiler recording control checks repeated entry to the same declaration and verifies that neither hook filtering nor exceptional restoration changes the callback's ordinary side effect. Its coroutine control intentionally yields and resumes: the unguarded version blocks the invoker while suspended and exits 1; the final compiler excludes that callback from scope wrapping and exits 0. Direct Kotlin helpers and callbacks without their own Godot frame still lack independent attribution.

```sh
python3 parity/debugger_authored_conditions.py --case foreign-stored-lambda-snapshot --log /tmp/foreign-stored-lambda.log
```

The complete 167-case synchronous remote suite ran before the suspend exclusion. The final Native library was then rebuilt and rerun against five focused remote cases, including the old same-invocation case, and the terminal controls. Both artifact identities and the individual exits are in [result.json](result.json).

A separate terminal check exposed a stale existing expectation. Both the pre-fix and the final artifact stop at the same custom-inline lines and show `total=5` after the author executes `total += 2` from `n=3`. They also return the same value (79) and finish the scene cleanly. The verification now expects the value written by that expression.
