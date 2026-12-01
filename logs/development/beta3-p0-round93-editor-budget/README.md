# Official beta3 headless editor regression

Frozen commit `4a01d49f6a6d02e174e5f40bdec4233a791143e3` completed setup, build and the Kotlin/Native gate. The fourth step, `dev.py check --headless`, exited 1 at the editor-completion process limit. The large compiler graph session had passed in 705.1 seconds. The aggregate timeout occurred while the editor harness was processing `kimportlookup`.

CI now runs the large compiler graph separately, then runs the 45 remaining modes, then the unchanged compiler-context group. The old selection had 46 unique modes. Each editor session retains its own deadline. The outer launcher allows 1,320 seconds for the graph and 3,600 seconds for the 45 modes. The typed local receiver reference also runs as its own acceptance check.

The four integrated workflows in this round have their own [result](../beta3-p0-round93-integrated/result.json). The frozen ten-step attempt stopped at step four, with exports, the C# matrix and Analysis API still pending for that SHA.
