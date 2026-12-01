# Grouped submodule recovery alongside completed structural replacements

An ordinary group of 33 to 64 shared missing files can be restored when independent file-to-directory and directory-to-file replacements already match the selected tree. Before each confirmation the helper revalidates the existing structural slot bytes and identities. A structural path that is still absent, partially restored, edited or on the opposite side prevents grouped recovery. An untracked member or a structural inode replacement after preview also prevents publication.

Official beta3 Tools exercised both recovery directions from 40 missing files. It restored a 20-file ordinary subtree and then two loose files in separate editor sessions per direction. The editor probes checked preserved structural files and directory identities and preserved the original index and recovery receipt. The stock Tools runner reproduced the old 32-file refusal with the same fixture and artifact.

The native Git driver completes each 51-file layout and checks the bytes, inodes, and mtimes of previously present files and indexes. It also checks original refs, watched directory identities, and control cases for absent, incompatible, edited, untracked, incomplete, and late-replaced structural paths. The split-index cases freeze the primary index and existing shared shards between confirmations.

```bash
python3 parity/editor_vcs.py --grouped-missing-mixed-case completed-structure
python3 reproduce.py /path/to/submodule_step_receipt.py
```

[Exit codes and checksums](manifest.json)
