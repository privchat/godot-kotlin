# Two-level resource configuration dictionaries

A script can use `Map<K, Map<L, R>>` and `Map<K, Map<L, R?>>` for native Godot resources, with a NodePath or StringName at each key level. Every actual inner dictionary has the declared resource class tag, including empty rows. The outer Variant advertises the outer key and Dictionary value type. Godot 4.8-beta3 stores no recursive class metadata on that outer Variant, and both engines report a GDScript parse error for nested typed collection syntax. The shared fixture constructs the actual typed dictionaries with the public Variant constructor.

Property writes install read-only snapshots at both levels and hold one ticket per non-null leaf occurrence. The fixture refuses 29 malformed property writes and method calls apiece, including a later row's invalid class metadata and the row and aggregate budgets. A Kotlin write with a live first leaf and a freed second leaf takes and then returns one staging ticket. The field remains unchanged. Two authored NodePath cases also reject keys that normalize to the same path. The runtime returns all 44 tickets, 19 during normal writes, one on rollback, and 24 during owner destruction.

The signed standard and .NET beta3 engines run the same four host workflows. Two animation players register a named library and seek a real track. A WAV player starts and a nullable peer is stopped and cleared. A Theme resolves shared StyleBox resources under two types. PackedScenes instantiate into two separate host branches and are freed with their host. The fixture repeats the workflow after replacement and `.tres` and `.res` reload. The native Inspector expands both dictionary levels, verifies the leaf picker class, and exercises editing, clearing nullable leaves, undo, redo and widget cleanup. The C# counterpart's `_ValidateProperty` supplies the equivalent nested hint because GodotSharp generates the outer generic hint by default.

[Results and artifact checksums](result.json) · [Original engine logs](raw-logs.zip)

From a configured temporary checkout with the locked tools, deploy the fixture and run the official .NET comparison.

```sh
binding/gradlew -p binding --offline --console=plain deployDebugMacos
python3 -B parity/csharp_reference.py --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

The report section is `native_resource_groups`. The baseline refusal can be reproduced by adding the same Kotlin fixture to a temporary checkout of `b1e2ddb105fc78b4d96f4f85e68eeb0992664e2b` and running `binding/gradlew -p binding --offline --console=plain generateScriptTables`.
