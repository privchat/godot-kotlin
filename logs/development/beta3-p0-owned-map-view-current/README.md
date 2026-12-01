# Live values in owning Dictionary views

Base `ac686e46`, official Godot 4.8-beta3 `c51ff06e8`, macOS arm64. Every run is headless. The probe creates the actual Kotlin ExportHolder through Script.new, calls its public method, reads the exported `styles` Dictionary, checks engine RefCounted counts, destroys the host and verifies WeakRef reclamation.

`keys.iterator()` and `values.iterator()` remembered the value returned or associated at `next()`. Replacing that key through map assignment or `entry.setValue()` leaves a Native HashMap iterator valid, so `remove()` removed the replacement but released the old value's ticket. The baseline fails modes 0/1/6/7 immediately inside the real script method. Post-call reconciliation subsequently drops four leftover tickets, and clearing the actual map records four unheld releases. The entries iterator already settles the current entry value and serves as a passing control.

The key/value iterators now use raw entries as their cursor and read `entry.value` immediately before removing the mapping. Pinned Native EntryRef reads the current valuesArray slot and checks the structural modification count. This preserves view order, native structural fail-fast behavior, and illegal-state refusal before next or after repeated remove. No map bulk-view or image/resource callback behavior is changed by this patch.

The twelve cases are:

- 0/1: keys/values cursor followed by map assignment to the current key.
- 2: corresponding entry-iterator control.
- 3/4/5: structural modification followed by removal through keys/values/entries.
- 6/7: keys/values cursor followed by `entry.setValue` on the current key.
- 8/9: keys/values removal before next.
- 10/11: keys/values repeated removal.

All twelve pass after the fix. The final runtime records 24 property tickets plus eight mutation tickets taken, 32 immediate container releases, and zero unheld releases, reconciliation takes/drops, owned handles, pending releases or live script instances. Every mode observes an empty exported Dictionary after explicit clear, one external reference per argument after host destruction, and complete final reclamation.

```sh
python3 parity/owned-map-view-current/run.py --out /tmp/owned-map-view-proof
```

Build/deploy the debug library first. `test-project/scripts/export_holder.kt` is the automatic deployScriptSources mirror and is excluded from the patch. The before/after raw logs, exact before fixture and source/log hashes are retained here. This closes the demonstrated view-iterator ownership defect, not the entire P0-04 backlog.
