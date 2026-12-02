# Authored trailing-lambda completion

The native editor requests Kotlin completion from Beta 3 CodeEdit with the caret after the partial selector and before the authored lambda. The reproduction uses official macOS `4.8.beta3.official.c51ff06e8`, Kotlin/Native `2.4.21`, and the versioned test `python3 -B -u parity/editor_tooling.py --only kcalllambdacompletion`.

The frozen review baseline is `b1e2ddb105fc78b4d96f4f85e68eeb0992664e2b`. Its Debug native SHA-256 is `7ad96591e79f0fcf633840aafa74a189274e559db1ccdba48ce042abe9b426fc`. The clean private candidate build returned 0 and produced Debug native SHA-256 `a5ccdc54fc2b5543415c2a47c9d0bbc193694844cdaf701021a56cb78fbe675e`. Both editor sessions used the same fixtures and per-case expectations. The harness returns 1 if any assertion fails, while Godot returns the assertion count.

The baseline Godot process returned 5. It omitted the correct bare, renamed import and package-qualified candidates. Its extension menu included the wrong method for the authored call and offered entries for an incompatible lambda. The candidate Godot process returned 0. The four repaired cases and the ordinary parenthesized control each showed the sole proved candidate, preserved the authored suffix through both stock confirmation modes, and restored the original dirty buffer in one undo. It kept the saved file intact. It refused excess candidate names, private functions, ambiguity, an incompatible lambda and an unfinished lambda.

Scope remains bounded by the source inventory and spelling budgets. Each repair requires a complete captured corpus and an actual successful compiler check after substituting the displayed spelling while retaining the authored type arguments, argument list and lambda. The stock CodeEdit confirmation range is unchanged. Its separate minimal probe and source references are in `codeedit-range`.

The existing qualified package and exact context extension suites each returned 0 on the candidate. The JSON record contains their exact commands, markers, exits and durations.
