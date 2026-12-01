# Multiplayer API ID callbacks retain their native width

The real public `MultiplayerAPI.get_unique_id()` and `get_remote_sender_id()` dispatch to `MultiplayerAPIExtension`. The locked native receiver declares both override returns as C++ `int` (`scene/main/multiplayer_api.h:105,108`). With no override, the implementation uses 1 and 0 respectively (`scene/main/multiplayer_api.cpp:331,356`). The stock GDScript reproduction supplies wide Variant integers to these same callbacks and observes their narrowing to different, plausible peer IDs. It exercises the engine conversion directly; it is not an earlier Kotlin artifact with this new fixture.

Kotlin checks the full signed Int32 range before the return enters the engine and uses the respective no-override value for rejected results. Signed endpoints and ordinary peer IDs also match the official .NET implementation, where the override's return type is already `int`. The stock and Kotlin cases include independent rejected values so the corresponding valid ID still reaches the caller. This is an API-return width test with no peer connection or network activity.

The same fixture runs in the comprehensive `parity/csharp_reference.py` lane. To run the Kotlin target from a built checkout:

```sh
tools/Godot.app/Contents/MacOS/Godot --headless --disable-crash-handler --path test-project --quit-after 600 --script parity/multiplayer-callback-ids/probe.gd
```
