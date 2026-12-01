# Official beta3 recovery of two separately witnessed partial structural directories

The actual editor file recovery menu accepts two independent still-present destination structural directories with missing tracked files while another opposite-side slot remains. Every missing path belongs to the verified partial destinations. Each destination directory has a surviving tracked file and its exact currently materialized layout is checked in place. File confirmation still restores only one path; the next menu opens for the second path. The third confirmation exchanges the independent opposite-side slot. Partitioning is bounded by the existing file and byte limits.

The probe covers forward and reverse mixed-staging recovery. It verifies each restored file's bytes, both retained parent identities and all unaffected inodes/bytes, original index, refs, reflog, receipt and the displaced shape. An extra empty directory in the second partial layout causes preview refusal. A user file added at the second missing path after preview survives and the first file is left absent.

Run `python3 parity/editor_vcs.py --submodule-structural-neighbor-only partial-pair` and `partial-pair-refusals` with the pinned official editor and a compatible Debug extension. The manifest lists the stock control, exact source hashes and prior single-structure and combined file/directory regressions.
