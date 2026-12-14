"""One field list for the tool scripts, inherited scene and readback oracles."""
# Godot text format uses column vectors for Transform2D/Projection, rows for Basis.
# The first parent revision and both script initializers agree and differ from the revert value.
FIELDS = {
    "delta": ("Vector2", "1, 2", "0, 0"),
    "cell": ("Vector2i", "3, 4", "0, 0"),
    "axis": ("Vector3", "1, 2, 3", "0, 0, 0"),
    "grid": ("Vector3i", "1, -2, 3", "0, 0, 0"),
    "quad": ("Vector4", "1, 2, 3, 4", "0, 0, 0, 0"),
    "quadi": ("Vector4i", "-1, 2, 3, 4", "0, 0, 0, 0"),
    "bounds": ("Rect2", "1, 2, 3, 4", "0, 0, 0, 0"),
    "tile": ("Rect2i", "1, 2, 3, 4", "0, 0, 0, 0"),
    "tint": ("Color", "1, 0.5, 0.25, 1", "0, 0, 0, 1"),
    "spin": ("Quaternion", "0, 1, 0, 0", "0, 0, 0, 1"),
    "ground": ("Plane", "0, 1, 0, 2", "0, 0, 0, 0"),
    "box": ("AABB", "1, 2, 3, 4, 5, 6", "0, 0, 0, 0, 0, 0"),
    "place2": ("Transform2D", "1, 0, 0, 1, 5, -3", "1, 0, 0, 1, 0, 0"),
    "turn": ("Basis", "2, 0, 0, 0, 1, 0, 0, 0, 1", "1, 0, 0, 0, 1, 0, 0, 0, 1"),
    "place3": ("Transform3D", "1, 0, 0, 0, 1, 0, 0, 0, 1, 1, 2, 3", "1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0"),
    "lens": ("Projection", "2, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1", "1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1"),
}


def kotlin(source):
    imports, fields = [], []
    for key, (kind, initial, _) in FIELDS.items():
        imports.append(f"import godot.scripting.{kind}")
        args = initial if kind.endswith("i") else ", ".join(str(float(n)) for n in initial.split(","))
        fields += [f"    @Export var {key}: {kind} = {kind}({args})", f"    fun kotlin_{key}(): {kind} = {key}"]
    names = ", ".join(f'"{k}"' for k in FIELDS)
    fields.append(f"    fun _property_can_revert(property: StringName): Boolean = property.text in setOf({names})")
    return source.replace("import godot.scripting.Export", "\n".join(imports) + "\nimport godot.scripting.Export").replace(
        "    fun kotlin_state", "\n".join(fields) + "\n\n    fun kotlin_state")


def managed():
    fields = []
    for key, (kind, edited, _) in FIELDS.items():
        typ = "Aabb" if kind == "AABB" else kind.removesuffix("i") + "I" if kind.endswith("i") else kind
        # Construct identical managed defaults, including the non-identity matrices.
        width = {"Transform2D": 2, "Basis": 3, "Transform3D": 3, "AABB": 3, "Projection": 4}.get(kind)
        if width:
            parts = edited.split(", ")
            edited = ", ".join(f"new Vector{width}({', '.join(parts[n:n+width])})"
                               for n in range(0, len(parts), width))
        if typ == "Color":
            edited = edited.replace("0.5", "0.5f").replace("0.25", "0.25f")
        fields.extend([f"[Export] public {typ} {key} = new {typ}({edited});", f"public {typ} kotlin_{key}() => {key};"])
    names = " or ".join(f'"{k}"' for k in FIELDS)
    fields.append(f"public override bool _PropertyCanRevert(StringName property) => property.ToString() is {names};")
    return fields


def parent_fields(revision):
    lines = []
    for key, (kind, edited, _) in FIELDS.items():
        # Ensure even a saved identity is distinct from both inherited revisions.
        if revision == 2:
            edited = {"spin": "1, 0, 0, 0", "ground": "1, 0, 0, 3", "tint": "0, 1, 0, 1"}.get(
                key, "6, " + edited.split(", ", 1)[1])
        lines.append(f"{key} = {kind}({edited})\n")
    return "".join(lines)


def driver(source):
    def values(index):
        return "{" + ", ".join(f'"{k}": str_to_var("{row[0]}({row[index]})")' for k, row in FIELDS.items()) + "}"
    return source.replace("@EDITED@", values(1)).replace("@DEFAULT@", values(2))
