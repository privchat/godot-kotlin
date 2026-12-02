# Positional destructuring and member navigation

The same CodeEdit fixture and signed official Godot 4.8-beta3 build ran on both sides. The source runner, fixture, Native library, engine, and deadlines match. The production changes are in the PSI sidecar and the Python completion host.

Real CodeEdit selects the Int overload on its own source line, preserves binding shadowing and restoration, and resolves a destructured for-loop variable. The original host jumped despite a missing ignored component and despite an omitted more-specific component. The candidate refuses both queries and keeps the active buffer and disk unchanged. The existing non-destructured loop navigation gate is also included.

The pinned Native compiler confirms an ignored slot still requires a valid component operator even though it creates no local binding.

[Manifest](result.json) · [Raw evidence](raw.zip)
