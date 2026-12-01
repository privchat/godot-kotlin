# Frozen beta3 linked-worktree check timed out

The formal headless run at 6de226f5 passed setup, the debug build and the Kotlin/Native gate. The fourth step stopped after the linked-worktree file suite reached its 540-second aggregate deadline. The log has 62 distinct successful engine case markers out of 98 scheduled cases. The last was nested-large-mixed. There is no final suite marker. Steps 5–10 did not run.

The manifest and ZIP preserve the measured exits, markers and raw output. The independent case and group deadlines must remain in place when splitting this suite for the next formal run.
