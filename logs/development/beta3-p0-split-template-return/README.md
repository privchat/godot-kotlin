# Beta3 remote debugger for a split string-template return

Kotlin/Native 2.4.21 turns two authored string operands into adjacent nested IrStringConcatenation arguments before Godot Kotlin's compiler pass runs. The diagnostic IR shows the left argument ending at its closing quote and the right argument starting at the second author line. The pass verifies the actual split plus token and the resolved left argument's exact end, then places the hook before the intact right operand.

The same test harness requires the four accessor frames and the caller's first and second return lines in order, with callerLocal equal to 71 on both caller frames. The frozen build exits 1 at that assertion with just the four accessors and first caller line. The patched build requires no changes to the authored Kotlin. The foreground game result and both headless process exit codes are compared directly. The member extension and structured interpolation fixtures guard the adjacent debugger paths.

    python3 -B parity/debugger_authored_conditions.py --case property-top-level-extension-accessors --log <log>
    python3 -B parity/debugger_authored_conditions.py --case property-member-extension-accessors --log <log>
    python3 -B parity/debugger_authored_conditions.py --case structured-template-operands --log <log>
