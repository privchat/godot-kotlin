# Recover complete Git subtrees and loose files under a shared witnessed parent

The same official macOS Godot 4.8-beta3 Tools editor and interrupted Git receipt fixture ran before and after the change. Both old workflows refused at the 32-file-per-parent guard, either with only ordinary paths or with structural prerequisites. The new path restores 36 ordinary files without structural prerequisites, then 39 toward target and 40 toward original in the mixed structural workflows.

An early File action is refused while the two complete ordinary subtrees are pending. In the structural cases the Tools menu first restores the whole directory, whole file and verified interior subtree. Each ordinary subtree then has its own confirmation, followed by the first ordinary file. The same commands called by the menu recover the remaining loose files. Each case checks exact staging bytes and inode, detached HEAD, reflog, refs, object inventory, surviving file data and existing directory identities.

Six refusals preserve state: occupation after confirmation opens, byte-identical replacement of the witnessed APFS parent inode, an absent witness, an ordinary subtree in a different witnessed parent, a selected-side-only ordinary path and 65 missing files. Two unchanged recovery layouts also pass. The new group uses the existing 64-file total and 32-file per-subtree limits.

Run `python3 -B parity/editor_vcs.py --grouped-missing-file-case single-structure-whole-and-interior-shared-parent-target --evidence <json>` with the locked editor and deployed Debug binding. [manifest.json](manifest.json) records exact modes, counts and checksums. [raw.zip](raw.zip) contains the headless output, exit codes and JSON.
