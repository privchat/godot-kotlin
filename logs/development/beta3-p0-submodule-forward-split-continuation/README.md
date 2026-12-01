# P0-06 · Retaining a split index while finishing the target before HEAD

The native Git test sets up a real initialized submodule. The original detached HEAD and split index remain on disk. The working files already match the target tree, including an addition and a deletion. First run Finish Target Index. Then confirm the separate Finish Interrupted Submodule Checkout action.

The old helper succeeds but changes the primary index to a full index. The patched helper writes a verified delta into the primary index while keeping the same live shard on the first action. The second action moves HEAD and writes its reflog while leaving the primary and shared index in place. The Git stage, complete worktree, receipt, enclosing repository, and branch refs are independently checked. A substituted shard or main index with byte-identical contents, or a late user-owned main index lock, prevents ref publication. A standard full index control remains supported.

The pinned official beta3 headless Tools menu reproduced stock shard loss in the first action. The candidate retained the shard in the first action and advanced detached HEAD in a new editor process without modifying the staged primary index. The direct native Git helper independently checked the late same-byte inode replacements and user lock refusals.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/original/submodule_step_receipt.py stock
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/patched/submodule_step_receipt.py candidate

python3 parity/editor_vcs.py --submodule-step-finish-index-before-head-only --submodule-step-preserve-split-index complete
```

This result covers the forward checkout only. For a rewind from the target, the current recovery intentionally requires the original raw index or the exact privately rebuilt full index. A split delta against the current target shard is neither of those. A reverse implementation needs to carry independently verifiable evidence for the rebuilt split snapshot through the ref-only action.
