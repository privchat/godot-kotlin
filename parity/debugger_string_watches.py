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
    ("p note?.substr(0, times + 1)", ""),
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


def groups():
    result = [list(group) for group in GROUPS]
    result[0] += [
        ("p transferAccessor?.substr(0, missing)", ""),
        ("p null?.substr(0, transferAccessor)", ""),
        ("p transferAccessor?.substr(0, 1)?.find(unknown)", ""),
        ("p transferAccessor?.substr(0, 1)?.find(,)", ""),
        ("p transferAccessorTrace", "agagagagagag"),
    ]
    result[-1] += EXTRA
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, groups())
