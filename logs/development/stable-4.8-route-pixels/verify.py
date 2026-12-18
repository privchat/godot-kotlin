from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/clip-hover"))
from window_pair import check_embedded
from mask import verify

if not __debug__:
    raise RuntimeError("Assertions required")
with TemporaryDirectory() as tmp, ZipFile(here / "logs.zip") as archive:
    archive.extractall(tmp)
    root = Path(tmp)
    assert verify(root / "metal", "metal", routes=True) == verify(root / "vulkan", "vulkan", routes=True)
    for language in ("kotlin", "csharp"):
        for build in ("stock", "patched"):
            for mode in ("safe", "separate"):
                log = (root / "routes" / f"{language}-{build}-{mode}-virtual.log").read_text()
                assert "6b1d9928d" in log and log.strip().endswith("exit=0")
                assert "ERROR:" not in log and "leaked" not in log
                check_embedded(log, stock=build == "stock", kotlin=language == "kotlin")
    for backend in ("metal", "vulkan"):
        log = root / backend / "kotlin-safe/engine.log"
        original = log.read_text()
        for old, new in (("local=(65, 30)", "local=(65, 31)"), ("hex_sha256=", "hex_sha256=0"),
                         ("instance_free=46", "instance_free=45")):
            log.write_text(original.replace(old, new, 1))
            try:
                verify(root / backend, backend, routes=True)
            except AssertionError:
                continue
            raise AssertionError(old)
        log.write_text(original)
print("152 embedded events verified, six altered transcripts rejected")
