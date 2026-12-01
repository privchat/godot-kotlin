# Godot 4.8-beta3 32-file submodule recovery

The official macOS arm64 editor exercised real interrupted submodule checkouts in headless mode. The prior helper refused a plan with 32 verified opposite-side files. The new helper completes the forward and reverse plans one confirmation at a time, including an opposite-only path. The checks cover every displaced inode, exact worktree bytes, untouched file inodes, the index inode and bytes, refs and receipt, and export of the retained inode after a subsequent write. A 33-file plan still refuses before publication.

Missing-file recovery can also resume with 32 verified opposite-side files remaining. The editor shows the correct count and the next confirmation exchanges one file while retaining the recovered file and its inode. File-size, worktree-size, path, staging and identity restrictions continue to apply. [Commands, exits and log digests](result.json)
