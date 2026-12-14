"""Exercise the Swift launch gate without running the target or opening windows."""
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile

watch, legacy, guarded = map(Path, sys.argv[1:])
key = "GODOT_KOTLIN_PASSIVE_WINDOW"


def check(name, target, expected, flags=(), enabled=True):
    env = dict(os.environ, GODOT_KOTLIN_PREFLIGHT_ONLY="1")
    env[key] = "1" if enabled else "0"
    result = subprocess.run([watch, "5", target, *flags, "--args", "--headless", "--version"],
                            env=env, capture_output=True, text=True, timeout=15)
    print(name, result.returncode, result.stdout.strip())
    assert result.returncode == expected and "child_started=false" in result.stdout


check("legacy", legacy, 78)
check("disabled", guarded, 78, enabled=False)
check("direct", guarded, 0)
with tempfile.TemporaryDirectory() as tmp:
    app = Path(tmp) / "Test.app"
    binary = app / "Contents/MacOS/Test"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(guarded.read_bytes())
    binary.chmod(0o755)
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": "Test", "CFBundlePackageType": "APPL"}))
    flags = ("--env", key + "=1")
    check("missing", app, 78)
    check("duplicate", app, 78, flags + ("--env", key + "=0"))
    check("bundle", app, 0, flags)
