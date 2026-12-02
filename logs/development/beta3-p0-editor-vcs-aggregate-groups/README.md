# Independent editor VCS regression stages

The frozen full check at `6ab996a4` reached the 1,260-second editor VCS aggregate ceiling during the intent-to-add discard case. The full check exited 1. Its last completed case refused an untracked discard and preserved the worktree.

The editor VCS acceptance now runs six disjoint stages in the existing Dev suite slot. Standalone invocation without a group still executes the complete sequence. Each original fixture and its engine deadline remains the same. A Dev run keeps the individual logs and writes the same 55-field combined JSON only after every stage completes with the expected evidence and pinned inputs.

The real Dev stage wrapper was run on signed official beta3 for every group. The worktree stage verifies the previous timeout location, including the intent-to-add refusal, plus the remainder of the history and discard checks. The recorded combined JSON was assembled from those real group results. Separate injected controls check the orchestration's response to stale, missing, interrupted, overlapping and mismatched reports.

Run `python3 -B parity/editor_vcs.py --aggregate-group worktree --evidence <json>` to replay the worktree stage directly. It requires the locked editor and deployed Debug binding. The complete headless Dev check invokes all stages. [manifest.json](manifest.json) lists exact reproduction commands and checksums. [raw.zip](raw.zip) holds the actual group logs, combined evidence and guard controls.
