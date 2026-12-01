# Direct Kotlin property accessors and debugger frame ownership

The generated statement hook in a direct Kotlin getter could report its source line as a line of the registered method that invoked it. The official beta3 headless receiver reproduced two false getter stops on the registered breakpoint, and the lower stack frame remained on that getter line while a real nested Godot callback stopped.

Kotlin property dispatch does not push a Godot script frame. The compiler removes generated statement reporting calls in the property's lexical accessor scope. Removing this hook keeps the accessor statement from overwriting the caller's line or locals. Calls to separately authored callbacks retain their existing checks; real engine entries still have independent frames. This does not add synthetic getter or setter frames.

The existing stored-callback fixture arms the getter breakpoint and verifies return/throw results, both frames during the nested engine invocation, the resumed caller's locals, and absence of false stops. A second probe arms both direct getter and setter source lines during compound updates. The old runtime reports 12 extra stops; the candidate retains six authored stops and identical results on the enabled and disabled paths. Kotlin fixture source is byte-identical in the baseline and candidate runs.
