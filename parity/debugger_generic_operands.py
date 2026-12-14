"""Exercise opaque generic operands, projections and nested arguments without inspection."""
import sys
from debugger_object_assignments import generate as objects, run
from debugger_object_writebacks import generate as writes


def assignment():
    source, cases = objects()
    for tag in cases:
        name = tag + "Delta"
        projection = "*" if tag.startswith("Internal") else "List<Long?>"
        source = source.replace(f"class {name}(val amount: Long)",
                                f"class {name}<T>(val amount: Long, val payload: T)")
        source = source.replace(f"value: {name}", f"value: {name}<{projection}>")
        source = source.replace(f"{name}(2L)", f"{name}(2L, listOf(1L, null))")
    return source, cases


def writeback():
    source, cases = writes()
    for scalar in ("Long", "Int", "Float", "Double", "Byte", "Short"):
        name = scalar + "Delta"
        source = source.replace(f"class {name}(val amount: {scalar})", f"class {name}<T>(val amount: T)")
        source = source.replace(f"value: {name})", f"value: {name}<{scalar}>)")
        source = source.replace(f"): {name} {{", f"): {name}<{scalar}> {{")
    return source, cases


if __name__ == "__main__":
    run({"assignment": assignment, "writeback": writeback}[sys.argv.pop(1)])
