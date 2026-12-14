"""Exercise inline subscripts and direct, callback-free cross-file writeback."""
import sys
from debugger_external_board import split_sources, multi, run


def generate(mode):
    if mode == "inline":
        script, cases = multi()
        prefix, board = script.split("private class ContinuationMemberBoard(")
        board = board.replace("operator fun ", "inline operator fun ")
        return prefix + "private class ContinuationMemberBoard(" + board, {}, cases
    if mode not in ("direct", "direct-inline"):
        raise ValueError(mode)
    caller, board, cases = split_sources(True)
    # Keep the original line offsets so both layouts use the same breakpoint map.
    caller = caller.replace('''ContinuationMemberBoard { mark ->
                continuationTrace += mark
                observed += 2L
            }''', '''ContinuationMemberBoard(this)


''')
    board = board.replace("private val effect: (String) -> Unit", "private val owner: BreakStore")
    for mark in ("g", "s"):
        board = board.replace(f'effect("{mark}")', f'owner.continuationTrace += "{mark}"')
    if mode == "direct-inline":
        board = board.replace("operator fun ", "inline operator fun ")
    for fixture, expected in cases.values():
        # No callback frame: after leaving arithmetic the next caller statement
        # is the return, with all three index effects and the RHS committed.
        del fixture["expected_full_stacks"][-2]
        del expected[-2]
        expected[-1][1]["observed"] = 312
        fixture["results"][-1] = fixture["results"][-1].replace(":316:", ":312:")
    return caller, {"board.kt": board}, cases


if __name__ == "__main__":
    caller, extra, cases = generate(sys.argv.pop(1))
    run(lambda: (caller, cases), extra_sources=extra)
