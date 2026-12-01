# OwnedList.remove: settle the actual equal element

Baseline `45ec38e957509438f1e2a33f673da63763d265a5`. Real macOS arm64 Godot `4.8.beta3.official.c51ff06e8`; each mode runs directly through the CLI with `--headless --disable-crash-handler`. This package includes only list evidence from the consolidated run. It introduces no desktop interaction, compiler-gate weakening, or generated mirror changes. The consolidated binary also contained an independent debugger candidate; debugger results and conclusions are outside this package.

## Defect and fix

`OwnedList.remove(query)` previously let Native ArrayList delete the first equal stored element but released the engine ID of `query`. RefCounted subclasses can define ordinary symmetric value equality: two EqualRef wrappers share their equality key and hash while wrapping different actual engine resources. Removing a matching A with query B must release the stored A occurrence, not a still-stored B occurrence.

The production change follows the same Native search-then-remove sequence (`indexOf`, `removeAt`), settles the actual returned object, and reads current claims after author equality has completed. This preserves first-match ordering, original native structural behavior, no-match/throw behavior, and callback changes to the actual slot or property attachment.

## Actual paired cases

| Mode | Case | Baseline exit / unheld | Candidate exit / unheld |
|---|---|---|---|
|0|Equal wrappers of different real IDs|1 / 1|0 / 0|
|1|Repeated equal stored wrapper; first occurrence removed|1 / 1|0 / 0|
|2|Equality nonstructurally replaces matched slot|0 / 0|0 / 0|
|3|Equality detaches list by replacing exported pack|0 / 1|0 / 0|
|4|Equality throws; contents unchanged|0 / 0|0 / 0|
|5|No match; contents unchanged|0 / 0|0 / 0|
|6|Plain identity removal control|0 / 0|0 / 0|
|7|Equality appends then removes matched occurrence|1 / 1|0 / 0|

Mode 3 illustrates why process exit alone is insufficient: baseline returned the expected contents and reference counts after detachment but attempted an unheld release. The runner rejects this counter. All eight candidate witnesses pass protocol, exact contents, immediate reference counts, clear-time counts, exported property emptiness, owner cleanup, and weak-reference reclamation. Every case invokes the custom equality exactly once.

Candidate totals: 24 property takes + 2 container takes = 26 opened tickets; 3 property releases + 23 container releases = 26 released tickets. Every candidate process individually reports zero unheld references, reconciliation takes/drops and live tickets. All 8 exit 0. Before and after retain complete per-case raw logs, signed counters and exits.

The first authored fixture used a conditional around two outer factories; the ownership provenance gate rejected that unsupported shape. The gate was kept intact. The corrected fixture uses one `mutableListOf(stored, if (mode == 1L) stored else one, two)` call. Its exact code was compiled for both paired runs. `fixture-provenance-rejected.log` records this initial refusal. The corrected authored source and deployed generated mirror have identical SHA-256; the mirror is omitted because deployment regenerates it.

`provenance.json` binds exact production/fixture/probe sources, actual binary hashes and build evidence. This is targeted validation; full CI and export validation belong to the parent batch. Reproduce the targeted scope with `python3 parity/owned-list-remove-equality/run.py --out /tmp/list-remove-equality-proof` after deploying the debug Native build.
