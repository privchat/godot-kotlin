"""Run compound updates against a board declared in a separate Kotlin source file."""
from debugger_multi_writebacks import generate as multi, run


def split_sources(external_value=False):
    script, cases = multi()
    caller, board = script.split("private class ContinuationMemberBoard(")
    caller = caller.replace("private class ContinuationMemberAmount(", "internal class ContinuationMemberAmount(")
    helper = "package test.project\n\ninternal class ContinuationMemberBoard(" + board
    if external_value:
        declaration = "internal class ContinuationMemberAmount(val number: Long)"
        assert caller.count(declaration) == 1
        caller = caller.replace(declaration, "")
        helper += "\n" + declaration + "\n"
    # The setter belongs to another file. Step out to the first authored callback
    # statement in the caller, never to a same-numbered line in an unrelated file.
    lines = caller.splitlines()
    for fixture, expected in cases.values():
        frame, values = expected[-2]
        assert values["continuationTrace"] == "rcagzp"
        function = frame[-1]
        start = next(i for i, line in enumerate(lines) if f"fun {function}(" in line)
        callback = lines.index("            val board = ContinuationMemberBoard { mark ->", start)
        assert lines[callback + 1].strip() == "continuationTrace += mark"
        fixture["expected_full_stacks"][-2][2] = frame[1] = callback + 2
        values["mark"] = "s"
    return caller, helper, cases


if __name__ == "__main__":
    import sys
    external = "--external-value" in sys.argv
    if external:
        sys.argv.remove("--external-value")
    caller, helper, cases = split_sources(external)
    run(lambda: (caller, cases), extra_sources={"board.kt": helper})
