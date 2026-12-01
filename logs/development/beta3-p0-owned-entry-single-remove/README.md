# Single-entry removal: live value and current claims

Base `23b4f73f`, official Godot 4.8-beta3 `c51ff06e8`, macOS arm64. The before and after runs use the exact same deployed fixture and headless public Script.new/Object.call, exported Dictionary access, engine reference counts, host destruction and WeakRef reclamation.

OwnedEntrySet.remove read `current.value` after the backing map retired that Native EntryRef. A successful removal therefore raised ConcurrentModificationException instead of returning true, before its ownership ticket could be released. The strict before run has eight unexpected exceptions and seven late reconciliation drops across 22 cases. Native EntryRef checks the map's structural modification count on both key and value reads.

The fix preserves the original key lookup and value comparison order. Once the comparison succeeds, it captures the live value immediately before raw removal, then settles that captured value. This handles a query value getter replacing the current value while preserving the original comparison's removal decision. Settlement reads the view's current claims: an author getter may replace the exported map, detaching the old view, and the old view must not steal a same-ID ticket from the new map.

Cases 0/1/4/8/9/13/16 exercise live, detached-snapshot, stored and fresh-view entry aliases, same-key replacement via put/setValue, and reentrant query getters. Case 21 replaces the exported map from the query getter and continues removing from the detached old view; its new property's ownership must survive clearing the old alias. Other cases cover mismatched values, missing keys, invalid stored entries after structural mutation, throwing getters, structural getter mutations, and a missing-key value getter that must not run.

Keys.remove, values.remove and direct map.remove are passing neighboring controls and are unchanged. The pinned Native values.remove selects the last matching duplicate; the fixture checks that existing order.

All 22 final cases pass. The runtime takes 67 property tickets plus seven mutation tickets, and releases 70 through containers plus four through property replacement. Unheld releases, reconciliation takes/drops, owned handles, pending releases and live instances are zero. Strict zero-reconciliation checks prevent exported getter settlement from hiding a mutation-time ticket defect.

```sh
python3 parity/owned-entry-single-remove/run.py --out /tmp/entry-single-remove-proof
```

Build/deploy the debug library first. The generated test-project/scripts/export_holder.kt mirror is intentionally excluded from the patch; deployScriptSources regenerates it. The exact before fixture, raw logs and hashes are retained here. This closes the demonstrated single-entry removal defect, not all remaining P0-04 work.
