# P0-06 · Recover grouped missing tracked files after unrelated path changes

The existing submodule recovery actions can restore 33–64 shared tracked files when independent additions and retirements are already complete. Both recorded trees must track every missing file, and all present or absent paths that occur on only one side must match the selected side. A wholly missing subtree must contain only shared paths. Each subtree or loose-file parent keeps the existing 32-file cap and unchanged tracked witness requirement.

The run uses actual Git commits, the submodule recovery helper, and the official beta3 headless editor. The working index and named refs stay byte-identical. Prospective directory and loose-file parents retain their inodes. Each editor confirmation publishes one directory or one file, preserving other files and the receipt.

The direct Git reproduction publishes 51 files in both directions, including more than 32 loose files after the subtree publication. It also exercises the full forward loose-only plan and the reverse mixed plan with split-index retention. Late additions and retirements, unfinished or changed paths, and a retirement beneath the missing subtree remain refusal controls. The real Tools fixture starts with 40 missing files and confirms a 20-file subtree plus two loose files per direction. It checks the completed independent path changes throughout.

```bash
python3 reproduce.py /path/to/baseline/submodule_step_receipt.py --stock
python3 reproduce.py /path/to/candidate/submodule_step_receipt.py
python3 parity/editor_vcs.py --grouped-missing-mixed-case path-set
```
