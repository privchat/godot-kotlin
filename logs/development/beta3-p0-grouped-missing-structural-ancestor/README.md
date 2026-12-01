# Grouped recovery of the absent ancestor of structural slots

The official macOS arm64 Godot 4.8-beta3 Tools action restores a wholly absent directory that encloses two independent file/directory slots and an ordinary tracked descendant. The action verifies a surviving unchanged sibling in its parent and identical ordinary paths in both recorded trees. It publishes the complete ancestor before recovering the independent ordinary paths. It retains the existing 32-file limit per ancestor and the 64-file grouped limit. It refuses occupied, unaccounted, overlapping, and otherwise unverifiable layouts.

The exact baseline refuses at preview. The candidate passes both directions through the real editor. Each case publishes the four tracked ancestor files and continues through an independent subtree and two loose files. Protected files, Git metadata, refs, object inventories, and original parent inodes remain unchanged.

The direct Git fixture completes both sides end to end with 37 files each. The reverse case retains a mixed split index. Both restore every ordinary path and exchange the independent opposite-side shape with the displaced inode intact. Separate cases refuse a changed parent identity after preview, an absent witness, and one-sided ordinary paths in both directions. The previous one- and two-slot grouped cases and the 64/65 boundary were also rechecked.

Run from the repository root after provisioning the pinned editor and addon.

```sh
python3 -B parity/editor_vcs.py --grouped-missing-mixed-case absent-ancestor --evidence /tmp/grouped-ancestor.json
python3 -B logs/development/beta3-p0-grouped-missing-structural-ancestor/reproduce.py submodule_step_receipt.py
python3 -B logs/development/beta3-p0-grouped-missing-structural-ancestor/reproduce.py submodule_step_receipt.py --side original
```
