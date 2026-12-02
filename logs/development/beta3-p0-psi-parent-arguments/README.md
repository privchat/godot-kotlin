# Parent constructor arguments and inherited navigation

The same official beta3 CodeEdit fixture ran against the original PSI sidecar and a rebuilt Kotlin 2.4.21 sidecar. The editor, project fixture, completion host, deadlines and Native library match.

The original partial compiler path opened inherited members despite a bad parent argument, an unavailable private factory and an omitted narrower factory. Bounded PSI collects parent-constructor dependencies using the primary parameters and their declaration order. The resulting exact FIR answer requires clean compilation and a complete candidate closure. The candidate still selects the same five valid destinations and keeps source unchanged. The existing zero-argument and generic inheritance gate also passes.

The archive records the first scratch attempt with the old cached sidecar. Its failure is kept separate from the result obtained after rebuilding and checking the candidate sidecar.

[Manifest](result.json) · [Raw evidence](raw.zip)
