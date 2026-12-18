"""Contract for the six real Control virtual paths. Coordinates truncate to integers."""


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
