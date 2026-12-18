"""Shared exact GPU transfer checks for window, package and headless runners."""
import re

ARCHIVED_CASES = ("square", "wide", "tall", "thin", "volume", "multi_region", "bc3")
CASES = ARCHIVED_CASES + ("pixel", "row", "odd_square", "tiled", "bc3_column", "bc3_square")
CORRECT_BEFORE_FIX = {"square", "pixel", "odd_square", "tiled", "bc3_square"}
MIP_ROW = re.compile(r"^TEXTURE_MIPS (\w+) bytes=(\d+) sync=true async=(true|false) updated_sync=true "
                     r"updated_async=(true|false) snapshots=true uint_refused=true rid_freed=true "
                     r"device_closed=true$")


def valid_rows(traces, original, *, archived=False):
    matches = [MIP_ROW.fullmatch(trace) for trace in traces]
    if not all(matches) or tuple(match[1] for match in matches) != (ARCHIVED_CASES if archived else CASES):
        return False
    for match in matches:
        expected = str(not original or match[1] in CORRECT_BEFORE_FIX).lower()
        if (match[3], match[4]) != (expected, expected):
            return False
    return True


def integer_rows(original=False, *, normalized=False):
    async_ok = str(not original).lower()
    for bits in ((8, 16) if normalized else (8, 16, 32)):
        for channels in ("R", "RG", "RGBA"):
            for sign in (("UNORM", "SNORM") if normalized else ("UINT", "SINT")):
                name = "".join(f"{c}{bits}" for c in channels) + "_" + sign
                for suffix, count in (("array", 119 + 24 + 4 + 2 + 1), ("volume", 255 + 16 + 4 + 2 + 1)):
                    yield (f"FORMAT_MIPS {name}_{suffix} bytes={count * len(channels) * bits // 8} "
                           f"sync=true async={async_ok} updated_sync=true updated_async={async_ok} snapshots=true "
                           "uint_refused=true rid_freed=true device_closed=true")


def verify_formats(text, fixed=True, *, volumes=False, depth=False, bc=False, integers=False, normalized=False):
    lengths = {"R8_UNORM": 87, "R8G8_UNORM": 174, "R8G8B8A8_SRGB": 348,
               "R16_SFLOAT": 174, "R16G16_SFLOAT": 348, "R16G16B16A16_SFLOAT": 696,
               "R32_SFLOAT": 348, "R32G32_SFLOAT": 696, "R32G32B32A32_SFLOAT": 1392,
               "BC3_SRGB_BLOCK": 144}
    if volumes:
        # Per-level texel counts for 13x7x5, 6x3x2, 3x1x1 and 1x1x1.
        lengths.update({"volume_" + name: 495 * (size // 87)
                        for name, size in lengths.items() if name.endswith("_SFLOAT")})
    if depth:
        lengths.update(depth_line=(17 + 8 + 4 + 2 + 1) * 4,
                       depth_odd=(3 * 5 * 33 + 1 * 2 * 16 + 8 + 4 + 2 + 1) * 8,
                       depth_cube=(512 + 64 + 8 + 1) * 4)
    if bc:
        # 4 + 2 + 1 + 1 + 1 blocks, independently rounded at every level.
        for family in ("BC1_RGB", "BC1_RGBA", "BC2", "BC4", "BC5", "BC6H", "BC7"):
            variants = ("UNORM", "SRGB")
            if family in ("BC4", "BC5"):
                variants = ("UNORM", "SNORM")
            elif family == "BC6H":
                variants = ("UFLOAT", "SFLOAT")
            for variant in variants:
                lengths[f"{family}_{variant}_BLOCK"] = 72 if family.startswith(("BC1", "BC4")) else 144
    flag = str(fixed).lower()
    expected = [f"FORMAT_MIPS {name} bytes={n} sync=true async={flag} updated_sync=true "
                f"updated_async={flag} snapshots=true uint_refused=true rid_freed=true device_closed=true"
                for name, n in lengths.items()]
    if depth and not fixed:
        # The cube never shifts width or height to zero, including the last level.
        cube = list(lengths).index("depth_cube")
        expected[cube] = expected[cube].replace("async=false", "async=true")
    if integers:
        expected.extend(integer_rows(original=not fixed))
    if normalized:
        expected.extend(integer_rows(original=not fixed, normalized=True))
    expected.append(f"FORMAT_RESULT passed=true expected_bug={str(not fixed).lower()}")
    if [s for s in text.splitlines() if s.startswith("FORMAT_")] != expected:
        raise ValueError("Extended texture readback mismatch")
    return expected[:-1]


def verify_staged(text, rows):
    staged = [line for line in text.splitlines() if line.startswith("STAGED_MIPS ")]
    expected = ["STAGED_MIPS " + row.split()[2] + " initial=true updated=true retained=true layer_refused=true"
                for row in rows]
    if not expected or staged != expected:
        raise ValueError("staged mip-chain checks missing or out of order")



def full_mip_rows(text, original, kotlin, *, integers=False, normalized=False):
    lines = text.splitlines()
    rows = [line for line in lines if line.startswith("TEXTURE_MIPS ")]
    sizes = [340, 224, 224, 64, 584, 9308, 144, 4, 128, 4980, 350548, 144, 368]
    verdict = f"TEXTURE_MIPS_RESULT passed=true expected_bug={str(original).lower()}"
    if (not valid_rows(rows, original) or [row.split()[2] for row in rows] != [f"bytes={n}" for n in sizes]
            or [line for line in lines if line.startswith("TEXTURE_MIPS_RESULT ")] != [verdict]):
        raise ValueError("Basic mip readback mismatch")
    rows += verify_formats(text, not original, volumes=True, depth=True, bc=True, integers=integers, normalized=normalized)
    if kotlin:
        verify_staged(text, rows)
    elif any(line.startswith("STAGED_MIPS ") for line in lines):
        raise ValueError("Unexpected Kotlin staged output in managed comparison")
    return rows


def verify_transfers(text, fixed):
    verify_pair_rows(text, fixed)
    verify_reuse(text, fixed)


def verify_pair_rows(text, fixed):
    rows = [line for line in text.splitlines() if line.startswith("PAIR ")]
    expected = [f"PAIR {i} correct={str(fixed or i % 2 == 0).lower()} prior={str(not fixed or i % 2 == 0).lower()} closed=true"
                for i in range(8)]
    if rows != expected:
        raise ValueError("unexpected paired transfers")


def verify_reuse(text, fixed):
    rows = [line for line in text.splitlines() if line.startswith("REUSE ")]
    if rows != [f"REUSE callbacks=12 correct={12 if fixed else 6} closed=true"]:
        raise ValueError(f"Unexpected device reuse result: {rows}")
    return rows[0]


def check_threads(text, mode, count):
    rows = [line for line in text.splitlines() if line.startswith("MIP_THREAD")]
    if mode not in ("safe", "separate") or len(rows) != count or len(set(rows)) != 1:
        raise ValueError((mode, rows))
    match = re.fullmatch(r"MIP_THREAD caller=([1-9][0-9]*) render=([1-9][0-9]*)", rows[0])
    if not match or (match[1] == match[2]) != (mode == "safe"):
        raise ValueError((mode, rows))
    return {"caller": int(match[1]), "render": int(match[2]), "callbacks": count}


def check_readback_threads(text, mode, count):
    """Bind each result to its two initial and one updated owner-thread callbacks."""
    threads = check_threads(text, mode, count)
    pending = None
    rounds = 0
    phase = 0
    basic_rounds = 0
    for line in text.splitlines():
        if line.startswith("MIP_THREAD"):
            if pending is not None or (phase and not basic_rounds):
                raise ValueError("Thread receipt outside phase boundary")
            phase += 1
        elif count == 2 and line.startswith("TEXTURE_MIPS_RESULT"):
            if phase != 1 or not rounds or pending is not None or basic_rounds:
                raise ValueError("Unexpected end of basic mip phase")
            basic_rounds = rounds
        elif line.startswith("MIP_CALLBACK"):
            if not phase or (basic_rounds and phase == 1):
                raise ValueError("Texture callback before phase thread receipt")
            if pending is not None:
                raise ValueError("Duplicate texture callback receipt")
            pending = line
        elif line.startswith(("TEXTURE_MIPS ", "FORMAT_MIPS ")):
            if count == 2 and line.startswith("FORMAT_MIPS ") != (phase == 2):
                raise ValueError("Texture result outside its thread phase")
            row = re.match(r"^\w+ \w+ bytes=([1-9][0-9]*) ", line)
            if not row or pending != f"MIP_CALLBACK caller={threads['caller']} bytes={row[1]} owned=3":
                raise ValueError(("Invalid texture callback ownership", pending, line))
            pending = None
            rounds += 1
    if not rounds or pending is not None or (count == 2 and not 0 < basic_rounds < rounds):
        raise ValueError("Missing texture result for callback ownership")
    return dict(threads, readback_callbacks=3 * rounds)


def check_cube_faces(text):
    rows = [line for line in text.splitlines() if line.startswith("CUBE_READBACK")]
    if rows != [f"CUBE_READBACK faces={faces} changed={faces - 6} bytes=340 passed=true"
                for faces in (6, 12)]:
        raise ValueError(("Cube or cube-array face isolation mismatch", rows))
    return rows


def check_all_cube_faces(text):
    plain = check_cube_faces(text)
    # Independently round 16, 8, 4, 2 and 1 texels to complete 4x4 blocks.
    blocks = 16 + 4 + 1 + 1 + 1
    expected = []
    for family in ("BC3", "BC1_RGB", "BC1_RGBA", "BC2", "BC4", "BC5", "BC6H", "BC7"):
        variants = ("UNORM", "SRGB")
        if family in ("BC4", "BC5"):
            variants = ("UNORM", "SNORM")
        elif family == "BC6H":
            variants = ("UFLOAT", "SFLOAT")
        size = blocks * (8 if family in ("BC1_RGB", "BC1_RGBA", "BC4") else 16)
        for variant in variants:
            for faces in (6, 12):
                expected.append(f"BC_CUBE {family}_{variant}_BLOCK faces={faces} changed={faces - 6} bytes={size} passed=true")
    rows = [line for line in text.splitlines() if line.startswith("BC_CUBE")]
    if rows != expected:
        raise ValueError(("Compressed cube readback mismatch", rows))
    return plain + rows


def check_window_engines(hashes, baseline=None):
    """Pin each side of the Metal comparison across the entire window run."""
    keys = {f"{phase}-{lang}" for phase in ("before", "after") for lang in ("kotlin", "csharp")}
    if (not isinstance(hashes, dict) or hashes.keys() != keys or
            any(not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{64}", v) for v in hashes.values()) or
            len(set(hashes.values())) != len(keys)):
        raise ValueError("Expected distinct control and candidate Metal ordinary and Mono binaries")
    if baseline is not None and hashes != baseline:
        raise ValueError("Metal engine binaries changed during verification")
    return hashes.copy()


def check_window_pairs(runs):
    """Require the full two-language comparison, including the original failure."""
    keys = {f"{phase}-{lang}-{method}" for phase in ("before", "after")
            for lang in ("kotlin", "csharp") for method in ("mobile", "forward_plus")}
    if runs.keys() != keys or any(r["passed"] is not True or r["exit"] != 0 for r in runs.values()):
        raise ValueError("Missing or failed Metal window run")
    for phase in ("before", "after"):
        for method in ("mobile", "forward_plus"):
            left, right = (runs[f"{phase}-{lang}-{method}"]["trace"] for lang in ("kotlin", "csharp"))
            if not isinstance(left, list) or len(left) != 106 or left != right:
                raise ValueError(f"Metal mip comparison failed for {phase} {method}")
