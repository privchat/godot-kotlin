# P0-06 · Restoring multiple witnessed ordinary subtrees with more than 32 missing files

Directory recovery can select one wholly missing subtree at a time when there are between 33 and 64 missing ordinary files. The two recorded trees must have identical path sets, and each missing subtree needs an unchanged tracked witness under its own existing parent. Every confirmation still creates exactly one directory of up to 32 files. The existing 8 MiB total and per-blob limits remain in force.

The native Git fixture demonstrates two confirmations for each direction, recovering 40 files. It also recovers 64 as two 32-file subtrees. It refuses an oversized subtree, a missing parent witness, a mixed loose file, 65 missing files, excess aggregate bytes, and user data that appears at a second subtree after confirmation opens. It verifies index and ref custody, original parent identities, receipt integrity, complete file bytes, and absence of staging leftovers. The stock helper refuses the first 40-file preview in either direction by count.

The official Godot beta3 headless Tools menu reproduces the stock refusal and proves 40 restored files across both target and original directions, with a fresh process for each publication. The late occupancy and the prior 33-file loose-path limit still refuse. The editor binary matches the digest-locked archive. Wrapper signature status is recorded independently. The probe reuses a native extension and does not build or start a runtime player.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/original/submodule_step_receipt.py stock
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/patched/submodule_step_receipt.py candidate

python3 parity/editor_vcs.py --grouped-missing-directory-case complete
python3 parity/editor_vcs.py --grouped-missing-directory-case late
```
