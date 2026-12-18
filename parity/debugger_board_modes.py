"""Exercise inline subscripts and direct, callback-free cross-file writeback."""
import sys
from debugger_external_board import split_sources, multi, run


def generate(mode):
    if mode in ("bounded-number", "bounded-text"):
        kind = mode.split("-")[1]
        caller, extra, cases = generate("external-null-" + kind)
        bound = "Number" if kind == "number" else "CharSequence"
        board = extra["board.kt"].replace("J : " + bound + ">", "J>")
        # Resolve the bound by symbol, independent of the where-clause order.
        board = board.replace("page: I): ContinuationMemberAmount {",
                              f"page: I): ContinuationMemberAmount where J : {bound}, J : Comparable<J> {{")
        board = board.replace("value: ContinuationMemberAmount) {",
                              f"value: ContinuationMemberAmount) where J : Comparable<J>, J : {bound} {{")
        assert board.count("Comparable<J>") == 2
        return caller, {"board.kt": board}, cases

    if mode in ("external-null-number", "external-null-text"):
        script, _, _ = generate("nullable-reified")
        caller, board, cases = split_sources(True)
        _, after = script.split("private class ContinuationMemberBoard(")
        caller = caller.replace("fun column(): Int", "fun column(): Long?")
        caller = caller.replace("observed += 10L\n                return 2", "observed += 10L\n                return null")
        board = board[:board.index("private val effect")] + after + "\ninternal class ContinuationMemberAmount(val number: Long)\n"
        board = board.replace('effect("g")', 'forward("g")').replace('effect("s")', 'forward("s")')
        board = board.replace("    var stored", "    private inline fun forward(mark: String) = effect(mark)\n    var stored")
        if mode == "external-null-text":
            caller = caller.replace("fun column(): Long?", "fun column(): String?")
            board = board.replace("J : Number", "J : CharSequence").replace("J::class == Long::class", "J::class == String::class")
        return caller, {"board.kt": board}, cases

    if mode == "nullable-reified":
        source, extra, cases = generate("reified-get")
        prefix, board = source.split("private class ContinuationMemberBoard(")
        prefix = prefix.replace("fun column(): Long", "fun column(): Long?")
        prefix = prefix.replace("observed += 10L\n                return 2", "observed += 10L\n                return null")
        board = board.replace("column: J,", "column: J?,").replace("column.toInt() == 2", "column == null")
        return prefix + "private class ContinuationMemberBoard(" + board, extra, cases

    if mode in ("generic-inline", "reified-set", "reified-get", "reified-both"):
        source, extra, cases = generate("inline")
        prefix, board = source.split("private class ContinuationMemberBoard(")
        board = board.replace("operator fun ", "operator fun <I : Number, J : Number> ")
        board = board.replace("row: Int, column: Int, page: Int", "row: I, column: J, page: I")
        board = board.replace("row == 1 && column == 2 && page == 3",
                              "row.toInt() == 1 && column.toInt() == 2 && page.toInt() == 3")
        if mode.startswith("reified-"):
            # Distinct types and reversed declaration order on set test symbol-based lookup.
            prefix = prefix.replace("fun column(): Int", "fun column(): Long")
        if mode == "reified-both":
            # Exact pre-fix Native lowering regression, including the repeated I index.
            board = board.replace("<I : Number, J : Number> get", "<reified I : Number, J : Number> get")
            board = board.replace("check(row.toInt()", "check(row is I && row.toInt()")
        if mode == "reified-get":
            board = board.replace("<I : Number, J : Number> get", "<reified I : Number, reified J : Number> get")
            board = board.replace('effect("g")', 'check(I::class == Int::class && J::class == Long::class); effect("g")')
        if mode in ("reified-set", "reified-both"):
            board = board.replace("<I : Number, J : Number> set", "<J : Number, reified I : Number> set")
        if mode == "reified-set":
            board = board.replace('effect("s")', 'check(I::class == Int::class); effect("s")')
        return prefix + "private class ContinuationMemberBoard(" + board, extra, cases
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
