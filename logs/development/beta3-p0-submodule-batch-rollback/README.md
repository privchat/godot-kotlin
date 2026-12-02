# Review and restore a recorded submodule group

The fixtures use two actual nested Git submodules with named original branches. The pinned beta3 editor advances them through the native tools, records the checkpoints and then opens the grouped restore action. The previous code accepts the forward steps but has no grouped restore action to confirm.

The candidate lists both paths, commit pairs and record IDs in a read-only scrolling confirmation. It restores siblings in reverse receipt order with separate native checkout operations. A real SIGKILL after the newest checkout is restored leaves exactly the earlier checkout to review on restart. A user edit introduced between steps is retained and prevents the next restore. Cancellation, a late edit before the first step, and an unrelated earlier reflog entry also preserve the worktree state without restoring a checkout. The fixtures verify original branch attachment, working bytes, named refs, other repositories, Git objects, and receipt contents and inodes.

Six new scenarios and five existing single-step rollback cases pass on the signed official Godot 4.8-beta3 engine. [Manifest](manifest.json) · [Raw logs and JSON](raw.zip)
