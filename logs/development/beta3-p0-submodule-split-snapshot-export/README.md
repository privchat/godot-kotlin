# P0-06 · Read-only export from a verified active split index

Export Mixed Recorded Submodule Files now reads the active split index in isolated Git storage, verifies its stage-zero entries and hidden-entry flags, and binds both primary and shared index identities to the confirmation. It exports materialized working and staged bytes with their hashes. The manifest records which shared index digest supplied the staged view.

The direct native Git fixture reproduces an old false refusal for a same-path mixed snapshot and checks the cold helper keeps shard mtime, byte content and inode unchanged. The official beta3 editor used a different-path staged fixture. The stock editor exported without a shared digest and still exported when the fixture replaced that shard with identical bytes after confirmation opened. The fixed editor exports from both recorded heads and retains existing worktree, index, reference and receipt state. It refuses the late replacement before publishing a ZIP and still refuses foreign and hidden entries. The direct helper also verifies an occupied output's bytes, replacement of the primary index, and an ordinary full-index export.

The live editor may refresh the shared shard timestamp during its own Git status reads. Its verdict checks inode and bytes, except for the explicitly injected replacement. The export helper itself avoids refreshing the live shard. The test does not include player export, native rebuild, or creation of new shards.

```bash
python3 parity/editor_vcs.py --submodule-staged-files-export-only --submodule-staged-files-export-split complete
python3 parity/editor_vcs.py --submodule-staged-files-export-only --submodule-staged-files-export-split refusals
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/original/submodule_step_receipt.py stock
PYTHONDONTWRITEBYTECODE=1 python3 reproduce.py /path/to/patched/submodule_step_receipt.py candidate
```
