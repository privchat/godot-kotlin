"""Check ordered, single-evaluation multi-index updates at real debugger stops."""
from debugger_value_writebacks import generate as single, debugger, run, OPERATIONS


def generate():
    text, cases = single()
    # Two additional, distinct side effects must reach both get and set in order.
    text = text.replace("            board[row()]", '''            fun column(): Int {
                continuationTrace += "c"
                observed += 10L
                return 2
            }
            fun page(): Int {
                continuationTrace += "a"
                observed += 100L
                return 3
            }
            board[row(), column(), page()]''')
    prefix, board = text.split("private class ContinuationMemberBoard(")
    board = board.replace("row: Int", "row: Int, column: Int, page: Int")
    board = board.replace("check(row == 1)", "check(row == 1 && column == 2 && page == 3)")
    text = prefix + "private class ContinuationMemberBoard(" + board
    tests = {}
    for case in cases:
        name, scalar = case.split("_")
        tests[case] = debugger.private_member_value_writebacks(
            text.splitlines(), name, scalar.capitalize(), "_" + case, OPERATIONS[name][1],
            indexed=("rcagz", 316, "row: Int, column: Int, page: Int"))
    return text, tests


if __name__ == "__main__":
    run(generate)
