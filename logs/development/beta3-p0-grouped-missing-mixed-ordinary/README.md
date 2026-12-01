# P0-06 · Recover whole directories and loose files in one verified group

For ordinary submodule recovery with 33–64 missing files, the existing directory action now accepts a mix of complete missing subtrees and loose missing files under existing parents. Both Git trees must agree on paths. Each subtree or loose-file parent has a limit of 32 missing files. Every existing directory that will receive a subtree or loose file must have an unchanged tracked witness. The aggregate 8 MiB byte limit still applies.

A confirmation writes only one complete subtree. After restoring the subtrees, each loose file needs its own fresh confirmation. The helper holds the index lock and checks directory identity, existing bytes and the receipt again before publication. It uses an exclusive rename. A new file under a different parent after preview invalidates that confirmation and keeps the user's bytes.

The native Git probe starts with 40 missing files in both directions, completes both checkouts, exercises the 64-file limit, and verifies reverse recovery with a split index. It checks byte equality, inode identity and shared-shard preservation throughout. It compares the unmodified helper's refusals and verifies the missing-witness, changed-parent, late-occupation, altered-path-set, root-file, per-group, total-file and byte-limit controls. Each row records the helper subprocess exit. The exit of the reproduction driver appears in the manifest.

The official beta3 headless editor exercises the actual Tools menu and confirmation dialog. Each direction creates a 20-file subtree and two loose files in fresh editor sessions. A separate run verifies late occupation of a different loose file. The unmodified helper refuses before showing the confirmation. The pure-directory recovery control also goes through Tools. The editor executable matches the locked archive. The native extension was reused, and the application wrapper's strict signature status is recorded separately.

```bash
python3 reproduce.py /path/to/original/submodule_step_receipt.py --stock
python3 reproduce.py /path/to/patched/submodule_step_receipt.py
python3 parity/editor_vcs.py --grouped-missing-mixed-case complete
python3 parity/editor_vcs.py --grouped-missing-mixed-case late
python3 parity/editor_vcs.py --grouped-missing-directory-case complete
```
