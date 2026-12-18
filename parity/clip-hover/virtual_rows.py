"""Contract for Control virtual paths across one viewport and two embedded windows. Coordinates truncate to integers."""


def expected_virtual_rows(stock):
    for mode in ("normal", "clipped", "restore", "refuse", "replace", "move"):
        stale = mode in ("clipped", "replace")
        move = mode == "move"
        checks = 1 if move or (stale and not stock) else 2
        payload = "payload@20,30->75,14" if checks == 2 and mode != "refuse" else ""
        other = "payload@20,30->40,50" if move else ""
        yield (f"VIRTUAL {mode} ready=true settled=true src=drag=1 checks=0 dropped= "
               f"dst=drag=0 checks={checks} dropped={payload} "
               f"other=drag=0 checks={2 if move else 0} dropped={other}")


def layout_row(scope, mode, stock):
    stale = mode in ("ignore", "ignore_now", "shift_out", "shrink_window")
    accepted = stock or not stale
    # Inverse of host rotation at the stationary pointer, then receiver scaling.
    point = {"shift": "55,24", "shift_window": "55,24", "scale": "37,29",
             "shift_out": "-4,14"}.get(mode, "75,14")
    payload = "payload@20,30->" + point if accepted else ""
    return (f"{scope} {mode} ready=true settled=true src=drag=1 checks=0 dropped= "
            f"dst=drag=0 checks={2 if accepted else 1} dropped={payload} "
            "other=drag=0 checks=0 dropped=")


def check_drag_rows(text, stock, kotlin, *, layout=False):
    direct = list(expected_virtual_rows(stock))
    embedded = [row.replace("VIRTUAL ", "EMBEDDED ", 1) for row in direct]
    clipped = next(row for row in embedded if row.startswith("EMBEDDED clipped "))
    for mode in ("hide_window", "move_window"):
        embedded.append(clipped.replace(" clipped ", f" {mode} "))
    if layout:
        for mode in ("shift", "ignore", "scale", "ignore_now", "reenable", "shrink", "shift_out"):
            direct.append(layout_row("VIRTUAL", mode, stock))
            embedded.insert(len(direct) - 1, layout_row("EMBEDDED", mode, stock))
        for mode in ("shift_window", "shrink_window"):
            embedded.append(layout_row("EMBEDDED", mode, stock))
    observed = [line for line in text.splitlines() if line.startswith(("VIRTUAL ", "EMBEDDED "))]
    if observed != direct + embedded:
        raise ValueError("Control drag traces differ", observed)
    count = 3 * len(observed)
    if kotlin and not {f"instance_create={count}", f"instance_free={count}", "instances_alive=0"} <= set(text.split()):
        raise ValueError("Incomplete Control lifecycle")
