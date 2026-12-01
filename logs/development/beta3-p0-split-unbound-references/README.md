# Author breakpoints after split unbound reference operators

The same fixture and signed official Godot 4.8-beta3 macOS arm64 editor exercised the remote debugging protocol on both builds. The previous plugin reached the same-line statement control and missed all five continued selector lines. Both game and receiver still exited normally and returned the same results. An independent Kotlin/Native 2.4.21 compiler witness confirms that these callable references have no bound value and that their IR spans retain the complete source through the selector.

The repair checks an authored identifier or dotted classifier followed by `::` in that exact span and only instruments selector names on a following line. It preserves the typed Native reference as the block result. The new probe reaches the five authored selectors and retains the ordinary statement control. It checks local values, execution order, reference invocation or class identity, the disabled path and zero live ownership. Existing bound function, bound property, dynamic class and string template controls also run, including the newly covered split static class selector in the class control.

Run with the locked editor and built addon.

```sh
python3 -B parity/debugger_authored_conditions.py --case split-unbound-references --log /tmp/split-unbound-engine.log
python3 -B parity/debugger_authored_conditions.py --case split-bound-references --log /tmp/split-bound-engine.log
python3 -B parity/debugger_authored_conditions.py --case split-class-references --log /tmp/split-class-engine.log
python3 -B parity/debugger_authored_conditions.py --case structured-template-operands --log /tmp/structured-template-engine.log
```
