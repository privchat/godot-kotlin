# Stack ownership for value-returning stored lambdas

A stored synchronous lambda with a non-Unit return type can execute after its defining Godot invocation has ended. Without a callback scope its source statement hooks report the lambda as part of a different active Godot method and can leave its locals in that method. The previous compiler control reproduces this even when the author and later invoker share the same method declaration.

The debug compiler now applies the existing invocation-identity guard when a stored non-Unit lambda has a proven explicit IR return to that lambda. The guarded body retains that return and its original value. The scope is restored on normal return, labelled nullable return and exception. The same-invocation case still reports its statement hooks; nested entries through Godot get their actual frame. The guard does not manufacture a frame for detached Kotlin callbacks, cover IR-only callbacks, or hold a borrowed scope across suspension.

`compiler-fixture.kt.txt` and `compiler-runtime.kt.txt` form the paired standalone control using the pinned Kotlin/Native 2.4.21 compiler and real registrar. The official beta3 probe uses a real headless Godot game and its remote debugger. It checks statement breakpoint suppression, nested Kotlin entry and caller stepping, the callback result and side-effect sequence, invoker locals, and zero live script instances when done.

```sh
python3 parity/debugger_authored_conditions.py --case foreign-returning-lambda-snapshot --log /tmp/foreign-returning-lambda.log
```
