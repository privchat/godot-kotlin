# Object value lookup in serialized dictionaries

Kotlin dictionary snapshots used wrapper equality for values. The same saved Node and Resource could be reached through separate typed, borrowed and retained wrappers, and lookup passed only if the caller happened to have the original wrapper. The official beta3 baseline reproduced both misses with the same serialized fixture.

The final snapshot tests object values by their native instance IDs. The shared fixture verifies matching aliases, a distinct object, null, ownership and release. The C# reference reads the same typed dictionaries and uses Godot's own value arrays. The Kotlin result also confirms that its retained wrapper has the ownership lease and that releasing it destroys the decoded Resource. The fix is confined to dictionary snapshot value lookup.

[Results and serialization regressions](result.json) · [Kotlin baseline](kotlin-baseline.log) · [Final Kotlin](kotlin-final.log) · [Official C# reference](csharp-probe.log)
