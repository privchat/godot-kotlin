# Kotlin/Native K2 editor completion

Build the debug binding before enabling the optional analyzer. The debug deploy produces the project KLIB and the compiler-only checker JAR.

```sh
python3 dev.py build
export GODOT_KOTLIN_COMPLETION_HOST="$PWD/binding/compiler-tools/editor-completion/host.py"
tools/Godot.app/Contents/MacOS/Godot --editor --path test-project
```

Set `godot_kotlin/editor/use_builtin_editor` to `true` to edit Kotlin in Godot. The absolute host path selects a trusted executable from the launch environment. Use `GODOT_KOTLIN_COMPLETION_BUILD_DIR` for a custom Gradle build directory or `GODOT_KOTLIN_COMPLETION_KONANC` for the matching pinned Native compiler at a custom location.

The editor sends the current buffer and identifiable dirty Kotlin tabs to a short-lived external compiler process. The host snapshots closed Kotlin files under the deployed project's `res://scripts` tree, project-local Gradle source roots, and any additional roots authorized at launch. The debug deploy runs `writeEditorCompletionSourceRoots`, which publishes the actual `macosArm64` main compilation’s source-set directories in `.godot/kotlin-source-roots.txt`. It includes inherited and custom source directories under the Godot project. Generated binding directories, test source sets and sources outside the Godot project are excluded. Run the Gradle task again after changing the build model. The host reads this manifest as data and never starts Gradle. Set `GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS` to a colon-separated list such as `kotlin:modules/game/src`. Use `.` to scan the whole project within the bounds below. Absolute paths, parent paths and symlink roots are excluded. Active and dirty buffers take precedence over disk. K2 analyzes those sources against the deployed KLIB, and its source scope takes precedence over the compiled Godot table for classes it analyzed. Immediate completion remains available while K2 runs.

K2 checks the static receiver against visible top-level, enclosing-block and member extension declarations. For function-body completion, it observes the compiler’s implicit receiver stack. This includes receiver lambdas, enclosing inner-class instances, and inherited extensions with substituted receiver types. It applies the compiler’s visibility check and excludes outer receivers shadowed by supported class and lambda type-use DSL markers. A static nested class does not inherit an outer instance’s scope. It checks direct and parameterized generic receiver bounds using FIR type substitution. Public extensions from the pinned binary library also participate through explicit, alias, star and default imports. Navigation resolves local shadowing to the innermost declaration. When a lookup names a function call, K2 resolves the original arguments and identifies the chosen declaration. Hover can prepare a result. Only an explicit CodeEdit lookup opens it, and the editor and unsaved buffers must still match. Registered Kotlin script files open through Godot’s normal script editor. Closed Kotlin helper files from the project index open at the declaration in a read-only CodeEdit preview. The editor checks the disk digest before using either kind of indexed source. Ambiguous and invalid calls have no navigation target. For overloads spread across implicit dispatch receivers, navigation requires a call so FIR can use the actual arguments and fall back to an applicable outer overload. A resolved function call into the pinned Kotlin/Native standard library can also open the matching bundled source. The host checks the source ZIP and KLIB index hashes and uses the compiler’s exact overload signature and source coordinates. If unrelated indexed files prevent IR generation, the retry uses the deployed libraries and unsaved buffers. It must resolve the same FIR signature before the result is accepted.

To discover dependencies already available to Gradle, run the offline task after resolving and building the same macOS project:

```sh
binding/gradlew -p binding --offline writeEditorCompletionDependencyAttachments
```

Pass the same `-Pgodot.project` and `-Pgodot.buildDir` options used for the binding build, if customized. The task queries macOS ARM64 main’s resolved module artifacts, including transitive modules. It pairs a packed Native KLIB with the selected sources artifact of the same Gradle component, hashes both, and snapshots them in the trusted build directory. The editor automatically consumes that model for the recorded Godot project. Locally available binaries can still contribute to analysis without a source artifact. Navigation requires one matching source archive entry and exact declaration coordinates. The editor never starts Gradle or downloads artifacts, and this task requires `--offline`.

To attach a third-party Kotlin/Native library, set `GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS` to the absolute path of a manifest you control. The editor host uses the verified packed KLIB for completion and opens the matching source in the read-only preview. The manifest is selected at launch and stays outside the Godot project settings.

```json
{
  "version": 1,
  "libraries": [
    {
      "id": "example-library",
      "klib": "/absolute/path/library.klib",
      "klib_sha256": "<verified 64-digit lowercase SHA-256>",
      "sources": "/absolute/path/library-sources.zip",
      "sources_sha256": "<verified 64-digit lowercase SHA-256>",
      "archive_prefix": "commonMain"
    }
  ]
}
```

Use the binary and sources published for the same Native build. The source attachment can be a ZIP or sources JAR. By default the archive mirrors the file paths stored in the KLIB. The optional `ir_prefix` strips an explicit producer path prefix and `archive_prefix` prepends an archive folder. Both default to an empty string. The host snapshots the exact hashed KLIB bytes before compiling and verifies the archive hash, declaration path, and IR coordinates before opening source. It refuses missing, mismatched, ambiguous, or oversized attachments. A manifest can contain eight pairs, with a combined 64 MiB KLIB budget, a combined 16 MiB archive budget, and an 8 MiB cap per archive. Explicit attachments take precedence over Gradle-discovered artifacts and share the same limits. The attached KLIB must be compatible with the pinned Native compiler and include usable IR and source coordinates.

Each editor permits one in-flight compiler request. A requested jump takes priority over completion and hover. Requests use private temporary files. Closing the editor or reloading the language deletes the request, which cancels the compiler process. The compiler has a 15-second deadline, or 23 seconds with the expanded index below. Results for an unchanged editor request are refreshed on demand after five seconds.

Open dirty Kotlin tabs are analyzed together when the editor can identify each tab and the snapshots fit within eight additional files and 256,000 total characters. The disk scanner has a four-second budget and visits at most 32,768 entries, 16 directory levels per root, 16 manually configured roots, and 32 Gradle roots. It reads up to 16 KiB per source and uses top-level declaration names, imports, and the completion prefix to prioritize dependencies through up to eight levels. This can keep the relevant dependency chain ahead of unrelated files in the same package. The priority scan is lexical and K2 checks the selected sources. By default K2 receives at most 256 distinct closed files and 2 MiB of closed source. Set `GODOT_KOTLIN_COMPLETION_LARGE_INDEX=1` in the editor launch environment to raise the per-request limits to 768 files, 6 MiB, and 64 lexical dependency levels. The scanner’s four-second and 32,768-entry bounds still apply. Symlinks, hidden directories, and `.gdignore` trees are excluded. Byte-identical source mirrors are deduplicated. A read-only preview accepts at most 256,000 UTF-8 bytes. Graphs beyond the scanner and compiler budgets, source roots outside the Godot project, unavailable or ambiguous Gradle source variants, other Kotlin targets, binary declarations without usable IR coordinates, context-parameter extension completion, and implicit-receiver scopes outside the captured function bodies remain open. A completion request considers at most 16 implicit receivers and 512 callable names per receiver.

Run `python3 parity/editor_tooling.py --compiler` to verify unsaved inference, K2 library and source member completion, binary and source alias imports, supplemental roots, generic receiver bounds and lexical shadowing, and navigation to inherited, dirty and closed declarations in the real headless editor. It also checks a Gradle-discovered root with 320 unrelated files in the same package, a same-package and imported dependency chain, the selected project overload, a read-only project library preview, the exact declarations of two binary standard-library overloads, and two overloads in a separately built Native KLIB. The probe also resolves direct and transitive KLIBs and source variants from an offline Gradle repository, opens both in CodeEdit, and checks an expanded index of 314 files with a 34-file dependency chain. It verifies receiver-lambda and enclosing-instance scope, inherited extension navigation, overload fallback, DSL marker shadowing, and the static nesting boundary. The same host refuses mismatched binary and source digests and a correctly hashed archive with wrong declaration coordinates.
