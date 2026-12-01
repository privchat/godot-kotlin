# Missing structural submodule slots under mixed staging

The same official Godot 4.8-beta3 macOS arm64 editor, extension library, isolated repository shape, and editor driver were used on both sides. The old helper refused the target directory before confirmation because its index was not one complete recorded tree. The updated helper verifies the two committed trees, current staging, surviving file contents and bound parent directories. It creates only the requested missing slot, without replacing a path the user created after preview.

Run `python3 parity/editor_vcs.py --submodule-absent-structural-only --godot-app <official beta3 Godot.app> --extension-dir <deployed extension>` for the new lane. Four positive cases cover missing ordinary-file and directory destinations going forward and restoring the original. The other five retain partial trees, alternate shapes, hidden staging flags, untracked files, and late user occupation. Existing structural exchanges use `--submodule-structural-completion-only`.

The proof covers one create at a time under existing verified parents. It does not reconstruct incomplete directories, combine a missing slot with a still-present opposite structural shape, or provide multi-repository atomic recovery.
