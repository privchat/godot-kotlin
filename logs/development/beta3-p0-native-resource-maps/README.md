# Typed dictionaries of native Godot resources

The Kotlin script generator derives the dictionary class tag from the pinned Godot resource hierarchy. Script methods and Inspector exports accept `NodePath` or `StringName` keys with nullable or required resource values. The native reader validates the entire dictionary before constructing borrowed wrappers. Installed properties retain one reference per non-null entry, including repeated instances at different keys. The return value carries the declared key type and class, including for empty dictionaries.

The official standard and .NET beta3 engines ran one shared GDScript fixture against Kotlin and C#. It checks a Theme's StyleBox slots and content margins, a 2D physics point query after applying collision shapes, a stored PackedScene's instantiated child, and cells on two layers after installing a TileSet. The four applications pass for the original values, replacements, text reloads and binary reloads. The Inspector edits all four dictionaries and checks undo and redo, including clearing nullable slots. Existing Material, Texture2D and AnimationLibrary cases pass both runtime and Inspector controls.

The original generator rejects the fixture at the StyleBox property. The candidate rejects 18 malformed property updates and 18 malformed method arguments while preserving the stored values. Kotlin takes 40 distinct reference tickets, returns 16 on replace or clear, and returns the remaining 24 as owners are destroyed. The final process has no live tickets or script instances. The strict Kotlin cases are separate from the C# reference because GodotSharp's generic dictionary type does not express Kotlin's required value nullability.

[Results, artifact checksums and controls](result.json) · [Original logs](raw-logs.zip)

From a configured temporary checkout with the locked Godot tools, build the same fixture and run the signed .NET comparison.

```sh
binding/gradlew -p binding --offline --console=plain deployDebugMacos
python3 -B parity/csharp_reference.py --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

The four-family section is `native_resource_maps`. To reproduce the baseline generator refusal, copy `binding/src/scripts/kotlin/kotlin_native_resource_maps.kt` into a temporary checkout of `d34b159b782936168174ff5a54e0750ce343af62` and run `binding/gradlew -p binding --offline --console=plain generateScriptTables`.
