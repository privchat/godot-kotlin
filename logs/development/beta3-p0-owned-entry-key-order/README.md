# Exported dictionary entry removal reads one query key

The official beta3 editor/runtime exercised the actual Kotlin exported dictionary through Godot's script, property, and ownership boundaries. Seven cases capture changing keys, late insertion order, missing and empty maps, mutation during the key getter, and property detachment. The original host repeated the getter during each visited entry or omitted it for an empty map.

The repair reads the key once before making a backing iterator. It preserves the established matching-value and slot ownership behavior. All 29 cases passed and all 97 reference credentials were released. The seven new results matched independently executed Kotlin/Native 2.4.21 standard-map key reads, value reads, removal results, and surviving keys. Three adjacent ownership probes passed.

Run the engine probe from the repository root after the pinned build.

```sh
python3 -B parity/owned-entry-single-remove/run.py --out /tmp/godot-owned-entry-key-order
```
