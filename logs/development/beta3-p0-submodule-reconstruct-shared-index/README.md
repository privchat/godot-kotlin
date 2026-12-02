# Reconstruct a missing recorded Git shared index

The signed macOS Godot 4.8 beta3 editor interrupted a real submodule operation and left its recovery receipt. Native Git failed to read the primary split index after removal of its shared shard, and the existing index repair helper refused. The Tools menu and the explicit receipt commands reconstruct the exact content-addressed shard for either recorded tree. Native Git then reads the same mixed stage-zero rows with the original primary index, index inode and modification time intact.

The editor displays the exact shard name, SHA-256, staged count and receipt. Cancellation keeps the shard absent. A confirmed menu action creates the shard and the plugin removes the menu on disable.

The probes preserve the detached HEAD, references, reflog, receipt, an unrelated shared shard and an untracked user file. Refusals cover stat-bearing bases, a foreign staged blob, missing grant, existing lock, occupied shard name and replacement of the primary inode after preview. Separate native menu probes place a late file at the shard path and replace the primary with identical bytes while confirmation is open. The proof covers the SHA-1 fixture format and deterministic version-2 shared bases.

Run `python3 -B parity/editor_vcs.py --submodule-step-recover-shared-index original --evidence <json>` after deploying the locked engine and Debug binding. Change `original` to `target`, `refusals`, `stats`, `foreign`, `menu-primary` or `menu-occupied` to rerun the other cases. [Manifest](manifest.json) records outcomes and checksums. [Raw evidence](raw.zip) contains the real logs and reports.
