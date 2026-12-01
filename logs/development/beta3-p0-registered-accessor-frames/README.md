# Independent frames for same-instance private property accessors

The debugger can now report authored statement lines in a private Kotlin property getter or setter as their own call, when the accessor's receiver is exactly the active Godot script object. The caller retains its invocation line. The frame uses the verified receiver's script metadata and owns no engine arguments; a finally clause restores the caller on normal and throwing paths.

The remote probe uses the official Godot beta3 headless game and receiver. It verifies separate getter/setter frames and locally observed values, exact caller lines, normal result and a caught getter throw. Existing helpers and cross-call callbacks retain their prior suppression behavior. Reading the stopped debugger's frame does not open a new accessor frame.

Invocation: python3 parity/debugger_authored_conditions.py --case property-accessor-independent-frame. See [results](result.json) for binary identity and neighboring regressions.
