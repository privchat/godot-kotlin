"""Exercise generic operator declarations, including nullable and bounded payloads."""
import sys
import debugger_generic_operands as fixtures
from debugger_scalar_assignments import run


def assignment():
    source, cases = fixtures.assignment()
    source = source.replace("operator fun ", "operator fun <T> ")
    for tag in cases:
        name = tag + "Delta"
        projection = "*" if tag.startswith("Internal") else "List<Long?>"
        source = source.replace(f"value: {name}<{projection}>", f"value: {name}<T>")
        if tag.endswith("Optional"):
            cell = f"val cell = {tag}Cell()"
            source = source.replace(cell, cell + f"; val missing: {name}<List<Long?>>? = null")
    source = source.replace("            (null)", "            (missing)")
    return source, cases


def writeback():
    source, cases = fixtures.writeback()
    source = source.replace("operator fun ContinuationMemberAmount.", "operator fun <T : Number> ContinuationMemberAmount.")
    for scalar in ("Long", "Int", "Float", "Double", "Byte", "Short"):
        source = source.replace(f"value: {scalar}Delta<{scalar}>", f"value: {scalar}Delta<T>")
    return source, cases


if __name__ == "__main__":
    run({"assignment": assignment, "writeback": writeback}[sys.argv.pop(1)])
