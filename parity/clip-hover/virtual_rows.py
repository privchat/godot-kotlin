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


def check_drag_rows(text, stock, kotlin):
    direct = list(expected_virtual_rows(stock))
    embedded = [row.replace("VIRTUAL ", "EMBEDDED ", 1) for row in direct]
    clipped = next(row for row in embedded if row.startswith("EMBEDDED clipped "))
    for mode in ("hide_window", "move_window"):
        embedded.append(clipped.replace(" clipped ", f" {mode} "))
    observed = [line for line in text.splitlines() if line.startswith(("VIRTUAL ", "EMBEDDED "))]
    if observed != direct + embedded:
        raise ValueError("Control drag traces differ", observed)
    if kotlin and not {"instance_create=42", "instance_free=42", "instances_alive=0"} <= set(text.split()):
        raise ValueError("Incomplete Control lifecycle")
