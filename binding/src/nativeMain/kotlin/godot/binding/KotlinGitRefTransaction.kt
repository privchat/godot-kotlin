package godot.binding

/**
 * Git acquires standard tracker, branch and worktree HEAD locks during prepare.
 * An OID compare-and-swap alone can replace a symbolic ref that resolves to the
 * same OID. Inspect the original refs with those locks held before committing.
 *
 * The controller has an isolated environment and a private transaction directory.
 * All acknowledgments and subprocess exits have bounds. On a refusal it sends
 * abort or closes Git's input, reaps both children, and removes its own FIFOs.
 */
internal val linkedGitRefTransaction = $$"""
    set -u
    directory=$1
    transaction=$2
    tracking=$3
    branch=$4
    shift 4
    worker=
    probe=
    wait_bounded() {
        local target=$1 deadline=$((SECONDS+$2))
        while kill -0 "$target" 2>/dev/null; do
            if (( SECONDS >= deadline )); then return 124; fi
            /bin/sleep 0.025
        done
        wait "$target"
    }
    stop_worker() {
        local target=$1 code
        if [[ -z "$target" ]]; then return; fi
        wait_bounded "$target" 2
        code=$?
        if [[ $code != 124 ]]; then return; fi
        kill -TERM "$target" 2>/dev/null || true
        kill -CONT "$target" 2>/dev/null || true
        wait_bounded "$target" 2
        code=$?
        if [[ $code != 124 ]]; then return; fi
        kill -KILL "$target" 2>/dev/null || true
        wait "$target" 2>/dev/null || true
    }
    cleanup() {
        # EOF aborts a prepared transaction whose commit was never requested.
        exec 5>&- 6<&-
        stop_worker "$probe"
        stop_worker "$worker"
        /bin/rm -f "$directory/request" "$directory/response" "$directory/probe"
    }
    trap cleanup EXIT
    trap 'exit 125' HUP INT TERM
    /usr/bin/mkfifo -m 600 "$directory/request" "$directory/response" || exit 125
    # Open both ends briefly so failure to start Git cannot block FIFO open.
    exec 3<>"$directory/request" 4<>"$directory/response"
    "$@" update-ref --stdin -m "linked branch from Godot editor" <"$directory/request" >"$directory/response" 3>&- 4>&- &
    worker=$!
    exec 5>"$directory/request" 6<"$directory/response"
    exec 3>&- 4>&-
    ACK=''
    expect() {
        IFS= read -r -t 5 ACK <&6 && [[ $ACK == "$1: ok" ]]
    }
    guard() {
        local ref=$1 output=$2 wanted=$3 result
        shift 3
        "$@" symbolic-ref --quiet --no-recurse "$ref" </dev/null >"$directory/probe" 2>/dev/null 5>&- 6<&- &
        probe=$!
        wait_bounded "$probe" 5
        result=$?
        if [[ $result == 124 ]]; then return 1; fi
        probe=
        [[ $result == $wanted && $(<"$directory/probe") == "$output" ]]
    }
    printf '%s\n' "$(<"$transaction")" >&5 || exit 125
    expect start && expect prepare || exit 125
    decision=abort
    if guard "$tracking" "" 1 "$@" && guard "$branch" "" 1 "$@" && guard HEAD "$branch" 0 "$@"; then
        decision=commit
    fi
    printf '%s\n' "$decision" >&5 || exit 125
    expect "$decision" || exit 125
    exec 5>&-
    wait_bounded "$worker" 5 || exit 125
    worker=
    [[ $decision == commit ]]
""".trimIndent()
