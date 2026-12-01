# P0-06 · Reverse split-index continuation with an independently rebuilt primary

The fixture creates an initialized Git submodule with its exact original files on disk, detached HEAD already at the recorded target, and the target index split against a shared base containing the complete target tree. The first confirmation restores the original stage-zero entries by publishing the ordinary main index only. The second confirmation independently reconstructs the same primary bytes from the target shared base and both recorded commits, then moves HEAD and updates its reflog.

The old helper falls back to a full index on restoration. The candidate retains the original active shard, rebuilds the reverse delta independently in the next invocation, and preserves the exact reference and ownership checks. The shared base is hashed and validated against the complete target stage. Git must reproduce the same shard and preserve its contents. A post-preview same-byte replacement of either the main index or shard changes the bound identity. A pre-existing index lock remains the caller's. A byte-different index with an optional extension, despite identical stage-zero entries and the same shard, is refused for rewind.

The conventional index, exactly recorded original split index, and forward two-step split continuations passed independent native Git regressions. A target stage that derives from a shard whose own tree cannot be proved to be the recorded target is refused. This result does not cover publishing new shared shards.

The pinned official beta3 headless Tools menu reproduced stock shard loss in the first action. The candidate retained the shard during original index restore and rewound detached HEAD in a new editor process without modifying the restored primary index. The direct native Git helper independently verified the late inode replacements, user lock, wrong shard, and same-stage noncanonical raw refusal cases. This editor-only test reused the existing extension and did not run a player.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/original/submodule_step_receipt.py stock
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/patched/submodule_step_receipt.py candidate
PYTHONDONTWRITEBYTECODE=1 python3 reproduce-forward.py /path/to/patched/submodule_step_receipt.py candidate

python3 parity/editor_vcs.py --submodule-step-restore-index-before-rewind-only --submodule-step-preserve-split-index complete
```
