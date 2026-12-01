# Audio and video virtual return widths on Godot 4.8-beta3

The engine reads both callbacks as signed C++ `int`. With the previous script tables, the official engine truncated both tested values outside Int32 to 1. The public audio loop count changed, and setting a stream on a fresh off-tree VideoStreamPlayer started configuring its mixer even though the source count exceeded Int32.

The updated Kotlin script tables pass representable values through, including both Int32 limits for the audio loop count. For oversized return values both callbacks use zero, the same value the engine uses when the callback is absent. Signed and unsigned Kotlin integers are checked before conversion to the signed engine slot. The C# fixture uses C#'s native Int32 override signatures and supplies zero when a Long test input cannot be represented.

The same GDScript and Kotlin fixtures ran against both Kotlin libraries. The final Kotlin result matches the signed official .NET beta3 result. The adjacent public video-audio probe still submits three offset frames and verifies release of both resources. Its VideoStreamPlayer is off-tree and the test uses no actual audio output device, renderer or window. The mixed-frames probe covers valid mono audio. No valid-but-unsupported channel layout or mix rate is introduced by this change.

[Result and commands](result.json) · [Failing Kotlin control](kotlin-baseline.log) · [Final Kotlin](kotlin-final.log) · [C# reference](csharp-probe.log)
