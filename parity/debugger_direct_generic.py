"""Probe direct T and reified operator frames in the official remote debugger."""
import sys
import debugger_generic_methods as wrapped
from debugger_multi_writebacks import generate as numeric
from debugger_scalar_assignments import run


def assignment():
    source, cases = wrapped.assignment()
    source = source.replace("inline operator fun <T>", "inline operator fun <reified T>")
    lines = source.splitlines()
    for index, line in enumerate(lines):
        if "operator fun" not in line:
            continue
        name = line.split("value: ")[1].split("<")[0]
        if name.startswith("Private"):
            lines[index] = line.replace(name + "<T>", "T")
            lines[index + 2] = f"        hits += (value as {name}<*>?)?.amount ?: 1L"
        if "reified" in line:
            check = "value === null || value is T" if name.startswith("Private") else "T::class.simpleName != null"
            lines[index + 2] += f"; check({check})"
    return "\n".join(lines) + "\n", cases


def writeback():
    source, cases = numeric()
    lines = source.splitlines()
    # All six caller types now resolve to one generic declaration per operator.
    # Preserve source coordinates for the independent caller and setter checks.
    declarations = {}
    for index, line in enumerate(lines):
        if not line.startswith("    private operator fun ContinuationMemberAmount."):
            continue
        op = line.split(".")[1].split("(")[0]
        if op in declarations:
            lines[index:index + 4] = [""] * 4
        else:
            declarations[op] = index + 1
            lines[index] = line.replace("operator fun ", "operator fun <T : Number> ").replace("value: Long", "value: T")
    for name, (fixture, expected) in cases.items():
        op = name.split("_")[0]
        target = declarations[op]
        fixture["anchors"][0] = fixture["out_after"][0] = target
        for stack, (frame, _) in zip(fixture["expected_full_stacks"], expected, strict=True):
            if frame[-1] == op:
                stack[2] = frame[1] = target
    return "\n".join(lines) + "\n", cases


if __name__ == "__main__":
    run({"assignment": assignment, "writeback": writeback}[sys.argv.pop(1)])
