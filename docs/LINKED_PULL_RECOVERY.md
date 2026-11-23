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

This command uses a shared owner lock and leaves the checkout, journal, Git index, Git refs, and Git locks intact. The official editor currently supports same-tree linked Pull. The transaction writer and rollback for changed-tree Pull remain open. The parity fixture creates journals in disposable repositories and confirms recovery observations and copy-out after real process interruption.

```sh
python3 parity/linked_pull_recovery.py
```
