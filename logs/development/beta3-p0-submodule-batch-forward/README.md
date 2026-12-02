# Verified local submodule group update

Official Godot 4.8-beta3 on macOS arm64 opened the native Tools menu in a private Git fixture with two nested sibling checkouts, a real parent gitlink plan, and both commits present locally. The official engine signature passed verification. No GUI or external endpoint participated.

The exact pre-change source with the same test could not find the group action and exited 1. The candidate updated both checkouts in one confirmation with ordered, content-addressed checkpoints. It resumed only the remaining checkout after SIGKILL following the first Git switch. A second SIGKILL after writing the next checkpoint proved that reopening uses the same saved record and inode when Git had yet to switch that checkout.

Nine focused modes passed. They cover completion, cancellation, a user edit after preview, a concurrent record publication after preview, a user edit between two updates, both restart positions, insufficient receipt capacity, and an altered native checkout reflog. Cancellation, refusal, and completed no-op checks kept Git data and recovery records intact. Each success compared actual file bytes, staged index, HEAD, refs, Git objects, and receipt hashes against the fixture's expected state. The previous one-step continuation passed five separate control cases.

The group runs prepared Git switches in order with individual durable checkpoints. It requires the existing owned-repository and exact write/switch grants. Cross-repository atomic updates, external routes, and checkout recovery without a verified receipt remain open.

See [manifest.json](manifest.json) for exact commands, exits, case reports, and hashes and [raw.zip](raw.zip) for original output.
