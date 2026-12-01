# Grouped ordinary recovery with pending structural slots

Official Godot 4.8-beta3 Tools and real Git exercise recovery of ordinary missing files when separately verified file/directory slots still occupy the opposite recorded side. Ordinary tools preserve those slots intact. After the last ordinary file, completion exchanges only the selected structural slot and retains the displaced file or subtree with its inode.

The headless Tools fixture requests 40 ordinary files per direction and confirms one 20-file subtree plus two loose files. The direct fixture completes all 51 ordinary paths and both structural exchanges in five layouts. It checks primary and shared index content and identities, receipts, refs, existing paths and retained archives. Five adversarial cases cover absent, incomplete, edited and untracked structural contents and a same-byte inode change between preview and commit.

Passed commands require the official locked native build on macOS arm64. Run from the repository root.

```sh
python3 -B parity/editor_vcs.py --grouped-missing-mixed-case pending-structure --evidence /tmp/pending-structure.json
python3 -B logs/development/beta3-p0-grouped-missing-pending-structure/reproduce.py submodule_step_receipt.py
```
