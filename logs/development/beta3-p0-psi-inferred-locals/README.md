# Inferred immutable locals and member navigation

The same CodeEdit fixture and signed official Godot 4.8-beta3 build ran on both sides. The source runner, fixture, Native library, engine, and deadlines match. The production changes are in the PSI sidecar and the Python completion host.

Real CodeEdit selects the Int overload on its own source line through an inferred constructor, a named factory call and a copied immutable binding. It also preserves binding shadowing and restoration. The original host jumped despite an invalid factory argument or an omitted more-specific factory. The candidate refuses both queries and leaves the active buffer and disk unchanged. The existing typed ordinary scope gate is also included.

[Manifest](result.json) · [Raw evidence](raw.zip)
