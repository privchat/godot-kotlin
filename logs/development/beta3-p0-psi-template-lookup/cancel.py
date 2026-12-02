from pathlib import Path
import os
import signal
import subprocess
import sys
import time

root = Path(sys.argv[1])
scratch = root / "cancel"
scratch.mkdir()
java = scratch / "jdk/bin/java"
java.parent.mkdir(parents=True)
marker = scratch / "psi.pid"
java.write_text(
    "#!/usr/bin/env python3\n"
    "import os, pathlib, sys, time\n"
    "assert 'godot.completion.SourceLookupShape' in sys.argv\n"
    f"pathlib.Path({str(marker)!r}).write_text(str(os.getpid()))\n"
    "time.sleep(28)\n",
)
java.chmod(0o700)
project = root / "direct-project"
source = scratch / "buffer.kt"
response = scratch / "answer"
text = 'import proof.arguments.*\nval query = "😃 $templateLabel"\n'
source.write_text(text)
start = len(text.split("templateLabel")[0].encode("utf-16-le")) // 2
host = root / "repo/binding/compiler-tools/editor-completion/host.py"
env = dict(os.environ, JAVA_HOME=str(java.parents[1]), GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(root / "psi-build"))
args = [host, source, response, project, f"--lookup={start}:{start + len('templateLabel')}", "res://scripts/debug_store.kt"]
process = subprocess.Popen(args, env=env)
child = None
try:
    deadline = time.monotonic() + 5
    while not marker.is_file() and process.poll() is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert marker.is_file() and process.poll() is None, "shape process did not start"
    child = int(marker.read_text())
    source.unlink()
    started = time.monotonic()
    assert process.wait(timeout=2) == 0
    elapsed_ms = round((time.monotonic() - started) * 1000)
    try:
        os.kill(child, 0)
    except ProcessLookupError:
        child = None
    assert child is None and not response.exists(), "stale shape process or response survived"
    print(f"PSI_CANCEL child_started=true child_reaped=true response_absent=true elapsed_ms={elapsed_ms}")
finally:
    if process.poll() is None:
        process.kill()
        process.wait()
    if child is not None:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass
