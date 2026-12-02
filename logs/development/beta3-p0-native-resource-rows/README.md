# Ordered rows of native Godot resources

Kotlin script methods and exports accept `Map<NodePath, List<R>>`, `Map<StringName, List<R>>` and their nullable-leaf forms. The outer Variant carries the key and Array value types. Each actual inner Array carries its declared native Resource class, including empty rows. Kotlin preserves order, repeated resources and allowed NIL positions. Typed rows with script metadata are refused by the native-class boundary.

The official standard and .NET beta3 engines run one shared fixture against the script methods and exports. An AudioStreamPlaylist plays actual WAV resources with a reserved empty slot. The ordered texture row is passed directly to the public `GLTFState.set_images(Array[Texture2D])` and applied to SpriteFrames and AnimatedSprite2D. Curve3Ds drive a PathFollow3D along three host tracks. A TileSetScenesCollectionSource registers PackedScenes by slot, and three instances appear in the actual TileMapLayer and are freed with the host. All four workflows repeat after replacement and after both `.tres` and `.res` reloads.

The headless Inspector opens both levels, checks the actual ResourcePicker class, replaces the first array element, preserves the neighboring element, and verifies clear, undo and redo. GodotSharp's public `_ValidateProperty` supplies the recursive Inspector hint on the C# side. The Kotlin descriptor supplies it automatically.

The baseline generator refuses the same fixture. The candidate accepts the exact 256-element row and 4096-slot aggregate and rejects 34 malformed calls and 34 property writes, including incompatible empty tags, an explicit script tag and limits. A Kotlin-authored update with a live first leaf and freed second leaf returns the staging ticket and leaves the original field intact. Caller aliases and returned dictionary and array edits do not mutate the stored snapshot. No script instances or tickets remain alive.

[Results and artifact checksums](result.json) · [Original logs](raw-logs.zip)

From a configured temporary checkout with the locked tools, build and deploy the fixture before running the official .NET comparison.

```sh
binding/gradlew -p binding --offline --console=plain deployDebugMacos
python3 -B parity/csharp_reference.py --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

The report section is `native_resource_rows`. To reproduce the baseline, add `binding/src/scripts/kotlin/kotlin_native_resource_rows.kt` to a temporary checkout of `cd8de2ac6a71ab1935e78abf5bb9bf540ecefd72` and run `binding/gradlew -p binding --offline --console=plain generateScriptTables`.
