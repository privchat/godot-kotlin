"""Verify the non-mutating arithmetic fallback with typed object operands."""
from debugger_multi_writebacks import generate as multi, run


def generate():
    source, cases = multi()
    for scalar in ("Long", "Int", "Float", "Double", "Byte", "Short"):
        payload = scalar + "Delta"
        source = source.replace(f"(value: {scalar}): ContinuationMemberAmount",
                                f"(value: {payload}): ContinuationMemberAmount")
        source = source.replace(f"fun delta(mark: String, number: Long): {scalar} {{",
                                f"fun delta(mark: String, number: Long): {payload} {{")
        source = source.replace(f"return number.to{scalar}()", f"return {payload}(number.to{scalar}())")
        source += f'''
private class {payload}(val amount: {scalar}) {{
    override fun toString(): String = error("formatter invoked")
    override fun hashCode(): Int = error("hash invoked")
    override fun equals(other: Any?): Boolean = error("equals invoked")
}}
'''
    source = source.replace("value.toLong()", "value.amount.toLong()")
    for case, (_, stops) in cases.items():
        label = "<" + case.split("_")[1].capitalize() + "Delta>"
        for frame, values in stops:
            if values.get("value") is not None:
                values["value"] = label
    return source, cases


if __name__ == "__main__":
    run(generate)
