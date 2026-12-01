# Independent owning-source bulk mutation

Baseline `1463a76d4e120a2bd1894e1153be9d37b62d49a8`. Targeted macOS arm64 Godot 4.8-beta3 public exported-property regression; direct CLI `--headless --disable-crash-handler`, each case in its own process. This is only the owning-source bulk scope from R102's combined Native builds. The independent debugger scope and its conclusions are excluded. Packaging started no additional build or engine process and made no shared source edits.

## Defect

OwnedList.bulk routed every OwnedList source through Native ArrayList's raw batch implementation, even when the source had entirely separate storage. A member's equals callback can throw, replace the current slot or detach the exported target. Pinned Native retainOrRemoveAllInternal compacts slots before updating length at the end: after first deleting A, keeping B and throwing on the last A, `[A,B,A]` becomes `[B,B,A]`. The binding neither owns the duplicate B nor releases the displaced A at that failed cutoff. On success after reentrant replacement, comparing before/after multisets also double-settles callback changes that owning mutators already settled.

The fix limits the raw compatibility branch to actual shared-claims storage aliases (self and subList). Independent owning sources now use the existing owning iterator path, exactly like custom collection sources. Each completed deletion settles its actual current slot before the next membership call. A source exception retains the completed prefix instead of leaving raw compaction duplicates; detachment uses current claims. Actual self/subList compatibility behavior is unchanged. No broader raw alias behavior is claimed repaired by this change.

## Paired public-property cases

Modes 0..4 use removeAll; modes 5..9 use retainAll. Both start with actual RefCounted resources encoded as `a,b,a`; the independent owning membership source has symmetric BulkRef equality and group-based hashCode. Its callback is enabled only on the source wrapper, not the stored wrappers, so construction and attachment do not execute its failure path.

|Modes|Case|Baseline exit / unheld|Candidate|
|---|---|---|---|
|0,5|Normal complete membership|0 / 0|0 / 0; `b`|
|1,6|Membership throws after a completed removal and keep|1 / 1|0 / 0; `ba` instead of raw `bba`|
|2,7|Membership replaces exported pack|0 / 2|0 / 0; `b`|
|3,8|Membership replaces current slot before deletion|1 / 1|0 / 0; `b`|
|4,9|First membership throws; no mutation|0 / 0|0 / 0; `aba`|

A zero process exit did not prove baseline detachment correctness: modes 2 and 7 each attempted two unheld releases. Aggregate red unheld=8. Baseline eventually opened/released 32 tickets but intermediate object counts and clear-time ownership were wrong; total-ticket equality alone does not establish correctness.

All 10 candidate processes exit 0. Every witness verifies protocol/expected equality count, exact alias contents, immediate per-resource reference counts, clear-time counts, actual exported Array emptiness, owner cleanup and weak-reference reclamation. Every process has zero unheld, reconciliation takes/drops and live tickets. Candidate totals: 30 property takes + 2 container takes = 32 opened tickets; 6 property releases + 26 container releases = 32 released tickets. Before and after retain individual raw logs, signed counters and exits.

`provenance.json` identifies exact production, authored/deployed fixture and probe hashes, actual combined binary hashes, and build evidence. The generated test-project mirror is intentionally omitted; deployment regenerates it. Full CI/export validation remains the parent batch's responsibility.

Run after Native debug deployment: `python3 parity/owned-list-owning-bulk/run.py --out /tmp/owning-bulk-proof`.
