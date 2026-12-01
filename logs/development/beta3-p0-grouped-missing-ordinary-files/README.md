# P0-06 · Restoring more than 32 witnessed missing loose files

The missing ordinary file menu supports between 33 and 64 missing files in identical committed path sets when they sit under multiple existing parents. Every direct parent must have an unchanged tracked witness and at most 32 missing files. The existing byte bounds, worktree comparison, parent identity verification and publication of one file per confirmation are unchanged.

The native Git fixture demonstrates the complete 33-file forward sequence, the first three reverse confirmations across the old limit, and the first three confirmations in a 64-file checkout. A later open uses the helper afresh. It checks exact bytes at every publication and verifies the original file identities, index, references, receipt, and both parent identities. It also exercises a missing parent or witness, one parent over 32, a total above 64, a root-level loose file, the aggregate byte ceiling, a user file appearing after preview, and re-creation of the second parent with unchanged witness bytes. The stock rejects the first 33-file preview in both directions.

The official Godot beta3 headless Tools menu reproduces the stock refusal and verifies the first two confirmations in each direction from a 40-file starting state. Each confirmation uses a newly opened editor and restores one file. A separate reverse menu proves a user's new file in the other group is preserved after preview and the selected file stays absent. The full 33-confirmation sequence runs through the native helper. The editor binary matches the digest-locked archive. The package records wrapper signature status and reuses a native extension without building or starting a player.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/original/submodule_step_receipt.py stock
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/patched/submodule_step_receipt.py candidate
python3 parity/editor_vcs.py --grouped-missing-file-case complete
python3 parity/editor_vcs.py --grouped-missing-file-case late
```
