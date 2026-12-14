"""Exercise local, property and indexed Kotlin writebacks using the real debugger fixture."""
from debugger_scalar_assignments import ROOT, debugger, run

# Independent oracles for 12 op 3 and 20 op 5.
OPERATIONS = {"plus": ("+", (15, 25)), "minus": ("-", (9, 15)), "times": ("*", (36, 100)),
              "div": ("/", (4, 4)), "rem": ("%", (0, 0))}


def generate():
    source = (ROOT / "binding/src/scripts/kotlin/break_store.kt").read_text()
    start = source.index("    fun kotlin_member_extension_compounds(")
    method = source[start:source.index("    fun kotlin_stored_lambda_snapshot(", start)]
    # Keep the three writeback paths. Direct calls and plusAssign have separate fixtures.
    method = (method[:method.index("        if (mode == 1L)")] +
              method[method.index("        if (mode == 2L)"):method.index("        if (mode == 4L)")] +
              method[method.index("        if (mode == 6L)"):])
    helpers = source[source.index("private class ContinuationMemberAmount("):]
    helpers = helpers[:helpers.index("\n}", helpers.index("private class ContinuationMemberBoard(")) + 2]
    script = ['''package test.project
import godot.scripting.Export
import godot.scripting.GodotScript
class BreakStore : GodotScript() {
    @Export var continuationTrace: String = ""
''']
    tests = []
    for scalar in ("Long", "Int", "Float", "Double", "Byte", "Short"):
        for name, (symbol, results) in OPERATIONS.items():
            suffix = "_" + name + "_" + scalar.lower()
            script.append(f'''    private operator fun ContinuationMemberAmount.{name}(value: {scalar}): ContinuationMemberAmount {{
        continuationTrace += "p"
        return ContinuationMemberAmount(number {symbol} value.toLong())
    }}
''')
            body = method.replace("compounds(", f"compounds{suffix}(")
            body = body.replace("fun delta(mark: String, number: Long): Long", f"fun delta(mark: String, number: Long): {scalar}")
            body = body.replace("return number\n", f"return number.to{scalar}()\n")
            for target in ("value", "owner().value", "board[row()]"):
                body = body.replace(f"            {target} +=", f"            {target} {symbol}=")
            script.append(body)
            tests.append((name, scalar, suffix, results))
    text = "".join(script) + "}\n\n" + helpers + "\n"
    return text, {suffix[1:]: debugger.private_member_value_writebacks(
        text.splitlines(), name, scalar, suffix, results) for name, scalar, suffix, results in tests}


if __name__ == "__main__":
    run(generate)
