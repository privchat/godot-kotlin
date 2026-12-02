# Typed Ogg packet pages

The Kotlin wrapper adds `OggPacketSequence.getPacketPages()` and `setPacketPages(...)`. They copy and validate packed-byte pages while the engine's Variant is live. Godot's native getter returns a typed outer Array and ordinary inner Arrays. The typed Kotlin script boundary normalizes those ordinary rows to `Array[PackedByteArray]` and preserves empty pages, data and ordering. The existing Variant-oriented getters and setters remain callable with their established signatures.

The signed standard and .NET beta3 engines read the same 16 kHz, two-second synthetic Ogg Vorbis file. The fixture copies packet pages and granule positions from the actual `AudioStreamOggVorbis`, releases the source, reconstructs a new sequence and verifies its tags, length, native packet order, playback and seeking. Text and binary resource reloads repeat the playback. The Inspector tests the native inner packed-byte editor, unchanged neighboring packets, undo, redo and widget release. The C# reference supplies the same nested hint through `_ValidateProperty`.

Kotlin refuses malformed or oversized page arrays before calling the author method or writing the property. The original data also survives rejection of a 65,537-byte direct write to the native sequence, while the script boundary accepts exactly 65,536 bytes. The typed API validates the container. Vorbis decoding and sequence timing use the existing engine APIs.

The sample was generated locally with Godot's vendored libogg and libvorbis, from two sine tones at 440 Hz and 660 Hz. The raw archive includes the generator source and the recorded protocol output.

[Result and artifact checksums](result.json) · [Original logs](raw-logs.zip)

From a configured temporary checkout with the locked tools, deploy the fixture and run the official .NET comparison.

```sh
binding/gradlew -p binding --offline --console=plain deployDebugMacos
python3 -B parity/csharp_reference.py --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

The full comparison reports this case as `ogg_packet_pages`. The previous generator rejects the same Kotlin export on `42ea7a0d391e07841836e829ce142ae4c37f2ef8`.
