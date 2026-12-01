Official macOS beta3 export template provenance

The old manifests cited the beta2 archive via historical iOS evidence while the installed macOS ZIP was from the locked beta3 TPZ. The preflight compares the locked archive with the hash of its macOS member and the actual installed ZIP. Temporary wrong member and wrong TPZ inputs were refused before an export could begin. The before summaries are from independent headless Debug and Release exports of the frozen 324939d1 snapshot.
