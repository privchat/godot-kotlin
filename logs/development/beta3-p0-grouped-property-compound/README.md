# Property compound assignment debugging on Godot 4.8-beta3

Kotlin/Native 2.4.21 compiled the same generated fixture with the previous and current debugger plugins. The previous plugin emitted no hooks at the authored right operand's opening group and emitted two hooks on an inner call line. The current plugin emitted 13 hooks at the authored groups. Both runs completed with the same values and side effects. The [result manifest](result.json) records the source and library hashes.

The official macOS arm64 beta3 remote debugger stopped after evaluating the getter and before evaluating each grouped right operand. Coverage includes the five arithmetic writebacks, a successful and skipped safe-call branch, and in-place `plusAssign` on a read-only property. A disabled call, an explicit method call and the inner operand line produce no matching stop. The checked scalar includes the effects of both receiver and getter. The full authored-condition suite passed 161 cases and the translation companion, with 1,597 recorded stops. [Remote probe](grouped-property-compound.log) · [Suite status](suite-status.log)

```sh
python3 parity/debugger_authored_conditions.py --case grouped-property-compound --log /tmp/grouped-property-compound.log
```

## Captured scalar while stepping into a named local function

An exploratory remote step reached the first executable line of the local function with the expected trace. The captured caller scalar on that line still came from an earlier statement snapshot. In the property probe it changed from 103 to 97 and from 91 to 85 before any further effect. Stepping from the existing indexed assignment also reproduced the stale value, from 89 to 81. Both engine processes exited successfully for these observations. This remains open under P0-03. [Property step](step-exploration-engine.log) · [Indexed control](step-index-control-engine.log)

To reproduce, use the normal `grouped_property_compound` fixture with `step_after` set to the in-place operator's anchor at index 6. In `grouped_index_compound` use the in-place anchor at index 5. The existing expectation lists only the breakpoint stops, so the verifier will show the additional step event as a mismatch. Compare the adjacent stop values before and after entering the local function while the side-effect trace is unchanged.
