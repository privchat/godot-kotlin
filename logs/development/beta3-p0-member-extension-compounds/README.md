# Grouped operands of Kotlin member extension operators

A member extension has two IR receivers. The resolved extension receiver represents the source operand before the operator. The dispatch receiver identifies the declaration that owns the extension. Using the extension receiver for the source proof allows the right-hand group to stop after the receiver and any getter or index read, before evaluating the group.

The same source runs a direct `+`, a local `+=`, property and indexed writeback, and an in-place `plusAssign`. Each stop checks the captured counter and the side effects so far. An explicit `.plus(...)` call and the disabled branch are controls. Both builds return the same seven values and side-effect traces. The previous build misses all five source groups.

The [result record](result.json) includes the official beta3 engine identity, the paired Native library and fixture hashes, the debugger snapshots, and the authored regression suite. A separate Kotlin/Native 2.4.21 run tests the same generated functions against both compiler plugin versions.

The property and indexed getters call a stored lambda. The returned lambda’s parameter `mark` still appears in those two remote snapshots. Restoring the caller’s snapshot after a stored lambda returns remains open under P0-03.

```sh
python3 parity/debugger_authored_conditions.py --case member-extension-compounds --log /tmp/member-extension-compounds.log
```
