#!/usr/bin/env python3
import json
import os
from pathlib import Path
import runpy
import sys
import time

start = time.monotonic()
events = {}
host = Path(os.environ["SETTER_TRACE_CANDIDATE"])
if sys.argv[1] != "--verify-inputs":
    source = Path(sys.argv[1]).read_text()
    args = next((arg[9:] for arg in sys.argv if arg.startswith("--lookup=")), "")
    if args:
        begin, end = map(int, args.split(":"))
        events["symbol"] = source[begin:end]
module = runpy.run_path(str(host))
scope = module["main"].__globals__
def log(phase):
    events['phase'] = phase
    events["mode"] = sys.argv[1].split("/")[-1]
    events["elapsed"] = round(time.monotonic() - start, 3)
    response = Path(sys.argv[2])
    if events["mode"] != "--verify-inputs" and response.is_file():
        lines = response.read_text().splitlines()
        events["answer"] = [line for line in lines if line.startswith(("LOOKUP", "4 ", "LIBRARY"))]
    with Path(os.environ["SETTER_TRACE_OUT"]).open("a") as out:
        out.write(json.dumps(events) + "\n")
for key in ("project_sources", "run_cancellable", "binary_source", "load_attachments", "verify_navigation", "verify_delivery_stamps"):
    def wrap(name, function):
        def call(*args, **kwargs):
            stage = time.monotonic()
            result = function(*args, **kwargs)
            data = {"elapsed": round(time.monotonic() - stage, 3)}
            if name == "project_sources":
                data.update(count=len(result[0]), index_complete=result[1], jump_proven=result[2])
            if name == "run_cancellable":
                code, stdout = result
                data.update(exit=code, records=[line for line in stdout.splitlines()
                            if line.startswith(("GODOT_K2_BINARY", "GODOT_K2_MEMBER"))])
            if name == "binary_source":
                data["verified"] = bool(result)
            events.setdefault(name, []).append(data)
            return result
        return call
    scope[key] = wrap(key, scope[key])
try:
    module["main"]()
    delay = float(os.environ.get("SETTER_TRACE_HOLD_POSTFIX", "0"))
    if delay and events.get("symbol") == "p5257UpdateAlias" and Path(sys.argv[2]).is_file():
        log("verified-before-hold")
        time.sleep(max(0.0, delay - (time.monotonic() - start)))
finally:
    log("completion")
