# Texture callback dimensions preserve the signed Int32 boundary

Pinned beta3 calls the authored virtuals from the public Texture2D, TextureLayered and Texture3D getters. Their C++ output slots are signed int, initialized to zero. Stock GDScript can return wider Variant integers and the engine narrows them; the same public calls report misleading positive widths, heights and counts (29, 30, and 23). This is an engine-path control, not a historical Kotlin binary running the new fixture.

The Kotlin bridge leaves in-range values untouched and substitutes the engine's zero value only for a result outside Int32. The shared driver records both signed endpoints via all nine getters. Kotlin exercises two overflow vectors per class so unaffected virtuals keep transmitting their real values. The C# fixture uses the officially generated int signatures and shares the non-overflow cases. All three resources are proven released; .NET wrappers are collected before the lifetime check. A second paired volume/layer probe covers native image results, layer refusal, detached images and lifetime.

With a deployed debug binding, run tools/Godot.app/Contents/MacOS/Godot --headless --disable-crash-handler --path test-project --quit-after 600 --script with the absolute path to parity/texture-callback-dimensions/probe.gd.

For the stock control, create an isolated project and copy the three adjacent stock_*.gd files under its scripts/ directory. Use the ordinary editor on that project with the same driver and append -- --stock. For the .NET comparison, the formal reference runner builds the paired C# project and appends -- --csharp. The result manifest binds inputs to both official headless executions. This test does not claim rendering or GPU coverage.
