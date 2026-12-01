# Godot 4.8-beta3 submodule recovery prerequisite ordering

The official macOS arm64 editor exercised the file and directory recovery actions on temporary submodule worktrees. The old helper refused when an independent missing path sorted first. The new helper offers the structural prerequisite first. A fresh editor session then offers the independent path. The six forward and reverse cases cover an absent replacement file, a missing leaf of a present replacement directory and an absent replacement directory. Each confirmation verifies contents, the exact index bytes and inode, refs, the receipt and unchanged file identities.

Seven existing checks cover interior recovery and refusal for concurrent occupation, edited content and an incompatible missing shape. [Commands, exits and source identities](result.json)
