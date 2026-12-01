# Context editor recheck on the replay fix

The official beta3 arm64 Kotlin/Native build from `bb31e6e5` was checked with an experimental partition of the unchanged assertions into four independent editor sessions. Dispatch, scope, and contextual arguments all exited 0. The budget session found the expected P5-260 receiver. It failed both P5-261 completion and lookup after the long unsaved comment, then reached the existing 1,080 second watchdog. The harness exited 1. The runner partition is still under verification.

[Result and source digests](result.json) · [Engine log](kcompilercompletion-context.log) · [Harness output](focused.log)
