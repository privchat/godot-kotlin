import json
from pathlib import Path
import sys
import tempfile
import zipfile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/lifetime-transfer"))
from verify import verify, natural_trace

with tempfile.TemporaryDirectory() as tmp:
    with zipfile.ZipFile(here / "logs.zip") as archive:
        archive.extractall(tmp)
    verify(Path(tmp), natural=True)
    for lang, expected in (("kotlin", 0), ("csharp", 7)):
        held = 0
        for path in Path(tmp).glob(lang + "-*.log"):
            if path.stem.endswith("-rebind"):
                continue
            lines = [s for s in path.read_text().splitlines() if s.startswith("NATURAL ")]
            if lang == "csharp":
                assert len({s.split(" gc=")[1] for s in lines}) == 1
            held += json.loads(lines[-1].split("last=")[1].split(" ")[0]).count(300)
        assert held == expected
    log = (Path(tmp) / "csharp-bind_meta.log").read_text()
    for broken in (log.replace("frame=30 ", "frame=31 "), log.replace("gc=1,1,1", "gc=2,1,1", 1),
                   log.replace("last=[-1]", "last=[1]", 2).replace("last=[1]", "last=[-1]", 1)):
        try:
            natural_trace(broken, "bind_meta_probe", 1, True)
        except AssertionError:
            continue
        raise RuntimeError("Corrupt trace accepted")
