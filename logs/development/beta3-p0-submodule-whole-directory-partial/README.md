# P0-06 · A wholly absent structural directory with a separate partial destination

The native Git fixture creates an actual initialized submodule registered in its enclosing Git project. The helper records detached original HEAD, then the fixture sets up mixed stage-zero entries. The first destination directory is absent. A different destination directory still has a tracked witness and lacks a leaf. A third slot contains the exact opposite tree and awaits its own confirmation.

The old helper refuses the first preview in both directions. The candidate approves the selected directory, recovers the other leaf in a separate confirmation, and exchanges the opposite slot in a third confirmation. The whole resulting checkout matches the destination tree. Archive identity, unaffected worktree content, references, indices, reflogs, receipts and locks are checked. User files and folders inserted into the partial directory are preserved on refusal. The case is bounded by existing path, byte, mode, and count limits.

The official beta3 headless Tools menu confirmed all six positive phases across both directions. The stock menu fails at the first forward preview. The two candidate refusal cases preserve a foreign empty directory and a known missing file created after preview. The engine executable matches the digest-locked official archive. The local app wrapper's signature validation result is recorded separately.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/original/submodule_step_receipt.py stock
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/patched/submodule_step_receipt.py candidate

python3 parity/editor_vcs.py --help
# Under the pinned beta3 lane, use --submodule-structural-neighbor-only partial-whole-directory
# and --submodule-structural-neighbor-only partial-whole-directory-refusals.
```
