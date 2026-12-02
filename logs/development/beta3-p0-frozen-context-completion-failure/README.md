# Frozen beta3 contextual completion failure

The 10-step headless run stopped at step 4 on commit `3309890a`. Setup, native build and the Kotlin/Native gate exited 0. The editor check exited 1 after 7,598 seconds.

The generic context scope case failed its overload assertion. The trailing-lambda argument case also timed out twice with no `p5259` candidates. Dispatch and index-budget context groups both passed. The remaining six CI steps were not reached. The raw archive preserves the failed run and the context observations.
