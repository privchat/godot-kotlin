"""Run only on a dedicated graphical login with the passive watcher."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify


LAYOUT = ("shift", "shift_out", "ignore", "reenable")


# Frames are captured before restoration and before the captured release.
FRAME_GROUPS = {
    "normal.png": "base", "reject.png": "base", "ignore.png": "base", "reenable.png": "base",
    "clip.png": "clipped", "restore.png": "clipped",
    "shift.png": "shifted", "shift_out.png": "outside",
}


ROUTE_GROUPS = {
    **FRAME_GROUPS, "resize_restore.png": "base", "move_restore.png": "base",
    "third.png": "third", "late_third.png": "third",
    "roundtrip.png": "base", "late_return.png": "base",
}


READY_GROUPS = {**ROUTE_GROUPS, "restore_ready.png": "base", "reenable_ready.png": "base"}


MIRROR_GROUPS = {**READY_GROUPS, "mirror.png": "base", "mirror_out.png": "mirror_out",
                 "mirror_restore.png": "mirror_out", "mirror_restore_ready.png": "base"}


OVERLAY_GROUPS = {**MIRROR_GROUPS, "overlay.png": "stacked", "retarget.png": "stacked"}


def ready_order(order):
    frames = []
    for name in order:
        frames.append(name)
        if name in ("restore.png", "reenable.png", "mirror_restore.png"):
            frames.append(Path(name).stem + "_ready.png")
    return frames


def expected(stock, *, layout=False, transitions=False, roundtrip=False, mirror=False):
    for mode in ("normal", "clip", "restore", "reject") + (LAYOUT if layout else ()):
        cancelled = mode in ("clip", "shift_out", "ignore") and not stock
        payload = "" if cancelled or mode == "reject" else "payload@20,30->70,40"
        if mode == "shift":
            payload = "payload@20,30->60,20"
        elif mode == "shift_out" and stock:
            payload = "payload@20,30->-10,40"
        yield f"WINDOW_DROP {mode} valid=true drag=0 checks={1 if cancelled else 2} dropped={payload}"

    if mirror:
        for mode in ("mirror", "mirror_out", "mirror_restore"):
            cancelled = mode == "mirror_out" and not stock
            point = "-70,40" if mode == "mirror_out" else "30,40"
            payload = "" if cancelled else "payload@20,30->" + point
            yield f"WINDOW_DROP {mode} valid=true drag=0 checks={1 if cancelled else 2} dropped={payload}"

    if transitions:
        for mode in ("hide_window", "move_window", "overlay", "retarget"):
            stale = stock and mode != "retarget"
            # Stock retains the prior local mouse position even outside the window.
            payload = "payload@20,30->70,40"
            yield f"WINDOW_DROP {mode} valid=true drag=0 checks={2 if stale else 1} dropped={payload if stale else ''}"


    if roundtrip:
        for mode in ("resize_restore", "move_restore"):
            yield f"WINDOW_DROP {mode} valid=true drag=0 checks=2 dropped=payload@20,30->70,40"
        for outward, returned in (("third", "roundtrip"), ("late_third", "late_return")):
            yield f"WINDOW_DROP {outward} valid=true drag=0 checks=1 dropped="
            yield f"WINDOW_DROP {returned} valid=true drag=0 checks=3 dropped=payload@20,30->55,60"


def official_rows(*, mirror=False):
    # Only embedded windows may deliberately acquire focus during a drag.
    return [*expected(True, layout=True, transitions=True, roundtrip=True, mirror=mirror),
            "WINDOW_DROP focus_cancel valid=true drag=0 checks=1 dropped="]


def check_source_exit(text, *, stock, kotlin):
    expected_rows = []
    for mode in ("hide", "detach", "queue", "free"):
        for forced in (False, True):
            checks = int(not forced)
            stuck = str(stock).lower()
            payload = "" if stock else "payload@20,30->70,40"
            expected_rows.append(
                f"SOURCE_EXIT {mode} forced={str(forced).lower()} started=true retained=true "
                f"first=drag={checks} checks=0 dropped= stuck={stuck} next=drag={int(not stock)} "
                f"checks=0 dropped= destination=drag=0 checks={checks + (0 if stock else 2)} "
                f"dropped={payload} remaining={stuck}")
    expected_rows.append("SOURCE_CLEAN released=true")
    actual = [line for line in text.splitlines() if line.startswith(("SOURCE_EXIT ", "SOURCE_CLEAN "))]
    if actual != expected_rows:
        raise ValueError("Source removal or subsequent drag mismatch", actual)
    if kotlin and not {"instance_create=24", "instance_free=24", "instances_alive=0"} <= set(text.split()):
        raise ValueError("Source removal leaked a Control")


ALTERNATES = {
    "overlay": "0 dropped=", "retarget": "2 dropped=payload@20,30->35,35",
    "third": "2 dropped=payload@20,30->65,30", "roundtrip": "1 dropped=",
    "late_third": "2 dropped=payload@20,30->65,30", "late_return": "1 dropped=",
}


def check_routes(text, *, kotlin, native=True, stock=False, restored=False, mirror=False, stacked=False):
    """Check independent receiver callbacks and coordinates in delivery order."""
    coords = {
        "resize_restore": ((90, 60), (70, 40)), "move_restore": ((90, 60), (70, 40)),
        "third": ((80, 55), (65, 30)), "late_third": ((80, 55), (65, 30)),
        "roundtrip": ((75, 80), (55, 60)), "late_return": ((75, 80), (55, 60)),
    }
    wanted = []
    for row in expected(stock, layout=True, transitions=native or stacked, roundtrip=True, mirror=mirror):
        mode = row.split()[1]
        if not native and mode not in ("hide_window", "move_window"):
            wanted.append(f"MASK_CHECK {mode} damaged_refused=true")
        if restored and mode in ("restore", "reenable", "mirror_restore"):
            if not native:
                wanted.append(f"MASK_CHECK {mode}_ready damaged_refused=true")
            wanted.append(f"ROUTE_FRAME {mode}_ready point=(90, 60) local=({30 if mode == 'mirror_restore' else 70}, 40) matched=true")
        if stacked and mode in ("overlay", "retarget"):
            point, local = ((90, 60), (30, 30)) if mode == "overlay" else ((95, 65), (35, 35))
            wanted.append(f"OVERLAY_FRAME {mode} point={point} local={local} matched=true")
        if mode in coords:
            point, local = coords[mode]
            wanted.append(f"ROUTE_FRAME {mode} point={point} local={local} matched=true")
        if mode in ALTERNATES:
            wanted.append(f"ALTERNATE {mode} drag=0 checks={ALTERNATES[mode]}")
        wanted.append(row)
    wanted.append("WINDOW_DROP_RESULT passed=true released=true")
    actual = [line for line in text.splitlines() if line.startswith(
        ("WINDOW_DROP", "OVERLAY_FRAME ", "ROUTE_FRAME ", "ALTERNATE ", "MASK_CHECK ", "FOCUS_CANCEL ", "POST "))]
    if actual != wanted:
        raise ValueError("Receiver, mask or route mismatch", actual)
    if kotlin:
        count = 42 if native else (48 if restored else 46)  # Offscreen renderer also creates one script per mask.
        if mirror:
            count += 6 if native else 10
        if stacked and not native:
            count += 12
        if not {f"instance_create={count}", f"instance_free={count}", "instances_alive=0"} <= set(text.split()):
            raise ValueError("Window route script lifetime mismatch")


def check_embedded(text, *, stock, kotlin, mirror=False):
    lines = text.splitlines()
    state = str(stock).lower()
    rows = [line for line in lines if line.startswith(("WINDOW_DROP", "FOCUS_CANCEL ", "ALTERNATE ", "POST "))]
    drops = list(expected(stock, layout=True, transitions=True, roundtrip=True, mirror=mirror))
    wanted = []
    for row in drops:
        mode = row.split()[1]
        if mode in ALTERNATES:
            wanted.append(f"ALTERNATE {mode} drag=0 checks={ALTERNATES[mode]}")
        wanted.append(row)
    wanted.extend([
        f"FOCUS_CANCEL focused=true dragging={state}",
        "ALTERNATE focus_cancel drag=0 checks=0 dropped=",
        f"POST dragging={state} src=drag=1 checks=0 dropped=",
        "WINDOW_DROP focus_cancel valid=true drag=0 checks=1 dropped=",
        "WINDOW_DROP_RESULT passed=true released=true",
    ])
    if rows != wanted:
        raise ValueError("Embedded drop, focus cancellation or release mismatch", rows)
    count = 51 if mirror else 45
    if kotlin and not {f"instance_create={count}", f"instance_free={count}", "instances_alive=0"} <= set(text.split()):
        raise ValueError("Embedded Control lifetime mismatch")


def check_native(text, folder, *, kotlin):
    from receiver_pixels import check_folder
    check_routes(text, kotlin=kotlin, restored=True, mirror=True, stacked=True)
    check_folder(folder, OVERLAY_GROUPS)


if __name__ == "__main__":
    headless = sys.argv[1:2] == ["--official-only"]
    if headless:
        del sys.argv[1]
    elif os.environ.get("GODOT_KOTLIN_DEDICATED_DESKTOP") != "1":
        raise SystemExit("Dedicated graphical session required. No engine launched.")
    raise SystemExit(qualify(
        Path(__file__).with_name("window_drag.gd"), control="Window drop",
        kotlin_fixture="control_virtuals.kt", csharp_fixture="ControlVirtuals.cs",
        managed_helpers=("KFormat.cs",), compare_threads=True, marker="WINDOW_DROP",
        before=(), after=list(expected(False, layout=True, transitions=True, roundtrip=True, mirror=True)), screenshots=set(OVERLAY_GROUPS), frame_groups=OVERLAY_GROUPS,
        official_stale=True, official_args=("--mirror",), official_traces=official_rows(mirror=True),
        official_only=headless, official_check=lambda text, **kw: check_embedded(text, mirror=True, **kw),
        native_check=check_native,
    ))
