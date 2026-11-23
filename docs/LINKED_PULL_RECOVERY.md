# Linked worktree Pull recovery

The macOS recovery command inspects a versioned journal using local Git, the registered linked worktree, and the journal's physical file identities. It verifies the recorded fast-forward changes one existing regular file at the checkout root and compares both recorded file digests with Git's committed blobs.

```sh
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --slot completed
python3 linked_pull_recovery.py /absolute/path/to/linked-worktree --slot completed --copy-directory /absolute/private-directory
```

Use a physically canonical path for the linked worktree. To export an archived copy, create a private directory with mode `0700` outside any Git repository. The command creates `godot-kotlin-retained-file.bin` without replacing an existing file and reports its SHA-256. The file is available for manual comparison with the live asset. If an editor wrote to the archived inode through a descriptor it opened before Pull, the command preserves those bytes and reports `retained_bytes_changed`.

| State | Meaning |
| --- | --- |
| `none` | The selected journal slot has no published journal. |
| `pending` | The linked branch still points to the original commit and the file/index slots match the journal. |
| `published` | The branch points to the incoming commit and the published file and index match the journal. The original inode is still available. |
| `foreign` | A file, index, or lock differs from the recorded state. Copy-out is possible only if the archived original inode still matches. |
| `busy` | A process holds the journal's owner lock. Inspect again once it has finished. |
| `refused` | The tool could not establish the linked repository, journal, branch, file or copy destination identity. |

This command uses a shared owner lock and leaves the checkout, journal, Git index, Git refs, and Git locks intact. The official editor currently supports same-tree linked Pull. The command below provides a single-file transaction writer. Wider changed-tree Pull and automated rollback remain open. The parity fixture creates journals in disposable repositories and confirms recovery observations and copy-out after real process interruption.

```sh
python3 parity/linked_pull_recovery.py
```

## Apply a one-file fast-forward

The macOS CLI can apply an already-local tracker from an explicitly authorized linked checkout. Supply the current branch tip and the incoming commit as full object IDs. The command checks these values against the branch and tracker before preparing Git's ref transaction.

```sh
export GODOT_KOTLIN_VCS_WRITABLE_ROOT=/absolute/path/to/linked-worktree
export GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=/absolute/path/to/linked-worktree
python3 linked_pull_apply.py "$GODOT_KOTLIN_VCS_WRITABLE_ROOT" \
  --tracker refs/remotes/origin/feature \
  --expect-old CURRENT_FULL_COMMIT_ID \
  --expect-incoming INCOMING_FULL_COMMIT_ID
```

The supported change modifies an existing ordinary file at the root of the linked worktree. Its Git file mode stays the same. The index must match the current commit. Unstaged edits to other files stay in place. The writer requires a registered independent linked checkout on the same macOS volume as its Git administration directory. Symlinked Git metadata, custom checkout attributes, altered file metadata, concurrent Git locks, and previous unresolved journals cause refusal.

A successful apply moves the branch, updates the active index and file, and retains both original inodes in the private completed slot. An interruption or a concurrent unowned change can leave the pending slot and an index lock for manual recovery. Inspect the journal before intervening. The writer reserves one archive slot and requires manual retention review before a second apply. The editor dock still accepts linked same-tree Pull. Native dock integration, automated rollback and archive retirement remain open.
