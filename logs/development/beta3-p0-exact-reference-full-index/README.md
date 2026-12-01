# Exact CodeEdit menus in the full source inventory

The frozen beta3 CI failed in its source workflow. On the full project, the host returned a partial index for both reference menus before invoking the compiler; the same requests succeeded with a small complete project. The old host's package relevance filter skipped some inventory once the project exceeded 256 files, even with the normal 768-file and 12 MiB launcher profile.

Exact menus now compile against every authorized file that fits the existing caps. They still require the complete scope and a fresh source receipt; the 769-file control refuses instead of offering a partial menu. Ordinary completion and navigation still use their existing selection strategy. The fixture exercises reference menus in a fresh editor instance, so its four exact queries do not share one process timeout with the source navigation and hover matrix. Constructor observation uses the normal large-index request window; the compiler and delivery deadlines are unchanged.

The paired Godot evidence reused the frozen Native library, changed only the Python host and CodeEdit fixture, and ran offline without a window. The index selection test also restores its legacy regex control to the function-name capture and checks that computed and named defaults still cannot prove a partial-index jump.
