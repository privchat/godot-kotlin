"""Godot terminal Watch argument regression, including the original getter ledger."""
import argparse
from pathlib import Path
from debugger_member_watches import GROUPS, ROOT, verify

EXTRA = [
    ("p note?.substr(0, times)", "loca"),
    ("p $1?.substr(6, $2)?.to_upper()", "NOTE"),
    ("p note?.substr(6)?.length()", "4"),
    ('p note?.find("note", 1)', "6"),
    ('p note?.begins_with("local")', "true"),
    ('p note?.ends_with("missing")', "false"),
    ('p note?.find("?.")', "-1"),
    ('p note?.find(",)")', "-1"),
    ('p note?.find("\\"")', "-1"),
    ("p note?.left(times)?.right(2)", "ca"),
    ("p note?.substr(0, 1)?.find('l')", "0"),
    ("p null?.substr(0, times)?.length()", "<null>"),
    ("p note?.substr(0, $999)", ""),
    ("p note?.substr(0, debug_bump())", ""),
    ("p note?.substr(0, times + )", ""),
    ("p note?.substr(0,,times)", ""),
    ('p note?.find("unclosed)', ""),
    ("p note?.repeat(9999999)", ""),
    ('p self?.call("debug_bump")', ""),
    ('p note?.contains("cal-")', "true"),
    ('p note?.rfind("o")', "7"),
    ('p note?.findn("LO", 0)', "0"),
    ('p note?.rfindn("O", 5)', "1"),
    ('p note?.find("note", times)', "6"),
    ('p note?.substr( times , 2 )?.to_upper()', "L-"),
    ('p note?.substr(0, 9223372036854775808)', ""),
    ('p note?.substr(0, -1)', "local-note"),
    ('p note?.substr(1, 2, 3)', ""),
    ('p note?.substr(0, hits)', ""),
    ('p note?.substr(0, 2)?.debug_bump(1)', ""),
    ('p self?.get_parent()?.find("note")', ""),
    ('p note?.substr(0, 1)' + '?.to_lower()' * 63, "l"),
    ('p note?.substr(0, 1)' + '?.to_lower()' * 64, ""),
    ("p hits", "0"),
]


ARITHMETIC = [
    ("p note?.substr(0, times + 1)", "local"),
    ("p note?.substr((times - 1) * 2, times)", "note"),
    ("p note?.substr(times + 2 * 2, 8 / times)", "te"),
    ("p note?.left(13 % times + 2)", "loc"),
    ("p note?.right(times - 5 / 2)", "te"),
    ("p note?.substr(2 * ($2 - 1), $2)?.to_upper()", "NOTE"),
    ("p note?.find('o', times - -1)", "7"),
    ("p note?.substr(0, -times / 2 + 5)", "loc"),
]


MIXED = [
    ("p note?.left(int(times * 0.75))", "loc"),
    ("p note?.right(int(10.0 / times))", "te"),
    ("p note?.substr(int(1.5 * $2), int(2.25 + 1.75))", "note"),
    ("p note?.left(4 + int(-1.75))", "loc"),
    ("p note?.right(int((times / 3) * 2.5))", "te"),
    ("p note?.left(int(times / 3.0 * 2.5))", "loc"),
    ("p note?.find('o', int(times + 1.99))", "7"),
    ("p note?.left(int(int(3.8) * 1.5))", "loca"),
]


STRING_SUMS = [
    ('p note?.find("lo" + "cal")', "0"),
    ('p note?.rfind("n" + ("o" + "te"), times + 2)', "6"),
    ('p note?.rfind("n" + ("o" + "te"), times + 5)', "-1"),
    ('p note?.findn("L" + "O")', "0"),
    ('p note?.rfindn("N" + "OTE")', "6"),
    ('p note?.begins_with("" + note)', "true"),
    ('p note?.ends_with($1 + "")', "true"),
    ('p note?.contains(note + note)', "false"),
    ('p note?.find("?,+" + "?.")', "-1"),
    ("p note?.find('c' + 'al-')", "2"),
    ('p note?.find("\\"" + ",")', "-1"),
    ('p note?.find("甲" + "乙")', "-1"),
]


def groups(*, arithmetic=False, sums=False, typed=False, mixed=False):
    result = [list(group) for group in GROUPS]
    result[0] += [
        ("p transferAccessor?.substr(0, missing)", ""),
        ("p null?.substr(0, transferAccessor)", ""),
        ("p transferAccessor?.substr(0, 1)?.find(unknown)", ""),
        ("p transferAccessor?.substr(0, 1)?.find(,)", ""),
        ("p transferAccessorTrace", "agagagagagag"),
    ]
    result[-1] += EXTRA
    if arithmetic:
        for bad in ["hits + 1", "1 / 0", "2 % 0", "2 + debug_bump()", "1 + self",
                    "2147483647 + 1", "50000 * 50000", "1+missing", "3 ** 2",
                    "2 + (1", "1.0 + 2", "1+2)+(", "1+" * 64 + "1", "(" * 17 + "1" + ")" * 17]:
            result[0].insert(-1, (f"p transferAccessor?.substr(0, {bad})", ""))
        result[-1] += ARITHMETIC + [
            ("p note?.left(" + "(" * 16 + "times" + ")" * 16 + ")", "loca"),
            ("p note?.left(" + "0+" * 63 + "4)", "loca"),
            ("p note?.left(1" + " " * 253 + "+3)", "loca"),
            ("p note?.left(1" + " " * 254 + "+3)", ""),
            ("p note?.left(2147483647 - 2147483643)", "loca"),
            ("p note?.left((-2147483647 - 1) / -1)", ""),
            ("p note?.left(12 / 2 / 3)", "lo"),
            ("p note?.left(9 - 3 - 2)", "loca"),
            ("p null?.left(times / 0)", ""),
            ("p null?.left(times + 1)", "<null>"),
            ("p note?.left(1 + note)", ""),
            ("p note?.left($999 + 1)", ""),
            ("p note?.left(times / (times - 4))", ""),
            ("p note?.left(times + debug_bump())", ""),
            ("p hits", "0"),
        ]
    if sums:
        for invalid in ['"x" + transferAccessor', '"x" + debug_bump()', '"x" + self', '"x" + $999',
                        '"x" + 3', '"x" +', '"x" + ()', '("a" + "b"', '"a" + "b")', '"a" + "b" "c"',
                        '"a" + ("b").to_upper()', '"a" + "b" * 2', '"x" + ' + '(' * 17 + '"y"' + ')' * 17,
                        '+'.join(['"x"'] * 17), '"x"' + ' ' * 251 + '+"x"']:
            result[0].insert(-1, (f"p transferAccessor?.find({invalid})", ""))
        result[-1] += STRING_SUMS + [
            ('p note?.find("a" + times)', ""),
            ('p note?.contains("a" + $2)', ""),
            ('p note?.contains("a" + missing)', ""),
            ('p note?.contains("a" + debug_bump())', ""),
            ('p note?.find("no" + "te", times / 0)', ""),
            ('p note?.find(' + '+'.join(['""'] * 15 + ['"note"']) + ')', "6"),
            ('p note?.find("n" + ' + '(' * 16 + '"ote"' + ')' * 16 + ')', "6"),
            ('p note?.find("n"' + ' ' * 247 + '+"ote")', "6"),
            ('p null?.contains(note + "")', "<null>"),
            ('p hits', "0"),
        ]
    if mixed:
        result[-1] += MIXED
        for bad in ("int(1.0/0.0)", "int(1/-0.0)", "int(3.1 % 2)", "int(2.0 * 2147483647)",
                    "int(1.0 + hits)", "int(self)", "int(debug_bump())", "int(1.2.3)",
                    "int(0.5) + 1.0", "int(0.5 + )", "int(1e3)", "int(2.0", "int()",
                    "int(2.0) / 0", "int(" * 17 + "1.0" + ")" * 17):
            result[0].insert(-1, (f"p transferAccessor?.left({bad})", ""))
            result[-1].append((f"p null?.left({bad})", ""))
        result[-1].append(("p hits", "0"))
    if typed:
        for method in ("find", "findn", "rfind", "rfindn", "begins_with", "ends_with", "contains"):
            result[0].insert(-1, (f"p transferAccessor?.{method}(42)", ""))
            result[-1].append((f"p null?.{method}(times)", ""))
        for index in ["2147483647", "-2147483648"]:
            result[-1].append((f"p null?.left({index})", "<null>"))
        result[-1].extend([("p note?.contains($1)", "true"), ("p note?.right($2)", "note")])
        for bad in ['find(3)', 'contains(-1)', 'left("x")', 'substr(0, "4")',
                    'find("a", "1")', 'left(2147483648)', 'right(-2147483649)',
                    'find("x", 9223372036854775807)', 'substr(0, 1)?.find(5)']:
            result[0].insert(-1, (f"p transferAccessor?.{bad}", ""))
        for bad in ['find(times)', 'left(note)', 'contains($2)', 'substr(0, $1)',
                    'find("a", note)', 'right(4294967297)', 'find(3)', 'left("1")']:
            result[-1].append((f"p null?.{bad}", ""))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, groups(arithmetic=True, sums=True, typed=True, mixed=True))
