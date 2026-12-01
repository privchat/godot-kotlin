# PacketPeerExtension and StreamPeerExtension return widths

The locked Godot 4.8-beta3 macOS arm64 builds ran the shared GDScript driver against Kotlin/Native and C# scripts through `get_available_packet_count()` and `get_available_bytes()`. Before the guard, Kotlin exited 1 with four failed overflow checks. With the guard, both engines exited 0 with the same ordinary, zero, signed boundary, recovery and reference release markers. Kotlin also passed all four positive and negative overflow checks. The WebRTC and multiplayer peer regression probes exited 0 in both languages.

The per-phase reports record the engine and native library digests. Build logs and raw engine output are adjacent. These runs cover the two public queries and the named regressions.
