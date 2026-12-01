# Nested standard collection arguments in callable-reference aliases

The official Godot 4.8 beta3 CodeEdit fixture looks up a callable reference from an unsaved buffer. Its outer qualified alias supplies `kotlin.collections.List<T?>` and `kotlin.Int` to its inner alias. The inner alias reverses the arguments to produce `Map<Int, List<String?>>`. A wider `Any?` overload and a nullable Int overload are present.

The stock host misses the nested Map overload. The candidate jumps to the exact overload and preserves the Int control. It still refuses a qualified file-private wrapper, an omitted inner wrapper and an omitted exact overload. The editor buffer, caret and saved files remain in place.

The dependency proof shares one bounded type-argument reader between function aliases and qualified collection wrappers. In wrapper declarations the closed grammar permits formals and fully qualified Kotlin built-ins, with nested List, Set and Map of their declared arities. It rejects unqualified or external nested types, projections, star arguments, function types, missing formals and incomplete alias chains. The compiler selects the overload. The engine, compiled inputs, and fixtures are identical across the real stock and candidate runs. The Native and compiler products come from the compatible pinned beta3 freeze recorded in the manifest.

```sh
python3 -B parity/editor_tooling.py --only kbudgetnestedhopsreference
python3 -B nested-wrapper-scope.py /path/to/checkout after
python3 -B fixture-scope.py /path/to/checkout after
```
