# Godot 4.8-beta3 Mesh surface callback widths

The probe calls the public `Mesh.generate_triangle_mesh()` API on fresh instances. The previous Kotlin dispatcher aliases eight overwide return values to valid lengths, flags or primitive types. The guarded dispatcher uses native defaults and all eight assertions pass. The typed official .NET reference agrees on indexed and non-indexed triangles, the UInt32 high bit, empty geometry and skipped primitives. The preceding Mesh count and blend-shape regressions pass in both languages.

The official API dump declares signed Int32 lengths and UInt32 format and primitive slots. `scene/resources/mesh.cpp` initializes lengths and format to zero and the primitive to `PRIMITIVE_MAX`. The engine shuts down with zero live Kotlin script instances. [Exit codes and artifacts](result.json)
