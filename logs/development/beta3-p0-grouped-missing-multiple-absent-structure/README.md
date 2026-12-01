# Multiple missing structural slots before grouped ordinary recovery

Grouped recovery accepts multiple wholly absent independent structural slots alongside 33 or more known ordinary missing files. The total remains bounded at 64 files. Each slot must have an existing parent, and every present slot must match a complete recorded side. The first action restores only the chosen slot. Its confirmation identifies a remaining structural file or subtree before suggesting ordinary recovery. A root-level tracked structural file can be part of the verified layout when the directory action restores an independent slot first.

Official macOS arm64 Godot 4.8-beta3 Tools runs test both directions. Each restores an absent two-leaf structural directory, its independent root-level structural file, an ordinary subtree, and two loose files. The fixtures verify complete bytes, inode retention, index, refs, and object inventory after publication. Real Git completes two 39-file sequences and exchanges an independent opposite slot, preserving its displaced inode. The original/target and file/directory combinations also pass focused checks. A stale preview, incomplete slot, edited or untracked path, unverified ordinary parent, and a 65-file plan are refused. A 64-file plan accepts both structural prerequisites.

After provisioning the locked Godot engine and native addon, run from the repository root.

```sh
python3 -B parity/editor_vcs.py --grouped-missing-mixed-case multiple-absent-structure --evidence /tmp/grouped-multiple-absent.json
python3 -B logs/development/beta3-p0-grouped-missing-multiple-absent-structure/reproduce.py submodule_step_receipt.py --case forward-directory --case reverse-file
```
