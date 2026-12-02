# Restore the exact Git split index from a user backup

The fixture uses the pinned official Godot 4.8-beta3 macOS engine, the existing Debug native adapter, and Apple Git in a temporary nested submodule. A real headless editor session publishes its recovery receipt and exits through SIGKILL. The fixture uses Git itself to create a shared index populated with worktree stat records, saves its exact bytes into an external private directory, and removes the live shard.

The baseline editor could neither deterministically reproduce this shard nor show a Tools action to select its backup. The new action restores the byte-identical shard after separate verification and publication confirmations. Original-only and mixed stage-zero indexes recover the same native `git ls-files --stage` rows. Cancellation preserves the missing state. A corrupt checksum, a valid but unreferenced shard, a delta containing foreign staging, a symlink backup, and replacement of the backup by equal bytes after preview all refuse. The fixture verifies the backup, live primary index, references, worktree, recovery receipt and neighboring shard contents and identities within each operation.

Seven new scenarios and seven existing shared-index controls exited 0. The baseline exited 1. The app signature verified successfully. [Manifest](manifest.json) · [Raw logs and JSON](raw.zip)
