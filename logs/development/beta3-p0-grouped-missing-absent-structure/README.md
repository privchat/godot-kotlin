# One wholly missing structural slot alongside grouped ordinary paths

The recovery actions can restore a wholly missing structural file or subtree before recovering 33 or more independent ordinary files, up to 64 destination files combined. The slot must have an existing verified parent, and all other structural slots must be complete on one recorded side. Each ordinary group retains the existing tracked witness, path and size checks. The operation uses an exclusive rename for each confirmation and keeps any verified opposite slot in place until its own exchange.

The official macOS arm64 Godot 4.8-beta3 Tools cases request 42 files in each direction. Each case recovers the two-file structural slot first, the 20-file ordinary subtree next, then two loose files. The evidence also checks that the opposite slot and protected Git state survive. The baseline Tools action stops at preview with the previous 32-file limit.

Run from the repository root after provisioning the locked engine and Native addon.

```sh
python3 -B parity/editor_vcs.py --grouped-missing-mixed-case absent-structure --evidence /tmp/grouped-absent-structure.json
python3 -B logs/development/beta3-p0-grouped-missing-absent-structure/reproduce.py submodule_step_receipt.py
```
