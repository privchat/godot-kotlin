"""Check object parameters without retaining payloads or invoking authored formatters."""
from debugger_scalar_assignments import debugger, run


def generate():
    lines = ["package test.project", "import godot.scripting.Export", "import godot.scripting.GodotScript",
             "class BreakStore : GodotScript() {", '    @Export var continuationTrace: String = ""']
    helpers, cases = [], {}
    for visibility in ("private", "internal"):
        for optional in (False, True):
            tag = visibility.capitalize() + ("Optional" if optional else "Required")
            cell, payload = tag + "Cell", tag + "Delta"
            function = "kotlin_update_" + tag.lower()
            helpers.extend([f"private class {cell}(var hits: Long = 0L)",
                            f"{visibility} class {payload}(val amount: Long) {{",
                            '    override fun toString(): String = error("formatter invoked")',
                            '    override fun equals(other: Any?): Boolean = error("equals invoked")',
                            '    override fun hashCode(): Int = error("hash invoked")',
                            '    val unsafe: Long get() = error("getter invoked")', "}"])
            operators = []
            for index, (name, (token, *_)) in enumerate(debugger.MEMBER_ASSIGNMENTS.items()):
                modifier = "inline " if (index % 2 == 0) == optional else ""
                operators.append((name, token, len(lines) + 1))
                lines.extend([f"    private {modifier}operator fun {cell}.{name}(value: {payload}{'?' if optional else ''}) {{",
                              '        continuationTrace += if (value === null) "n" else "v"' if optional
                              else '        continuationTrace += "v"',
                              "        hits += value?.amount ?: 1L" if optional else "        hits += value.amount", "    }"])
            lines.extend([f"    fun {function}(): String {{", '        continuationTrace = ""',
                          f"        val cell = {cell}()"])
            stacks, stops, anchors = [], [], []
            trace = ""
            for name, token, declaration in operators:
                anchors.append(declaration)
                for arg, expected in [(f"{payload}(2L)", f"<{payload}>")] + ([("null", None)] if optional else []):
                    lines.extend([f"        cell {token}", f"            ({arg})"])
                    for line in (declaration, declaration + 1):
                        stacks.append([6, debugger.STORE, line, name, debugger.STORE, len(lines), function])
                        stops.append(([debugger.STORE, line, name], {"value": expected, "continuationTrace": trace}))
                    trace += "n" if expected is None else "v"
            lines.extend(['        return "${cell.hits}:$continuationTrace"', '    }'])
            fixture = {"anchors": anchors, "step_after": anchors, "calls": [[function]],
                       "results": [f"{15 if optional else 10}:{trace}"], "unique_locals": ["value"],
                       "present_locals": {frame[1]: ["value"] for frame, _ in stops},
                       "record_full_stack": True, "expected_full_stacks": stacks}
            cases[tag] = (fixture, stops)
    return "\n".join(lines + ["}", *helpers, ""]), cases


if __name__ == "__main__":
    run(generate)
