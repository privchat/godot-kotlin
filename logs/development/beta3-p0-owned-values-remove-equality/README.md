# OwnedValues.remove: native match order and actual reference ownership

Baseline `2d72fbaaca531854bd29bfd446fc7e3ab264c9d6`. Targeted direct-CLI headless cases use official macOS arm64 Godot 4.8-beta3. This package contains only map-values evidence from the consolidated R101 run; the independent debugger lane and its conclusions are excluded. No shared source edits or additional test processes were started by this packaging task.

The old values view removed the last equal stored value but released the engine ID of the query. Kotlin RefCounted subclasses can have symmetric value equality and equal hash codes while wrapping different actual resource IDs. A successful match must release the actual removed resource occurrence. Equality may also replace that occurrence or detach the map from its exported property.

The fix snapshots scalar keys in reverse insertion order, matching the pinned Native HashMap.findValue order. It compares the current mapped value using the same stored-value equality receiver, removes through the raw map, and settles the actual returned value against current claims. It caches no EntryRef and does not introduce a second owning mutation. Keys require O(n) temporary storage. It preserves normal duplicate-match order, nonstructural replacement and detached-claims behavior; it does not claim to preserve Native internal stale-index behavior under arbitrary structural equality callbacks. The bounded append callback is covered explicitly.

|Mode|Actual exported styles path|Baseline exit / unheld|Candidate|
|---|---|---|---|
|0|Equal wrappers, different real IDs|1 / 1|zero exit and unheld|
|1|Repeated equal value; last inserted d removed|1 / 1|zero exit and unheld|
|2|Equality replaces the matched live value|0 / 0|zero exit and unheld|
|3|Equality detaches the map by replacing styles|0 / 1|zero exit and unheld|
|4|Equality throws; no removal|0 / 0|zero exit and unheld|
|5|No equal value; no removal|0 / 0|zero exit and unheld|
|6|Plain identity reverse-search control|0 / 0|zero exit and unheld|
|7|Equality appends extra, then removes original candidate|1 / 1|zero exit and unheld|
|8|Equality replaces value then returns false|0 / 0|zero exit and unheld|

Each mode verifies exact key order, expected equality call count, immediate per-resource reference counts through the private alias, clear-time counts, the real exported Dictionary after mutation, owner cleanup and weak-reference reclamation. Mode 3 demonstrates that a zero process exit alone does not prove correctness: baseline attempted an unheld release after the setter had already removed its claims. Both sides retain per-case raw logs, signed counters and exact exits. Total-ticket equality alone is also insufficient: baseline opened and released 31 tickets despite four unheld releases and wrong intermediate object counts.

The corrected candidate has nine zero exits, zero unheld/reconciliation/live counters per process, and 28 property takes + 3 container takes = 31 opened tickets matched by all 31 releases. Provenance binds the exact combined compiled source, authored/deployed fixture, actual before/after Native dylib hashes and build summaries. The generated test-project mirror is excluded because deployment regenerates it. Full CI and export validation remain the parent batch's responsibility.

Reproduce after debug Native deployment: `python3 parity/owned-values-remove-equality/run.py --out /tmp/values-remove-proof`. All engine execution uses `--headless --disable-crash-handler`; there is no window, desktop input or LaunchServices path.
