# Unsaved dependency overlay diagnosis

The frozen combined regression at `ac686e46` exited 1. The first dirty
`chain_middle.kt` version failed to complete `chosen.base_` in
`debug_store.kt`. The revised dirty version completed `title`, and the disk
remained unchanged. The same session passed the 1,116-file graph. The frozen
log records the absent options, but no host receipt or phase timing for that
specific request.

The isolated checkout at `23b4f73f` reused the frozen compiled artifacts and
the pinned headless `Godot v4.8.beta3.official.c51ff06e8`. The diagnostic
keeps the original first generic completion, inherited navigation, dirty
`ChainBase` overlay completion, dirty `KotlinItem` revision and disk assertion.
The original runner prepared the same source roots, Gradle model and
libraries. The scratch probe exits immediately after that sequence. The only
changes add this diagnostic exit branch and host trace events. Neither the
production editor bridge nor semantic acceptance checks were edited.

Run in the disposable checkout with:
```sh
GODOT_KOTLIN_EDITOR_PROBE_FOCUS=compiler_overlay_probe \
GODOT_KOTLIN_OVERLAY_TRACE=/tmp/overlay-trace.jsonl \
python3 parity/editor_tooling.py --compiler --only kcompilercompletion --skip-compiler-context
```

The first diagnostic editor session exited 0 and reported all three overlay
conditions true. The outer runner refused that diagnostic exit because the
first early-quit branch left the inherited `chain_base.kt` view open. The
second branch closes the view as in the original full probe and additionally
records the host verification receipt. The original 30-second bridge and
35-second observation limits were used in both runs.

The first focused trace shows the exact `ChainBase` overlay in the host input,
285 indexed files, compiler completion in 9.69 seconds and a result containing
both `base_only` and `base_tagged`. Both requested revision snapshots reached
the host. The trace does not identify what stopped delivery in the older
frozen run. Treat that run as a recorded failure. Leave the diagnostic patch
out of production and keep the full compiler regression pending its clean
rerun.

The second diagnostic exited 0 at both layers. Its dirty first host receipt
returned true, then Godot reported both overlay versions and the disk assertion
true. The engine session took 46.2 seconds and the wrapper took 112.4 seconds.

## Controlled stale-prefix reproduction

The controlled probe reaches the same unsaved extension completion. Once the
host has generated the valid `base_` answer with both members, it waits for
the editor. The probe changes the trailing identifier to `tit`, requests
completion, restores the original `base_` text and caret without issuing a
third request, then releases the first answer. No alternate compiler result
or request deadline is injected. The stock editor launched the obsolete
`tit` request and presented no options for the restored prefix. It then
correctly processed the separate revised `KotlinItem` overlay. Both the
engine and the outer wrapper exited 1.

The source patch verifies a queued menu's prefix and normalized source
against the live CodeEdit at handoff, before the presence of a queued
request can suppress current-result verification. This comparison only
runs once the active host job settles. Explicit lookups keep their priority.
The fix preserves the original snapshot verification, deadlines and
editor/overlay checks. The controlled race is independently reproducible.
It does not identify the trigger of the uninstrumented frozen timeout.

Apply the diagnostic patch to a disposable checkout and add
`GODOT_KOTLIN_OVERLAY_QUEUE` pointing to an empty writable directory when
running the headless command above. The opened view and both edited
buffers are restored by the early exit branch.

The stock editor dylib came from the frozen `ac686e46` build. The editor
completion coordinator is byte-for-byte identical at `ac686e46` and
`23b4f73f` before the patch. The diagnostic host and fixtures use the
`23b4f73f` checkout. The fixed editor was compiled and deployed from that
checkout with the coordinator patch by running
`binding/gradlew -p binding --offline --console=plain --max-workers=2 deployDebugMacos`.
The native-only source gate, compilation, link and deployment all passed.
The engine and dylib digests are listed in `native-artifacts.sha256`.

The host trace is deliberately diagnostic-only. It records the overlay
variant and timing of selected fixture requests. It is suitable for the
synthetic scratch fixture supplied here. It must not be enabled for a user's
ordinary project.

The fixed controlled probe exited 0 at both layers. The initial
`ChainBase` answer received a valid receipt, the obsolete process never
launched, and CodeEdit showed exactly `base_only` and `base_tagged`. The
revised dirty overlay still completed `title`, with saved disk content
unchanged. Elapsed time was 46.5 seconds in Godot and 109.0 seconds including
host setup and controls. The unchanged `kquotedlabelmiddle` probe also
exited 0 at both layers after 16 exact edits and one refusal, in 119.2 seconds.

Use `queue-fix-git.patch` for the source change. The runnable
`queue-diagnostic-only.patch` reproduces the controlled schedule without
changing any production deadline and should be archived as evidence.
`SHA256SUMS.txt` covers the patch and test excerpts.
