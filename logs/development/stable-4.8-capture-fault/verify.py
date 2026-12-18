from pathlib import Path
import json
import sys
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from bundle_control import verify_control

fault = json.loads((here / "fault.json").read_text())
prior = here.parent / "stable-4.8-bundle-control"
assert fault["safe"]["frames"] == fault["separate"]["frames"]
assert "ldr\tw10, [x11, #0x180]" in (here / "instruction.log").read_text()
with ZipFile(here / "logs.zip") as z, ZipFile(prior / "logs.zip") as old:
    products = json.loads(z.read("products.json"))
    for mode, record in fault.items():
        failed = old.read(f"bundle-control-2/release-{mode}.log").decode()
        assert f'dyld[{record["pid"]}]: <{record["uuid"]}>' in failed and "[exit -11]" in failed
        assert record["x11"] == 0 and int(record["fault"].split()[-1], 16) == 384
        assert products["release"]["engine_uuid"] == record["uuid"]
        for variant in ("debug", "release"):
            entry = products[variant]
            manifest = "macos-export.json" if variant == "debug" else "macos-release-export.json"
            assert entry["library_uuid"] == json.loads((prior / manifest).read_text())["product_dylib_uuid"]
            text = z.read(f"{variant}-{mode}.log").decode()
            verify_control(text, mode, entry, capture=True)
            for damaged in (text.replace("INPUT_CAPTURE null=true", ""), text + "\nERROR: unexpected\n[exit 1]\n",
                            text.replace("[exit 1]", "[exit -11]"), text.replace("instance_free=19", "instance_free=17")):
                try:
                    verify_control(damaged, mode, entry, capture=True)
                except ValueError:
                    continue
                raise AssertionError("Invalid capture accepted")
            print(variant, mode, "null capture handled, 19 released, 4 invalid cases refused")
