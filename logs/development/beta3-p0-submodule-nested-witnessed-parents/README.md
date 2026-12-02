# Restore files and subtrees under nested witnessed Git parents

The official macOS Godot 4.8 beta3 editor created an interruption receipt in a real Git submodule. The earlier four-parent guard refused the nested layout. The new plan allows nested existing parents when each missing leaf or complete subtree publishes into its own existing parent and cannot occupy another witnessed parent. The worktree, index and Git object checks run before publication and again after confirming each change.

The signed editor exercised ordinary recovery and mixed staging with two retained structural layouts. The tests compare index bytes and inode, refs, object inventory, receipt, and directory and file custody. The retained file and directory layouts exchange only after recovery and keep their original inodes in separately created archives. Missing witnesses, foreign contents, late occupancy and byte-identical replacements of either an ancestor or a nested parent are refused. The existing file, byte, parent and retained-slot limits continue to apply.

Run `python3 -B parity/editor_vcs.py --grouped-missing-file-case single-shared-parent-wide-nested-target --evidence <json>` with the locked editor and Debug binding. [Manifest](manifest.json) records exact outcomes and checksums. [Raw evidence](raw.zip) contains the actual native logs and case results.
