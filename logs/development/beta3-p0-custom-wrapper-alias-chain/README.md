# Fully qualified collection wrapper chains in callable references

Baseline `788d181fb` could prove a single custom collection alias. With
two such aliases in a Kotlin callable-reference expected type, the
over-budget index selected the complete chain and both overloads but
refused the `List<String>` destination from CodeEdit.

The host now follows up to eight fully qualified wrappers. Each must
have a unique, selected, top-level, externally visible declaration, the
same ordered formal parameters at every hop and a terminal supported
Kotlin List, Set, or Map of the required arity. The selected declarations
and their imports enter the existing dependency closure. Cycles,
missing or unqualified hops and mismatched parameter forwarding still
refuse. The compiler remains responsible for resolving the exact
overload. The file, byte and depth budgets are unchanged.

```sh
python3 parity/editor_tooling.py --only kbudgetcustomhopsreference
PYTHONDONTWRITEBYTECODE=1 python3 wrapper-chain-scope.py /path/to/checkout after
PYTHONDONTWRITEBYTECODE=1 python3 fixture-scope.py /path/to/checkout
```

Using byte-identical official beta3 Godot, compiler plugin and debug
library inputs, the baseline refused the exact list overload (exit
1, 92.2 seconds). The patched
host opened it and preserved the nullable Int control (exit
0, 73.7 seconds). An otherwise
valid unqualified alias, an omitted inner wrapper with its outer
declaration still present, and an omitted exact overload with a wider
candidate present all refused. The real CodeEdit checked saved content
and caret preservation. Independent index runs cover 21 cases per host,
including the eight-hop positive and nine-hop refusal, plus four
assertions on the actual CodeEdit fixture's selected files.
