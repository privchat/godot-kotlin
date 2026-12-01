# Nested qualified collection aliases in callable-reference navigation

The official Godot 4.8 beta3 CodeEdit fixture looks up a callable reference from an unsaved buffer against a 256-file corpus. The outer qualified alias passes another custom qualified alias as an argument to a second wrapper. The combined type is `Map<Int, List<String?>>`, and the wider `Any?` overload is also present.

The stock host misses the exact overload. The candidate opens its source and preserves the nullable Int control. The editor still refuses a qualified private nested alias, an omitted nested alias, and an omitted exact overload. The working file, caret and unsaved contents remain intact.

Each qualified wrapper proof admits up to eight distinct selected declarations. The traversal caches a declaration only after proving its target and all nested arguments. A repeated dependency reuses completed proof. Incomplete, cyclic, ambiguous, private and unsupported types are rejected before navigation. The index assertions cover the eight/nine-declaration boundary, a shared dependency and both direct and indirect cycles.

Red and green use the same official editor and Native/compiler inputs built from the clean candidate named in the manifest.

```sh
python3 -B parity/editor_tooling.py --only kbudgetgraphhopsreference
python3 -B wrapper-graph-scope.py /path/to/checkout after
python3 -B fixture-scope.py /path/to/checkout after
```
