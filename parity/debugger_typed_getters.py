"""Explicit getter result types must not trigger evaluation when inspecting members."""
from debugger_computed_members import generate as baseline, run


def generate():
    source, cases = baseline()
    # Preserve source lines and stop expectations from the untyped control.
    source = source.replace("get() {", "get(): Packet {", 3)
    source = source.replace("get() {", "get(): Long {")
    return source, cases


if __name__ == "__main__":
    run(generate)
