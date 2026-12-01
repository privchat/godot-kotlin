# Temporary statement snapshots in stored Kotlin lambdas

An existing statement hook can write a stored lambda’s parameter into the active engine frame. A property or indexed getter can invoke that lambda and then return to an authored operand continuation. The previous build left the returned lambda’s parameter visible.

For a lexically owned Unit lambda with generated statement hooks, the compiler saves the caller snapshot through the existing source, method and declaration-line check. A `finally` restores that snapshot. The breakpoint inside the lambda continues to show its parameter. The caller’s next continuation has the current captured scalar and excludes the returned parameter. The independent fixture covers regular and exceptional callback exits.

The [result record](result.json) includes the strict same-method before and after runs, a separate normal-and-throw Godot case, and the entire authored debugger suite. The pinned Kotlin/Native recording-hook control preserves the returned values and side-effect sequence and acquires a snapshot only for a matching active method. Foreign-frame and asynchronous callback behavior remains a separate scope.

```sh
python3 parity/debugger_authored_conditions.py --case stored-lambda-snapshot --log /tmp/stored-lambda-snapshot.log
```
