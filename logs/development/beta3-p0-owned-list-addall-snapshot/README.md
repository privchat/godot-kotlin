# OwnedList addAll: one observed input, matching ownership

Baseline: `1adbc836a7118a50b14052c8cffa64faf824a97a`. All execution used the pinned macOS arm64 Godot 4.8-beta3 directly with `--headless --disable-crash-handler`. No desktop interaction. Both low-priority debug Native builds and Native-only gates passed. This is targeted evidence; the root batch owns full CI/export validation.

The old wrapper traversed `Collection` once to take references and then asked Native ArrayList to traverse it again to insert. A producer returning different objects on its second traversal puts unheld objects into the exported list. Native indexed self insertion also shifts its storage before iterating the alias: `[a,b].addAll(1,self)` became `[a,a,a,b]` although only one incoming `a` and one incoming `b` had tickets. The initial real overlapping sublist case crashed the engine.

The fix snapshots the input once before reading current container claims, then takes references and invokes the original backing insertion using that stable snapshot. Producer exceptions still refuse the copy before author additions. Index checks, including an empty input, remain the backing implementation's checks. Self/overlapping insertion now has explicit stable copy semantics; ordinary stable inputs retain their result. No new container escape/factory route is introduced.

## Cases and results

| Mode | Public exported `pack` path | Recorded baseline | Candidate |
|---|---|---|---|
|0|indexed self copy|exit 1; `aaab`, unheld=1|exit 0; `aabb`|
|1|indexed full overlapping sublist|initial engine SIGSEGV -11 after mode 0|exit 0; `aabb`|
|2|append full sublist|no separately retained baseline|exit 0; `abab`|
|3|indexed stable external list|exit 0|exit 0|
|4|size-stable producer changes between passes|exit 1; two passes, `abbb`, unheld=2|exit 0; one pass, `abaa`|
|5|negative index with nonempty producer|exit 0; index refused, original `ab`|exit 0|
|6|producer throws after first element|exit 0; source refused, original `ab`|exit 0|
|7|producer replaces exported property while reading|exit 1; two passes, wrong contents|exit 0; one pass, detached alias mutation|
|8|empty append|exit 0, false/no change|exit 0|
|9|empty input with negative index|exit 0; index refused|exit 0|
|10|empty input at valid end index|exit 0, false/no change|exit 0|
|11|indexed partially overlapping sublist|independent batch timed out at 60s; no raw per-case output retained|exit 0; `bab`|

The initial whole-process SIGSEGV stdout/stderr is retained in `before/initial-sigsegv.log`. The next independent baseline batch initially wrote only after all processes completed; its mode-11 timeout prevented its results from being written. This limitation is explicit rather than reconstructing missing evidence. The runner now writes every case immediately. Only safe baseline modes 0,3,4,5,6,7,8,9,10 were rerun; no further red sublist crash attempts were made.

The identical authored Kotlin fixture was built before and after; its SHA-256 also matches the deployed mirror. Every candidate case verifies actual private-alias contents and reference counts before the exported getter can reconcile; clears storage, reads the real engine property, frees the owner, and proves caller-only reference counts plus weak-reference reclamation.

Candidate: 12/12 independent processes exit 0; 24 property tickets + 13 container tickets = 37 takes, 2 property releases + 35 container releases = 37 releases. Every process individually has zero unheld, reconciliation takes/drops and live tickets. `per-case-counters.json` and individual raw logs retain signed counters and exact exits. Refusal controls validate both contents and cleanup. The generated test-project source mirror is intentionally omitted from the patch; deployment regenerates it.

Run: `python3 parity/owned-list-addall-snapshot/run.py --out /tmp/owned-list-addall-result`. Baseline safe modes can be selected with `--modes 0,3,4,5,6,7,8,9,10`; do not repeat known crashing red sublist cases.
