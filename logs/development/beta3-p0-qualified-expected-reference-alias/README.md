# Fully qualified expected aliases in callable-reference annotations

The official Godot 4.8 beta3 CodeEdit fixture navigates a callable reference with a fully qualified expected type and no explicit alias import. The target is the exact `Map<Int, List<String?>>` overload in a 256-file corpus. The existing bare nullable Int annotation is a control.

The resolver uses the package explicitly written in the annotation and the existing proof for one visible selected alias. The candidate opens the exact overload. A private qualified alias, an omitted nested alias, and an omitted exact overload remain refused. The saved source, caret, and unsaved buffer stay intact.

The annotation-selection probes additionally check whitespace and nongeneric spellings, an omitted direct alias or lexical shadow, absent packages, bad arity, and projections. Both hosts keep the prior collection graph assertions. The reference engine and compiled artifacts are byte-identical on both sides. The artifact commit differs from the source baseline only in the Python host, editor fixture and documentation relevant to this proof.

```sh
python3 -B parity/editor_tooling.py --only kbudgetqualifiedaliasreference
python3 -B qualified-fixture-scope.py /path/to/checkout after
python3 -B wrapper-graph-scope.py /path/to/checkout after
```
