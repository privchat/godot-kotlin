"""Exercise watcher decisions only. No GUI child or LaunchServices call is permitted."""
import hashlib
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile

KEY = "GODOT_KOTLIN_PASSIVE_WINDOW"
MARKERS = ("GODOT_KOTLIN_PASSIVE_STARTUP_V1 accessory inactive", "GODOT_KOTLIN_PASSIVE_PRESENT_V2 refused",
           "GODOT_KOTLIN_PASSIVE_ALERT_V2", "GODOT_KOTLIN_PASSIVE_KEY_V2 refused")


def main(watcher, folder):
    def check(label, path, enabled, expected, *args):
        result = subprocess.run([watcher, "2", path, *args],
                                env=dict(os.environ, GODOT_KOTLIN_PREFLIGHT_ONLY="1", **{KEY: str(enabled)}),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
        print(label, result.returncode, result.stdout.strip() or "no-output")
        message = "PASSIVE_REFUSED startup_guard_missing_or_disabled" if expected else "PASSIVE_PREFLIGHT"
        expected_output = "" if expected == 64 else message + " child_started=false"
        if result.returncode != expected or result.stdout.strip() != expected_output:
            raise ValueError(label)

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        fake = root / "incomplete"
        for i, marker in enumerate(MARKERS):
            fake.write_text("\n".join(m for m in MARKERS if m != marker))
            check(f"missing-marker-{i}", fake, 1, 78, "--headless")
        for suffix in ("editor.arm64", "editor.arm64.mono", "template_debug.arm64", "template_release.arm64"):
            path = (folder / ("godot.macos." + suffix)).resolve(strict=True)
            print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
            check("disabled", path, 0, 78, "--headless")
            check("direct", path, 1, 0, "--headless")
            app = root / (suffix + ".app")
            content = app / "Contents"
            (content / "MacOS").mkdir(parents=True)
            (content / "MacOS/Godot").symlink_to(path)
            (content / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": "Godot",
                                                                "CFBundlePackageType": "APPL"}))
            pair = ("--env", KEY + "=1")
            for label, options, expected in (("missing", (), 78), ("duplicate", pair * 2, 78),
                                             ("disabled-bundle", ("--env", KEY + "=0"), 78),
                                             ("receipt-override", pair + ("--env", "GODOT_KOTLIN_LAUNCH_RECEIPT=/tmp/invalid"), 64),
                                             ("bundle", pair, 0)):
                check(label, app, 1, expected, *options, "--args", "--headless")


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
