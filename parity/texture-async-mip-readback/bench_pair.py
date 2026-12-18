"""Time end-to-end Kotlin Metal transfers in an isolated headless editor project."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from run import stage, sha256


def bench(engine, library, log):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        project = stage(root, root)["kotlin"]
        # The editor selects the debug slot even for a release-built binding.
        slot = project / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
        slot.unlink()
        shutil.copy2(library, slot)
        probe = Path(__file__).with_name("tail_pair.gd").read_text()
        (project / "probe.gd").write_text(probe)
        start = time.monotonic()
        run = subprocess.run([engine, "--headless", "--path", project, "--render-thread", "safe",
                              "--script", "res://probe.gd", "--", "--pairs-only"], env=dict(os.environ, GODOT_KOTLIN_HEADLESS_METAL="1"),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=720)
        elapsed = time.monotonic() - start
        log.write_text(run.stdout + f"exit={run.returncode} seconds={elapsed:.3f} engine={sha256(engine)} library={sha256(library)}\n")
        run.check_returncode()
        from tail_pair import verify
        verify(run.stdout, True)
        print(log.name, elapsed)


if __name__ == "__main__":
    bench(*(Path(arg).resolve() for arg in sys.argv[1:]))
