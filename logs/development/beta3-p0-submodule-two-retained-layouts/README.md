# Grouped recovery with two independently checked opposite-side layouts

The official macOS Godot 4.8-beta3 Tools workflow begins with an intentional interruption after the recovery receipt is saved. The original implementation refuses the same grouped fixtures at the 32-file-per-parent guard. The corrected workflow restores 36 files toward target and 37 toward original. It recognizes both opposite-side layouts without changing them, restores the verified structural prerequisites and the witnessed ordinary files, then offers two separate exchanges in sorted path order.

Each direction performs a directory-to-file exchange and a file-to-directory exchange in separate editor sessions. The tests verify the exact displaced layout and inode, the already-installed working tree layout, and the previous archive after the second exchange. The mixed stage-zero index, HEAD, reflog, refs, object inventory and receipt stay in place. The underlying commands also report both pending slots only after the final missing file has been restored.

The refusals cover an unrecorded change in the second layout, a byte-identical APFS parent replacement after confirmation opens, and three simultaneous opposite-side slots. One-slot and no-opposite-slot controls also pass. The existing count, size, tracked witness and structural identity checks apply.

Run `python3 -B parity/editor_vcs.py --grouped-missing-file-case single-structure-retained-interior-double-target --evidence <json>` with the locked editor and deployed Debug binding. The exact commands, verified results and checksums are in [manifest.json](manifest.json). [raw.zip](raw.zip) contains the logs, exit codes and JSON.
