#!/usr/bin/env python3
"""Install the exported Android products on an arm64 emulator and keep the device-side ledger.

This is B6e's counterpart to `ios_simulator.py`, and it shares that file's rule: nothing here runs the binding
from the source project. Each scene gets its own signed APK whose packed command line names it, that APK is
installed as `io.godotkotlin.preview`, and the verdict is read back from the device — logcat for the engine's own
lines and `/data/user/0/io.godotkotlin.preview/files/probe-result.json` for the seven-cell cleanup ledger.

What the Android runtime adds on top of the macOS/iOS shape, all of it measured on this machine:

* The scene name has no channel except the APK. `GodotActivity.kt:120-146` drops the `command_line_params` intent
  extra for an exported (sanitized) activity, so `am start --es …` cannot reach an installed product; the exporter's
  `command_line/extra_args` → `assets/_cl_` → `++` user-args path is the only way in. That is why one APK is built
  per scene instead of one APK launched thirteen ways.
* Logcat carries the engine with two tags: `godot` for the engine's own prints and `Godot` for the Java lifecycle.
  Both print at priority `E` even for `WARNING:` text, so the level letter is stripped and the message decides. A
  third tag carries the binding's own diagnostics — Kotlin/Native names its console tag after the printing thread,
  `Konan_main` — and `logcat()` fails, naming the tag, if any `[godot-kotlin]` line in an unfiltered read of the
  same buffer is missing from the filtered capture.
* The engine's `user://` is `/data/user/0/<package>/files/`, readable through `adb root`; the emulator image here is
  a `google_apis` build, where adbd will take root, so no `run-as` (which the *release* product would refuse, being
  non-debuggable) is needed.
* Installing a differently-signed APK over the same package fails with `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, so the
  variant transition is an uninstall — which also wipes `files/`, exactly when a stale ledger is most dangerous.
* A negative product is not a crash. Measured: `ERROR: Can't open dynamic library: addons/godot-kotlin/bin/debug/
  libNOT_BUILT_kotlin_binding.so. Error: dlopen failed: file offset … >= file size: 0 >= 0`, then the extension
  refuses to load, `kt` never registers, and the app sits there printing. The debug driver then never reaches
  `_ready`; the release one runs it and fails every check. The proof is the absence of any passing line and of
  every result file, not a nonzero exit — `am start` succeeds for both.
* A frame is only evidence if the predicate can refuse one. The acceptance pass asserts the captured framebuffer's
  focused window names the product's own Activity, and then takes one more frame right after `am force-stop`: the
  same `screencap`/`dumpsys` pair must return a window that does *not* name it (measured: the launcher's). Without
  that control the claim would be unfalsifiable — and it was, briefly: the focus check first sat behind
  `if tapped`, and the passing runs are exactly the ones where no immersive confirmation appears.
"""
import argparse
import json
import re
import struct
import subprocess
import time
from pathlib import Path

import dev

ADB = dev.ANDROID_SDK_REAL / "platform-tools/adb"
FILES = f"/data/user/0/{dev.ANDROID_PACKAGE}/files"
PROBE_RESULT = f"{FILES}/probe-result.json"
SIM_RESULT = f"{FILES}/simulator-result.json"
LOGCAT_LINE = re.compile(r"^\d\d-\d\d \d\d:\d\d:\d\d\.\d+\s+(\d+)\s+\d+\s+[VDIWEAF]\s+\S+\s*:\s?")
# The same shape with the tag captured, for the lines the tag filter must not have dropped: group(1) is the tag,
# group(2) the message from `[godot-kotlin]` onward, which is the part the filtered capture would have to carry.
KONAN_LINE = re.compile(r"^\d\d-\d\d \d\d:\d\d:\d\d\.\d+\s+\d+\s+\d+\s+[VDIWEAF]\s+(\S+)\s*:\s?(.*\[godot-kotlin\].*)$")
# Measured on the 2026-11-04 acceptance run: the two lines `PackedScene.pack()` of a node whose children belong to
# another owner prints wherever it runs, and nothing else in an Android acceptance pass errors.
ACCEPTANCE_ERROR_LINES = [r'ERROR: Condition "!is_ancestor_of\(p_node\)" is true\. Returning: false']
# What a product without its extension may never print, measured on both templates. `SIMULATOR_FAIL` is deliberately
# absent from this list: the release broken product prints eight of those on its way down, and that is a failure
# report, not a verdict. The claim is that no *passing* line and no result file can appear.
NEGATIVE_MARKERS = ("PROBE_REQUEST", "PROBE_CLEANUP", "SIMULATOR_RESULT", "failures=0")


def adb_run(serial, *arguments, name=None, timeout=180):
    command = [str(ADB), "-s", serial, *(str(argument) for argument in arguments)]
    if name is not None:
        return dev.execute(command, name, timeout=timeout)
    return subprocess.run(command, text=True, capture_output=True, timeout=timeout)


def attach(requested_serial):
    """Pick the one device this run may touch, root the shell and wait until Android is up."""
    report = subprocess.run([str(ADB), "devices"], text=True, capture_output=True, timeout=60).stdout
    listed = [line.split() for line in report.splitlines()[1:] if line.split()]
    live = [fields[0] for fields in listed if fields[1] == "device"]
    offline = [fields[0] for fields in listed]
    if requested_serial:
        if requested_serial not in offline:
            raise RuntimeError(f"{requested_serial} is not attached; `adb devices` says: {offline}")
        serial = requested_serial
    elif len(offline) == 1:
        serial = offline[0]
    else:
        raise RuntimeError(f"expected one attached device, found {offline} (live: {live}); pass --serial")
    # The daemon restarts when `adb root` takes effect, and every command in between reports "device offline".
    adb_run(serial, "wait-for-device", name="android-wait-for-device", timeout=300)
    booted = ""
    for _ in range(300):
        booted = adb_run(serial, "shell", "getprop", "sys.boot_completed").stdout.strip()
        if booted == "1":
            break
        time.sleep(0.5)
    if booted != "1":
        raise RuntimeError(f"{serial} never reported sys.boot_completed=1; "
                           "see logs/development/android-wait-for-device.log")
    adb_run(serial, "root")
    adb_run(serial, "wait-for-device", name="android-wait-for-root", timeout=300)
    uid = adb_run(serial, "shell", "id -u").stdout.strip()
    if uid != "0":
        raise RuntimeError(f"`adb root` left the shell at uid {uid}: on an image that refuses root, "
                           f"{PROBE_RESULT} is not readable and this ledger cannot be kept from the device")
    print(f"android device: {serial} booted, adbd rooted (uid 0)")
    return serial


def install(serial, apk, name):
    """`install -r`, falling back to an uninstall when the signing key changed."""
    result = adb_run(serial, "install", "-r", str(apk))
    output = result.stdout + result.stderr
    if result.returncode == 0:
        return False
    if "INSTALL_FAILED_UPDATE_INCOMPATIBLE" not in output and "signatures do not match" not in output:
        raise RuntimeError(f"{name}: install failed: {output.strip()}")
    # A differently-signed product cannot replace this one, and the only way to put the new key on the device is to
    # take the old package — and with it `files/`, which is what makes the stale-ledger risk disappear by itself.
    adb_run(serial, "uninstall", dev.ANDROID_PACKAGE, name=name + "-uninstall-for-new-key")
    dev.execute([str(ADB), "-s", serial, "install", str(apk)], name + "-install")
    return True


def logcat(serial, name):
    """The engine tags plus the binding's own console tag and the crash channels, logcat's column prefix stripped.

    The level letter is dropped with the timestamp/pid columns because Android prints a `WARNING:` from the engine
    at `E` — keeping it would put a false severity in front of the text `dev.validate_scene_output` matches. The
    unstripped dump is archived beside the readable one, so a claim about a line's shape can always be checked
    against what `adb logcat` really printed.

    `Konan_main` is not the engine's. The binding prints through Kotlin's `println`
    (binding/src/nativeMain/kotlin/godot/binding/Marshalling.kt:269), which Kotlin/Native routes to Android's
    console under a tag named after the printing thread, so without it the capture holds no `[godot-kotlin]` line
    at all — measured across all 96 device captures archived before this was added, every one of them zero, while
    the same buffer read without `-s` carried the line. `debugger_probe` is the first probe in `dev.PROBES` whose
    assertions read one, and it failed on `0 throw diagnostics` against a run whose own `DEBUGGER_F state=` cell
    carried the same text; see logs/qoder-parity/p0-8-android-logcat-dropped-kotlin-diagnostics.log.
    """
    # Unfiltered first. It is the reference the tag list below is checked against, and reading it before the
    # filtered dump means the filtered one can only be a superset in time — so a `[godot-kotlin]` line present here
    # and absent there is a tag the filter does not name, not a line that arrived in between.
    everything = subprocess.run([str(ADB), "-s", serial, "logcat", "-d", "-v", "threadtime"],
                                capture_output=True, text=True, timeout=180).stdout
    raw = dev.execute([str(ADB), "-s", serial, "logcat", "-d", "-v", "threadtime", "-s",
                       "godot:V", "Godot:V", "Konan_main:V", "AndroidRuntime:E", "DEBUG:V", "tombstoned:V"],
                      name + "-logcat", timeout=120)
    events = []
    for line in raw.splitlines():
        match = LOGCAT_LINE.match(line)
        if match:
            events.append((int(match.group(1)), line[match.end():]))
        elif not line.startswith("---------"):
            events.append((0, line))
    output = "\n".join(text for _, text in events) + "\n"
    dropped = dropped_kotlin_tags(everything, output)
    if dropped:
        raise RuntimeError(f"{name}: the logcat filter dropped [godot-kotlin] line(s) carried by tag(s) {dropped} — "
                           f"`logcat -s` matches tags exactly and Kotlin/Native names its console tag after the "
                           f"printing thread, so name that tag too rather than let the binding's own diagnostics "
                           f"disappear from the capture")
    write_log(name, output)
    return output, events


def dropped_kotlin_tags(everything, output):
    """The logcat tags carrying a `[godot-kotlin]` line the filtered capture does not have, sorted."""
    dropped = set()
    for line in everything.splitlines():
        match = KONAN_LINE.match(line)
        if match and match.group(2) not in output:
            dropped.add(match.group(1))
    return sorted(dropped)


def pids_of(events, *needles):
    return {pid for pid, text in events if any(needle in text for needle in needles)}


def check_crash(output, name):
    if re.search(r"FATAL EXCEPTION|AndroidRuntime|>>> .* <<<|Fatal signal|tombstone", output):
        raise RuntimeError(f"{name}: the product crashed on device; see logs/development/{name}.log")


def write_log(name, output):
    path = dev.LOGS / (name + ".log")
    path.write_text(output)
    return path


def wait_for_file(serial, path, name, timeout=180):
    """Poll the device for a ledger file; a product that never writes one has not passed, whatever its log claims."""
    for _ in range(int(timeout / 0.5)):
        result = adb_run(serial, "shell", "cat", path)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
        time.sleep(0.5)
    raise RuntimeError(f"{name}: {path} never appeared on the device within {timeout}s")


def prepare(release, with_probes):
    """Export what the device needs for one variant, and return the paths it installs.

    The variant product export is the full one — it re-runs the negative pass and writes the product summary — so
    the broken APK `negative()` installs is this build's, not one left over from an earlier run.

    The build is part of preparing, exactly as `ios_simulator.build()` does it, because nothing downstream can tell
    a product that packs this build's library from one that packs an older one. An Android `.so` has no build-id, so
    the product is pinned by sha256 alone — and `export_android`'s compare of that sha256 against
    `deployment-android.json` cannot catch staleness either, since a library and a record left over from the same
    earlier build agree perfectly. Measured rather than argued: on 2026-11-05 this ran against a library linked
    before P0-1 and the device answered `SCRIPT ERROR: Invalid call. Nonexistent function 'slot_read (via call)'`,
    6005 kfun symbols against the current 6656 (logs/qoder-parity/p0-5-android-stale-library.log).
    """
    tag = "android-release" if release else "android"
    root = dev.BINDING / f"build/{'android-release' if release else 'android'}"
    dev.build()
    dev.build_android()
    dev.export_android(release=release)
    gui = root / "gui/KotlinPreview.apk"
    gui.parent.mkdir(parents=True, exist_ok=True)
    dev.export_android(release=release, apk=gui, summary_name=tag + "-gui-export.json", negative=False,
                       acceptance_exit=False)
    paths = {"product": dev.ANDROID_RELEASE_APK if release else dev.ANDROID_APK, "gui": gui,
             "broken": dev.android_broken_apk(release), "probes": {}}
    if with_probes:
        probes = root / "probes"
        probes.mkdir(parents=True, exist_ok=True)
        for scene in dev.PROBES:
            apk = probes / f"{scene}.apk"
            dev.export_android(release=release, probe=scene, apk=apk, negative=False)
            paths["probes"][scene] = apk
    return paths


def run_scene(serial, apk, scene, marker, name, release):
    """One scene, one product: install, launch, read the device's own answer, tear the process down."""
    adb_run(serial, "shell", "am", "force-stop", dev.ANDROID_PACKAGE)
    reinstalled = install(serial, apk, name + "-install")
    adb_run(serial, "shell", "rm", "-f", PROBE_RESULT, SIM_RESULT)
    adb_run(serial, "logcat", "-c")
    started = time.monotonic()
    dev.execute([str(ADB), "-s", serial, "shell", "am", "start", "-n", dev.ANDROID_ACTIVITY], name + "-launch")
    try:
        raw = wait_for_file(serial, PROBE_RESULT, name)
        result = json.loads(raw)
    finally:
        adb_run(serial, "shell", "am", "force-stop", dev.ANDROID_PACKAGE)
        # Read even when the wait above raised. `scenes()` reports the engine-error-line count of the failure out of
        # logs/development/<name>.log, so a run that never reached this line would be described by whatever the
        # previous run of the same scene left there — which on 2026-11-05 reported "1 engine error line" for a
        # product that had printed four, from a file dated the day before.
        output, events = logcat(serial, name)
    seconds = round(time.monotonic() - started, 2)
    if f"PROBE_REQUEST channel=argv scene={scene}" not in output:
        raise RuntimeError(f"{name}: the product never read its scene name from the packed command line; "
                           f"see logs/development/{name}.log")
    check_crash(output, name)
    # The macOS release-template counts are what the Android release product is *expected* to print, because both
    # are non-DEBUG engines; a difference is reported with the Android number, never absorbed by relaxing the check.
    dev.validate_scene_output(scene, name, output, expected=marker,
                              error_lines=dev.RELEASE_ERROR_LINES[scene] if release else None)
    if f"PROBE_CLEANUP scene={scene} failures=0" not in output:
        raise RuntimeError(f"{name}: no cleanup confirmation, so the seven cells were never read")
    expected = {"scene": scene, "failures": 0, "platform": "Android", "arm64": True,
                "callables_balanced": True, "cleanup": {key: 0 for key in dev.CLEANUP_CELLS}}
    if result != expected:
        raise RuntimeError(f"{name}: expected {expected}, got {result}")
    # One process per scene: a marker from the previous product would satisfy the text checks above on its own.
    owners = pids_of(events, f"PROBE_REQUEST channel=argv scene={scene}", marker, f"PROBE_CLEANUP scene={scene}")
    if len(owners) != 1 or 0 in owners:
        raise RuntimeError(f"{name}: the ledger lines come from {sorted(owners)}, expected one app process")
    print(f"{name}: passed on device ({seconds}s, pid {sorted(owners)[0]}"
          f"{', after an uninstall for the new signing key' if reinstalled else ''})")
    return {"scene": scene, "variant": "release" if release else "debug", "seconds": seconds,
            "pid": sorted(owners)[0], "apk": str(apk.relative_to(dev.ROOT)), "apk_sha256": dev.digest(apk),
            "engine_error_lines": len(dev.engine_diagnostic_lines(output)),
            "expected_error_lines": dev.RELEASE_ERROR_LINES[scene] if release else None,
            "reinstalled_for_new_key": reinstalled, "result": result, "log": f"logs/development/{name}.log"}


def scenes(serial, release, apks):
    """Every scene in `dev.PROBES` on the device for one variant, with the error-line counts kept as measured."""
    tag = "android-release" if release else "android"
    rows = []
    for scene, marker in dev.PROBES.items():
        name = f"{tag}-device-{scene}"
        try:
            rows.append(run_scene(serial, apks["probes"][scene], scene, marker, name, release))
        except RuntimeError as failure:
            log = dev.LOGS / (name + ".log")
            printed = len(dev.engine_diagnostic_lines(log.read_text())) if log.exists() else -1
            # The count travels *beside* the failure, not as its explanation: the advice about recording a variant
            # difference applies only when the compare itself is what failed, and reading it as the cause of, say, a
            # missing result file sends the reader after the wrong thing.
            advice = (" If that is the template's own count rather than a fault, record it in an "
                      "ANDROID_RELEASE_ERROR_LINES table in dev.py and say why; do not widen a whitelist or drop "
                      "the count.") if "engine error line" in str(failure) else ""
            raise RuntimeError(f"{failure} — this run's own capture (logs/development/{name}.log) shows the Android "
                               f"{'release' if release else 'debug'} product printed {printed} engine error "
                               f"line(s).{advice}")
    return {"scenes": rows,
            "engine_error_lines": {row["scene"]: row["engine_error_lines"] for row in rows}}


def png_size(path):
    """The `(width, height)` an IHDR declares, so a frame is checked as an image rather than as a byte count."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise RuntimeError(f"{path} is not a PNG (starts {data[:16]!r})")
    return struct.unpack(">II", data[16:24])


def focused_window(serial):
    """`mCurrentFocus` verbatim: the token after the window hash is the component that owns the frame."""
    focus = adb_run(serial, "shell", "dumpsys", "window").stdout
    held = re.search(r"mCurrentFocus=(.+)", focus)
    return held.group(1).strip() if held else "unreported"


def dismiss_immersive_confirmation(serial, name):
    """Tap the system's first-run immersive-mode dialog away, if it is the window holding focus.

    The preset asks for `screen/immersive_mode=true`, and the emulator answers that with a "Viewing full screen /
    Got it" confirmation over the app's own surface. It is a system window, not a product defect, so the frame is
    taken twice: once as the product presents itself, once with that confirmation tapped out of the way.
    """
    dev.execute([str(ADB), "-s", serial, "shell", "uiautomator", "dump", "/sdcard/window_dump.xml"],
                name + "-uiautomator-dump", timeout=120)
    xml = dev.execute([str(ADB), "-s", serial, "shell", "cat", "/sdcard/window_dump.xml"],
                      name + "-uiautomator-read", timeout=60)
    node = re.search(r'text="Got it"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml)
    if node is None:
        return False
    adb_run(serial, "shell", "input", "tap", (int(node.group(1)) + int(node.group(3))) // 2,
            (int(node.group(2)) + int(node.group(4))) // 2)
    time.sleep(1.5)  # The confirmation animates out; a screenshot taken during it still shows the dialog.
    return True


def screenshot(serial, name):
    """One frame as the device sees it: a real framebuffer of the running product, archived and measured."""
    png = dev.LOGS / (name + ".png")
    png.write_bytes(subprocess.run([str(ADB), "-s", serial, "exec-out", "screencap", "-p"],
                                   capture_output=True, timeout=120).stdout)
    width, height = png_size(png)
    if width * height < 1_000_000:
        raise RuntimeError(f"{name}: screencap returned a {width}x{height} frame at {png.stat().st_size} B, "
                           "which is not this device's framebuffer")
    return {"screenshot": str(png.relative_to(dev.ROOT)), "screenshot_bytes": png.stat().st_size,
            "screenshot_pixels": f"{width}x{height}", "window_focus": focused_window(serial)}


def acceptance(serial, apk, name, *, screenshot_pass=False):
    """The main scene as the product runs it: the game preview, its verdict file, and the frame it leaves behind."""
    adb_run(serial, "shell", "am", "force-stop", dev.ANDROID_PACKAGE)
    reinstalled = install(serial, apk, name + "-install")
    adb_run(serial, "shell", "rm", "-f", PROBE_RESULT, SIM_RESULT)
    adb_run(serial, "logcat", "-c")
    dev.execute([str(ADB), "-s", serial, "shell", "am", "start", "-n", dev.ANDROID_ACTIVITY], name + "-launch")
    raw = wait_for_file(serial, SIM_RESULT, name)
    result = json.loads(raw)
    time.sleep(1)  # The result file is written before the verdict line reaches logcat's buffer reader.
    output, _ = logcat(serial, name)
    if "SIMULATOR_RESULT failures=0" not in output or "SIMULATOR_FAIL" in output:
        raise RuntimeError(f"{name}: the game preview does not pass inside the product; "
                           f"see logs/development/{name}.log")
    check_crash(output, name)
    errors = dev.engine_diagnostic_lines(output)
    for line in errors:
        if not any(re.search(pattern, line) for pattern in ACCEPTANCE_ERROR_LINES):
            raise RuntimeError(f"{name}: unexpected engine error on device: {line}")
    if len(errors) != 2:
        raise RuntimeError(f"{name}: {len(errors)} engine error lines, expected the two `PackedScene.pack` "
                           "diagnostics the same scene prints on macOS and iOS")
    if result != {"failures": 0, "platform": "Android", "arm64": True}:
        raise RuntimeError(f"{name}: expected the acceptance result to read failures=0 on Android/arm64, got {result}")
    evidence = {"result": result, "engine_error_lines": errors, "apk": str(apk.relative_to(dev.ROOT)),
                "reinstalled_for_new_key": reinstalled}
    if screenshot_pass:
        # The product is still running (`--acceptance-exit` is not in this APK), so the surface has a frame to catch.
        evidence["frame_with_system_ui"] = screenshot(serial, name + "-with-system-ui")
        # The system's first-run immersive confirmation covers the product only sometimes (measured: it appears on
        # the pass after an uninstall and is absent once it has been answered), so the focus claim cannot live
        # behind `if tapped` — a frame of the launcher would otherwise pass every assertion above.
        tapped = dismiss_immersive_confirmation(serial, name)
        evidence["immersive_confirmation_tapped"] = tapped
        frame = screenshot(serial, name)
        evidence["frame"] = frame
        if dev.ANDROID_PACKAGE not in frame["window_focus"]:
            raise RuntimeError(f"{name}: the frame this run signed off on belongs to {frame['window_focus']}, "
                               f"not to {dev.ANDROID_PACKAGE} — whatever it shows, it is not the product's surface")
    adb_run(serial, "shell", "am", "force-stop", dev.ANDROID_PACKAGE)
    if screenshot_pass:
        # Negative control for the claim just made, in the same pass that makes it: with the product stopped, the
        # identical screencap/dumpsys machinery must hand back a frame the predicate refuses. Measured 2026-11-04
        # on emulator-5554 — after `am force-stop` the focused window is `com.google.android.apps.nexuslauncher`,
        # so a stopped product cannot sign off a frame. If this ever stops holding, `window_focus` has become
        # useless as an identity and the assertion above measures nothing.
        time.sleep(2)
        stopped = screenshot(serial, name + "-after-force-stop")
        if dev.ANDROID_PACKAGE in stopped["window_focus"]:
            raise RuntimeError(f"{name}: with the product force-stopped the focused window still reads "
                               f"{stopped['window_focus']}, so `window_focus` no longer tells the product's "
                               "surface from another one and the acceptance frame claim is unfalsifiable")
        evidence["frame_after_force_stop_refused"] = {"screenshot": stopped["screenshot"],
                                                      "window_focus": stopped["window_focus"]}
    verdict = f"{name}: the product runs the game preview on device with failures=0"
    if screenshot_pass:
        frame = evidence["frame"]
        verdict += (f" and holds the frame {frame['screenshot']} ({frame['screenshot_pixels']}, "
                    f"focus {frame['window_focus']})")
    print(verdict)
    return evidence


def negative(serial, apk, release, name):
    """The 0-byte product on the device: every positive assertion above has to be absent here."""
    adb_run(serial, "shell", "am", "force-stop", dev.ANDROID_PACKAGE)
    install(serial, apk, name + "-install")
    adb_run(serial, "shell", "rm", "-f", PROBE_RESULT, SIM_RESULT)
    adb_run(serial, "logcat", "-c")
    dev.execute([str(ADB), "-s", serial, "shell", "am", "start", "-n", dev.ANDROID_ACTIVITY], name + "-launch")
    time.sleep(20)  # The healthy product reaches its ledger about 3s after launch.
    output, _ = logcat(serial, name)
    entry_dir = "bin/release" if release else "bin/debug"
    # Only the three C++ lines are asserted, in both variants: `ERROR:` printing is not debug-gated, while the
    # `SCRIPT ERROR:` text this same run also produces comes from `GDScriptFunction::_get_call_error` behind
    # `#ifdef DEBUG_ENABLED` (gdscript_vm.cpp:121-176), so a release product is entitled to print less of it.
    if f"Can't open dynamic library: addons/godot-kotlin/{entry_dir}/libNOT_BUILT_kotlin_binding.so" not in output:
        raise RuntimeError(f"{name}: the engine never named the missing library, so this run cannot tell a product "
                           f"with its extension from one without; see logs/development/{name}.log")
    if "dlopen failed" not in output:
        raise RuntimeError(f"{name}: the loader did not explain the stand-in file; see logs/development/{name}.log")
    if "Error loading extension: 'res://addons/godot-kotlin/godot_kotlin.gdextension'" not in output:
        raise RuntimeError(f"{name}: the extension manager did not report the failure it was handed")
    for marker in NEGATIVE_MARKERS:
        if marker in output:
            raise RuntimeError(f"{name}: the product without its library printed {marker}, which would make the "
                               "positive ledger meaningless")
    for path in (PROBE_RESULT, SIM_RESULT):
        if adb_run(serial, "shell", "test", "-e", path).returncode == 0:
            raise RuntimeError(f"{name}: {path} exists on the device after a run whose extension never loaded")
    adb_run(serial, "shell", "am", "force-stop", dev.ANDROID_PACKAGE)
    # How the two templates fall over is measured, not assumed: the debug driver never reaches `_ready` at all
    # (`Failed to load script "res://scene/simulator_acceptance.gd"` and nothing after it), while the release one
    # runs it — the packed `.kt` dependencies fail to load, `preview.scn` comes back null, and every check the
    # driver then makes prints `SIMULATOR_FAIL` before `_ready` aborts on the missing UI node. Neither shape
    # reaches a verdict, which is why the assertions above are about `failures=0` and the result files.
    failed_checks = re.findall(r"SIMULATOR_FAIL: (.+)", output)
    print(f"{name}: the product with a 0-byte library names what it could not open, prints no verdict and writes no "
          f"result file ({len(failed_checks)} SIMULATOR_FAIL line(s) on the way)")
    return {"apk": str(apk.relative_to(dev.ROOT)), "entry_dir": entry_dir,
            "library_named_in_log": f"{entry_dir}/libNOT_BUILT_kotlin_binding.so",
            "engine_error_lines": dev.engine_diagnostic_lines(output),
            "simulator_fail_checks": failed_checks,
            "markers_absent": list(NEGATIVE_MARKERS), "result_files_absent": [PROBE_RESULT, SIM_RESULT],
            "log": f"logs/development/{name}.log"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "probes"))
    parser.add_argument("--serial")
    args = parser.parse_args()
    serial = attach(args.serial)
    with_probes = args.command == "probes"
    evidence = {"device": serial, "package": dev.ANDROID_PACKAGE, "activity": dev.ANDROID_ACTIVITY}
    for release in (False, True):
        tag = "android-release" if release else "android"
        apks = prepare(release, with_probes)
        evidence[tag] = {"acceptance": acceptance(serial, apks["gui"], f"{tag}-device-acceptance", screenshot_pass=True),
                         "negative": negative(serial, apks["broken"], release, f"{tag}-device-without-library")}
        if with_probes:
            evidence[tag].update(scenes(serial, release, apks))
    out = dev.LOGS / ("android-probes.json" if with_probes else "android-check.json")
    out.write_text(json.dumps(evidence, indent=2) + "\n")
    sessions = sum(len(evidence[tag].get("scenes", [])) for tag in ("android", "android-release"))
    print(f"android device ledger: {sessions} scene sessions, both variants' acceptance with a captured frame and "
          f"both 0-byte-library negatives -> {out.relative_to(dev.ROOT)}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError, ValueError) as failure:
        print("FAILED:", failure)
        raise SystemExit(1)
