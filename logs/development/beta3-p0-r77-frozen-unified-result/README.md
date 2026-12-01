# Earlier frozen beta3 result

The clean ten-step run tested `2cfd9a1e`. Setup, build and the Kotlin/Native gate exited 0. The fourth step exited 1. The expanded Pull workflow and the complete CodeEdit core passed, including completion and lookup across the 1,116-file graph. The old monolithic context editor reached its 1,080-second deadline after the large prefix checkpoint. The run ended before the later C# and export steps.

This revision precedes the P5-261 lexical fix and the context partition. Those changes have separate [long-buffer evidence](../beta3-p0-late-buffer-codeedit/result.json) and [four-group evidence](../beta3-p0-context-partition-recheck/result.json).

[Ten-step report](ci-results.json) · [Complete check log (gzip)](ci-dev-check.log.gz) · [Editor log](kcompilercompletion.log)
