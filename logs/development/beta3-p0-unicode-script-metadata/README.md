# Script metadata with non-ASCII names on Godot 4.8-beta3

The old Kotlin binding passed UTF-8 bytes to the Latin-1 StringName constructor. Godot received different names for the exported property, method, argument and declared signal. The same fixture also returned a signal value whose name no longer matched the original. The locked stock engine exited 1 on that fixture.

The binding now interns identifiers through the GDExtension UTF-8 constructor for both allocated names and script class-name return slots. A shared real Godot caller checks metadata, default and edited property values, method dispatch, signal identity, two emissions and object release. The final stock Kotlin and signed .NET C# runs produce the same success marker.

[Result and regression commands](result.json) · [Failing Kotlin control](kotlin-baseline.log) · [Passing Kotlin](kotlin-final.log) · [C# reference](csharp-probe.log)
