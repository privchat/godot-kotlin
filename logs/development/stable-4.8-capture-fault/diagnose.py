"""Extract only fault metadata from the two original macOS reports."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

here = Path(__file__).resolve().parent
folder = here.parents[2] / "binding/build/metal-dec18/passive/roundtrip/removal/engine/bin"
exe = folder / "godot.macos.template_release.arm64"
archive = folder / "obj/core/libcore.macos.template_release.arm64.a"
member = "scu_core_io_1.gen.macos.template_release.arm64.o"
binary = exe.read_bytes()
uuid = subprocess.check_output(["dwarfdump", "--uuid", exe], text=True).split()[1]
obj = subprocess.check_output(["ar", "-p", archive, member])
symbols = subprocess.check_output(["nm", "-n", archive], text=True)
output = {}
with ZipFile(here.parent / "stable-4.8-bundle-control/logs.zip") as logs:
    for mode in ("safe", "separate"):
        run = logs.read(f"bundle-control-2/release-{mode}.log").decode()
        pid, loaded = re.search(r"dyld\[(\d+)\]: <([\w-]+)> .*?/MacOS/godot-kotlin-phase1", run).groups()
        assert loaded == uuid and run.rstrip().endswith("[exit -11]")
        reports = (Path.home() / "Library/Logs/DiagnosticReports").glob("godot-kotlin-phase1-2026-12-18-211208*.ips")
        report, = [d for f in reports if (d := json.loads(f.read_text().split("\n", 1)[1]))["pid"] == int(pid)]
        thread = report["threads"][report["faultingThread"]]
        reg = thread["threadState"]["x"]
        assert reg[11]["value"] == reg[0]["value"] == 0
        frames = []
        for frame, symbol in zip(thread["frames"], ("__ZNK5Image9get_pixelEii", "__ZNK5Image10get_pixelvERK8Vector2i")):
            assert report["usedImages"][frame["imageIndex"]]["uuid"].upper() == uuid
            pc = frame["imageOffset"]
            # Exclude the relocated branch instruction at the second return address.
            prefix = binary[pc-44:pc-4]
            assert obj.count(prefix) == 1
            addr = int(re.search(r"^(\w+) T " + symbol + "$", symbols, re.M)[1], 16)
            assert obj.index(prefix) == 1208 + addr  # __text offset via otool -l
            frames.append(dict(symbol=symbol, offset=pc, prefix_sha256=hashlib.sha256(prefix).hexdigest()))
        assert binary[frames[0]["offset"]:][:4].hex() == "6a8141b9"
        output[mode] = dict(pid=int(pid), uuid=uuid, frames=frames, x11=0, fault=report["exception"]["subtype"])
print(json.dumps(output, indent=2))
