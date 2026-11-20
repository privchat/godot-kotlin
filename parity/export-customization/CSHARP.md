# Official beta3 .NET control

This lane builds a small C# editor tool and uses the exact GDScript registration host, pack reader and source reader used by the Kotlin fixture. The registration host verifies the managed Node factory and registers the actual C# exporter it constructs. Both lanes export the same plain Resource and PackedScene metadata, use mode values one and two with hash values 1 and 2, and run the same four exports for initial customization, cache reuse, hash invalidation and a disabled plugin.

The comparison is part of `parity/csharp_reference.py`. Run this lane independently with the pinned archives if needed.

    python3 parity/export-customization/csharp.py --mono-archive /absolute/path/to/Godot_v4.8-beta3_mono_macos.arm64.zip --runtime-engine /absolute/path/to/official/Godot.app/Contents/MacOS/Godot --logs /absolute/path/to/evidence

The runner reuses csharp_reference.provenance, unpack, dotnet_env and run. The official archive digest, codesign result, engine identity and emitted assembly digest are recorded. Restore uses only packages shipped with the signed editor. The project targets the existing Godot.NET.Sdk/4.8.0-beta.3 and net10.0 settings.

The C# override signatures follow the official GodotSharpEditor XML for beta3.

- _BeginCustomizeResources and _BeginCustomizeScenes receive EditorExportPlatform and string[], then return bool.
- _CustomizeResource receives Resource and string, then returns Resource.
- _CustomizeScene receives Node and string, then returns Node.
- _GetCustomizationConfigurationHash returns ulong. The native binding generator maps uint64 metadata to ulong.
- _EndCustomizeResources and _EndCustomizeScenes return void.

The Resource callback returns a distinct duplicate. Its managed wrapper is disposed before replacement and at the end of customization. The native export pass retains its own accepted reference. The scene callback returns the same temporary root and leaves its disposal to the stock exporter.

The fixture intentionally has only a csproj and excludes all tool scripts from the data-only PCK. The stock managed ExportPlugin checks solution-file existence before publishing runtime outputs. Its _ExportBeginImpl returns immediately when no solution exists, while _ExportFile would reject an exported C# script without a solution. No solution is created, no C# gameplay script is selected for export, and the normal export notifications remain active. A complete managed runtime export with a solution would invoke dotnet publish and can require additional runtime packs. This test covers editor-time customization and the data-only package.

The shared lifetime driver collects managed wrappers and checks that both created exporter instances release after two enable/disable cycles. Kotlin retains its exact native ownership-counter assertions. The comparison uses the same expected metadata markers and cache behavior. Binary digests are recorded for each lane, and no binary equality is asserted across languages.

The managed project builds from a canonical scratch directory so generated C# resource paths use the same path basis as the compiled source. The runner checks the assembly identity after staging and requires the factory activation before enabling export callbacks.
