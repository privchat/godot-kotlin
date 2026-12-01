# Grouped recovery with a partial structural directory

The official macOS Apple Silicon Godot 4.8-beta3 Tools workflow previously refused to restore a missing interior subtree when 40 independently grouped ordinary files were also missing. The amended path first publishes the structural directory's missing subtree. A verified file must still be present in that destination slot. The Tools then restores the independent whole ordinary subtree and its two sampled loose files. Both directions retain the complete opposite-side slot and the captured Git state.

The real Git helper also completes target and original recovery starting with a loose structural file, an interior subtree, or a loose file followed by a separately missing subtree. All ordinary files are restored and an opposite slot is exchanged only on its own confirmation, retaining the displaced inode. The reverse fixtures preserve a mixed stage-zero split index byte for byte. An untracked file, an empty structural slot without a verified leaf and a replacement parent after preview are refused. Cases combining partially present and wholly absent structural slots remain outside the new path.

Run from the configured repository with the locked official editor and a built addon.

```sh
python3 -B parity/editor_vcs.py --grouped-missing-mixed-case partial-structure
python3 -B logs/development/beta3-p0-grouped-partial-structure/reproduce.py submodule_step_receipt.py
python3 -B logs/development/beta3-p0-grouped-partial-structure/reproduce.py submodule_step_receipt.py --side original --first file --variant paired
```
