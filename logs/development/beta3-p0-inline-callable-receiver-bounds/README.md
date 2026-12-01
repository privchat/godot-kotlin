# Callable types inside inline receiver bounds

The beta3 CodeEdit fixture uses an unsaved function declaring `T : ZGroupedBudgetGeneric<Map<String, (List<ZGroupedBudgetPayload>) -> Int>>`. Its own source supplies the typed argument to the nullable overload. There are 260 unrelated Kotlin files in the receiver package against the normal 256-file index.

On stock `dad93ea7`, `python3 parity/editor_tooling.py --only kbudgetinlinefunctionbound` exited 1 in 111.6 seconds. The direct control jumped correctly. Both the grouped receiver call and the nullable safe call missed the selected source declarations. The inline bound reader rejected parentheses before they reached the bounded Kotlin type parser.

The patched host includes each callable argument type in the existing dependency proof. Its type parser must consume the whole bound and keeps its existing nesting and argument limits. The same official macOS arm64 Godot 4.8-beta3 session exited 0 in 76.3 seconds. Both calls selected the correct declaration in a read-only preview. The invalid argument, computed receiver and omitted nested type all refused. The refusal checks observed unchanged buffers, caret and current script, and the authored disk source stayed unchanged. The scanner matrix passed 111 cases and 790 checks.

[Stock editor log](before.log) · [Patched editor log](after.log) · [Index control](index-control.log)

The previously supported named inline bound passed again against the patched host. [Named-bound control](named-inline-control.log) · [Recorded exits and hashes](result.json)
