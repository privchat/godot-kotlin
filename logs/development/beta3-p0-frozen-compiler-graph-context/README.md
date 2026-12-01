# Frozen beta3 compiler tooling results

Candidate `9bb34b5543376e5824389a9cf04ed9fdd994b74f` ran against the locked official macOS arm64 Godot `4.8.beta3.official.c51ff06e8`. The recorded clean-copy run passed setup, build and the Kotlin/Native gate. The fourth step, `dev.py check --headless`, exited 1 after 4,357 seconds. The ten-step suite did not reach subsequent gates.

- The core CodeEdit session exited 1 after 698.7 seconds. The 1,116-file graph probe failed to obtain `p5243LeafResult` for `p5243LeafR`. It observed the competing dirty tab. Declaration lookup depends on successful completion in this probe and was therefore skipped.
- The contextual CodeEdit session reached its original 1,080-second watchdog. The last recorded group was the contextual, generic and vararg argument proof with source prefix-budget coverage. This timeout is a separate observation from the core graph failure.

[Recorded CI result](ci-results.json) · [Compiler tooling output](kcompilercompletion.log)

## Focused reproduction

The same graph probe reproduced on `50c865c1` with the original 768-file and 12 MiB limits, 28-second completion observation and 25-second declaration observation. It uses the original offline Gradle metadata, Native compiler and unsaved competing tab. The headless single-session run exited 1 after 45.6 seconds in Godot, and offline fixture preparation passed. The menu was empty and the normal probe skipped the paired declaration lookup.

A diagnostic rerun observed the Native FIR member, a successful source and attachment receipt, and a fresh indexed declaration SHA. The verified callback reached the same CodeEdit caret and left its menu empty. Submitting the exact item directly to Godot at that caret produced the expected selectable completion row. The language callback had an exact cache key match, but the five-second warm-cache predicate refused the replay and supplied no inferred receiver. The comparison is recorded in the cache diagnostic log.

[Focused before log](focused-50c865c1-before.log) · [Gradle fixture log](focused-50c865c1-gradle.log) · [Runtime trace](focused-replay-diagnostics.log) · [Cache diagnosis](focused-cache-diagnostics.log)

## Delivery checks

The replay is attached to the same job only while the synchronous CodeEdit completion or symbol callback is on the stack. Request equality includes the active editor and resource IDs, resource path, compiler input including caret placement, prefix or lookup coordinates, and each dirty buffer snapshot. The coordinator rechecks those live inputs before dispatch. The replay observes the original job deadline after checking any indexed destination. A separately issued request with identical inputs still uses the five-second cache lease. Indexed source verification, compiler limits and scanner budgets remain in force.

On the final binding, the focused official beta3 session exited 0 in 36.6 seconds. CodeEdit offered the deep member and opened its declaration in read-only `Chain33.kt`. The 1,116-file corpus, 34-level chain, 768-file limit, 12 MiB profile and 800 competing unsaved references were present. The caret, both buffers and both disk sources stayed unchanged during delivery.

An ordinary query with the same buffer and caret after 5.1 seconds compiled again and delivered only the new receiver's option. The host recorded two compilations and two accepted receipts. The within-lease control reused the stable reply, rejected it after its source type changed, and then delivered the new option. It recorded two compilations and four receipts in the order accepted, accepted, refused, accepted.

[Final graph log](focused-fixed.log) · [Expired cache result](expired-cache/editor-completion-delivery.json) · [Warm cache result](warm-cache/editor-completion-delivery.json) · [Verified debug deployment](fixed-deployment.json)

## Full core editor recheck

The standalone official beta3 compiler core session passed with exit 0. Godot completed in 716.9 seconds under the existing 1,080 second watchdog, and the full harness took 781.3 seconds. Completion and lookup both passed on the 1,116-file graph. The editor also preserved the caret, both buffers, and the disk files.

[Core Godot log](core-fixed.log) · [Core harness output](core-fixed-console.log)
