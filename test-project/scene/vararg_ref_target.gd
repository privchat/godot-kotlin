extends RefCounted

# P5-156 — a reference counted GDScript object: `GDScript.new()` answers it inside a Variant with no owner to hold
# its reference, so the generated call refuses it by name (a typed owner-taking member is the way to keep one).
var tag := "ref"
