# AudioStream beat-count return width

The pinned native virtual uses signed Int32; the stock script reproduction shows unguarded wide positive and negative returns both alias the integer 8, making the public playlist report 4 seconds instead of using the stream's 2.5-second duration. The Kotlin bridge substitutes the native default 0. The public playlist query proves the guard, the signed limits, original duration derivation, detachment and reference release. Typed C# shares the in-range lanes and cannot return the overwide values. No test starts audio playback.
