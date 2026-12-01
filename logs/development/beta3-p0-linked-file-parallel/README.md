# Parallel verification of linked worktree file actions

The frozen official beta3 check reached 62 of the 98 linked-file cases before the 540-second command limit expired. The check uses four round-robin selections of 23 regular cases in its existing four-worker pool. Each case has a temporary project and its own Godot settings and Git metadata.

An initial test that ran the entire matrix concurrently exceeded the established 45-second engine limit during the 64-file `full-root-set` apply. The same case passed when rechecked separately without changing that limit. The final schedule runs six large apply cases after the shared pool has settled. The per-case engine limits of 45 and 240 seconds, the 540-second command limits, Git permissions, cases, and assertions stay in effect.

The manifest records original case coverage and all five headless subprocess results. Each of the 98 cases must have both its engine success marker and the runner marker after Git and filesystem assertions. The raw archive also preserves the initial timeout and the focused rerun. The standalone default and repeatable explicit case selections remain available. The four Mono-specific cases still require explicit selection.

The standard regression gate schedules all five jobs automatically. To run this group independently after building the pinned debug addon, start `--shard 1` through `--shard 4` against `parity/editor_vcs_linked_file.py` concurrently and then run `--serial-heavy`.
