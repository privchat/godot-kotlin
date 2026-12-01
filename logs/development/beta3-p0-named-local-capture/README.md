# Named local function capture refresh on Godot 4.8-beta3

The official beta3 remote debugger can stop in a named local function with the current value of a captured scalar. Previous runs of the same property and indexed fixtures stopped on the correct line while displaying an earlier value of `observed`. Both engine processes exited 0 and the old driver failed the snapshot assertion.

The compiler matches an authored local function and the existing generated statement hook. It supplies direct reads of initialized captured scalars, plus the local's supported arguments and scoped bindings, to the enclosing engine frame. The temporary snapshot gives lexical bindings precedence for that stop. The following caller stop recovers the caller's argument and excludes the local arguments.

The property and indexed probes compare the trace before entry, on two local statements, and after the call returns. The shadow fixture covers NIL and an integer under the same argument name as the caller. On the following caller stop the original 1 and 2 are visible. The exact generated Kotlin/Native excerpts also pass same-source before, without-mask, and final controls. The compiler control records direct snapshots with a test frame. The remote runs exercise the official engine's actual stack and transport.

```sh
for case in named-local-capture named-local-capture-index named-local-capture-shadow; do
    python3 parity/debugger_authored_conditions.py --case "$case" --log "/tmp/$case.log"
done
```

[Result, commands and binary provenance](result.json) · [Full suite status](suite-status.log)
