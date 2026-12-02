# Breakpoints and stepping in Kotlin member extension ranges and membership labels

Godot's built-in remote debugger stops before a grouped upper endpoint of a member-extension `rangeTo` or `rangeUntil`. The lower endpoint has completed at that point. A `when (val selected = ...)` membership label exposes the cached subject and the caller's current locals before evaluating the label receiver. Both hooks use the resolved extension receiver as the authored operand. The compiler's dispatch receiver and resolved call keep their original evaluation order.

Both builds used Kotlin/Native 2.4.21 and official Godot 4.8-beta3 with its headless display driver. The paired builds used the same Kotlin fixture and returned the same values, side-effect traces and zero live script instances. The baseline step went straight into the upper helper. It missed the closed range group, the half-open range breakpoint and all five membership label stops. The candidate stepped from the range declaration through the lower helper into the closed range group. It also stopped at the half-open group in the normal and throwing paths. The throwing upper endpoint skipped `rangeUntil` and the caller recovered. The disabled range, explicit method calls and skipped membership label generated no additional stops.

[Result and artifact checksums](result.json)

Build and deploy the fixture in a separate checkout, then run the paired local headless debugger tests.

```sh
binding/gradlew -p binding --offline --console=plain deployDebugMacos
python3 parity/debugger_authored_conditions.py --case member-extension-ranges --log /tmp/member-extension-ranges.log
python3 parity/debugger_authored_conditions.py --case member-extension-when-membership --log /tmp/member-extension-when-membership.log
```

For the baseline comparison, build the same fixtures and runner with the compiler registrar from `adf17455ab5d82603a942b6b4211b310e4f0a5f6`. The logs retain the game and receiver exit codes, original remote stops and final result messages.
