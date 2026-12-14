"""Replay stage-boundary measurements from the two Metal queue fixture."""
import re


def pixel(seed):
    word = (32 * 320 + 32) ^ seed
    for _ in range(768):
        word ^= (word << 13) & 0xffffffff
        word ^= word >> 17
        word ^= (word << 5) & 0xffffffff
    return (seed, word & 255, (word >> 8) & 255, 255)


def measure(output):
    rows = [s for s in output.splitlines() if s.startswith("METAL_STAGE ")]
    if len(rows) != 20:
        raise ValueError("Expected one sample per queue and round")
    overlaps = []
    previous = 0
    for n in range(10):
        times = []
        for q in range(2):
            i = 2 * n + q
            match = re.fullmatch(rf"METAL_STAGE round={n} queue={q} vertex=(\d+),(\d+) "
                                 r"fragment=(\d+),(\d+) pixel=(\d+),(\d+),(\d+),(\d+)", rows[i])
            if not match:
                raise ValueError(rows[i])
            sample = tuple(map(int, match.groups()))
            v0, v1, f0, f1 = sample[:4]
            if not (previous < v0 < v1 < 2**64 - 1 and previous < f0 < f1 < 2**64 - 1
                    and sample[4:] == pixel(i + 1)):
                raise ValueError(rows[i])
            times.append((v0, v1, f0, f1))
        previous = max(max(t) for t in times)
        if n < 2:
            if max(times[n]) > min(times[1 - n]):
                raise ValueError("Serial control overlapped")
            continue
        # Whichever queue ran first, intersect its fragment stage with the
        # other's vertex stage. Do not use whole command buffer durations.
        overlaps.append(max(0, *(min(a[3], b[1]) - max(a[2], b[0])
                                 for a, b in (times, times[::-1]))))
    observed = sum(t > 0 for t in overlaps)
    reports = [s for s in output.splitlines() if s.startswith("XR_STAGE_OVERLAP ")]
    if not observed or reports != [f"XR_STAGE_OVERLAP controls=2 trials=8 observed={observed}"]:
        raise ValueError("No overlap or inconsistent stage report")
    return overlaps
