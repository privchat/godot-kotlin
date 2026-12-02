# Stock .NET assembly rebuild after linked Pull

Signed official Godot 4.8-beta3 and .NET SDK 10.0.403 ran headlessly in three temporary linked Git worktrees. No application source change was needed. The existing Tools action applied C# source. Each fixture then issued a separate `dotnet build --no-restore` using the already-restored packages shipped with the signed editor. The controlled failure also ran with `--no-incremental`.

- On success, the DLL's SHA-256 changed and the stock editor loaded it. The changed method returned revision 2. An unmodified script from the same project assembly also reinitialized its static marker. Both existing engine Nodes retained their IDs and script resources.
- With a genuine CS1525 compile error, the normal build exited 1 and kept the previous DLL's SHA-256 and both running instances. The forced rebuild also exited 1 and left the running instances in place, but the prior DLL disappeared from disk.
- Each case checked the active reader, real undo and redo, caret, saved version, unchanged reader bytes and original inode. Its linked Git source advanced and remained staged exactly as the incoming commit, independent of compilation.

The stock watcher in `modules/mono/editor/GodotTools/GodotTools/HotReloadAssemblyWatcher.cs` detects an updated project assembly and calls the engine's managed reload. `modules/mono/csharp_script.cpp` implements the hard reload of collectible instances. This evidence supports an explicit build and the native assembly-wide reload. Scoping that runtime replacement to only the affected script and initiating or rolling back a build inside Pull remain open. Existing affected-undo/redo guards remain in force.

See [manifest.json](manifest.json) for results and [raw.zip](raw.zip) for original output.
