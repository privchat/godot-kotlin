#!/usr/bin/env python3
"""Measure what an in-place write into a mapped Mach-O image does — to the running process and to the next one.

`dev.py build` refuses to deploy while a Godot process maps the deployed dylib, with the comment "replacing an
inode already mapped into Godot is not a reload strategy". Measured here, that guard is not protecting a *refusal*:
macOS does not return `ETXTBSY`. The writer's `open(r+b)`/`write()` succeed, the file keeps its inode, its bytes
change, and the running process carries on. So the real questions are (a) whether the running process can be made to
take the new bytes and (b) what the mutated file does to everybody else. Both are measured below, and the answers are
not the ones this script was written expecting.

Shape: two processes, because that is the real shape (builder writes, engine executes).

* `lib.c` — `warm()` and `cold()` each return a pointer into `__TEXT.__cstring`, separated by a 16 KB filler literal
  so their strings cannot share a page, plus a 32 KB `nop` sled so their code cannot share a page either. The
  separation is asserted from `nm -m` addresses and the two pointers the app prints, not assumed.
* `app.c` — calls the functions, may drop a page with `madvise(MADV_DONTNEED)`, waits for a flag file the builder
  writes after mutating the image, then calls again and prints. Every print is flushed, so a process that dies
  mid-scenario still leaves the line naming what it was about to touch.
* Payloads: a **substitution** is v1's own bytes with `cold()`'s literal rewritten to an equal-length one (one
  contiguous run of different bytes at a reported file offset — an interpretable byte swap, not a re-link); a
  **swap** is a separately compiled, self-consistently ad-hoc-signed dylib whose cold literal says `TWO-REPLACED`.

Measured, per scenario, all archived in `logs/development/mapped-inplace-write.json`:

1. `inplace-write-never-called` — `cold()` had never run, yet the app printed the ORIGINAL text. "Never executed" is
   not "not resident": for a small image the whole segment is already in memory, so the mutated bytes were never
   fetched.
2. `inplace-write-resident` — both functions ran before and again after the write. Same answer; this is the control
   that keeps (1) from being read as "the write is invisible".
3. `inplace-write-after-eviction` — `cold()`'s string page was dropped (`MADV_DONTNEED`, `rc=0`) and then the file
   was overwritten. The refault *still* returned the ORIGINAL bytes, so the mapped process is not served from the
   mutated file even for a page it no longer had. The **second** process started on the same file was killed by
   signal 9 — that is code-signing page validation refusing bytes that do not match the image's own signature.
4. `truncate-while-mapped` — page dropped, file truncated to 0, function called. The running process printed the
   ORIGINAL text and exited 0, while a fresh process could not load the library at all (`dyld: Library not loaded`,
   abort). A half-dead deployed file is invisible to the process that already mapped it.
5. `interrupted-copy` — the shape of a copy that stops halfway: the first 40 % of a new signed image written over the
   old file. The running process is again unaffected; the next process cannot use the result.
6. `complete-signed-swap` — the whole new signed image written in place, which is what Gradle's `Copy` task actually
   does. The next process runs the NEW code (no kill: the bytes are self-consistent), the running process still runs
   the OLD code. That is the precise meaning of "not a reload strategy": a completed in-place replacement changes
   only the future, never the present.

What follows for the project is therefore not "the editor would crash" but two narrower things: a live process keeps
the image it mapped whatever the file says afterwards, and a deployed path that holds a partial or signature-broken
image is still a path the running process trusts while every later process cannot use it. Both point at the same
fix — stage beside the target and `rename()` it, so the path always holds one complete image — and `dev.py
verify-editor-rebuild` measures that fix against the real binding dylib and a live Godot process instead of against
this 65 KB stand-in.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Under `tools/` (gitignored): the C is regenerated from this file and a compiler's output is not project source.
WORK = ROOT / "tools/spikes/mapped-inplace-write"
LOGS = ROOT / "logs/development"
CLANG = shutil.which("clang") or "/usr/bin/clang"
WARM_TEXT = "ONE-ORIGINAL"
COLD_V1_TEXT = "TWO-ORIGINAL"
COLD_V2_TEXT = "TWO-REPLACED"
FILLER_LENGTH = 16 * 1024

LIB_TEMPLATE = """
__attribute__((noinline)) const char *warm(void) { return "%s"; }
__attribute__((noinline)) const char *filler(void) { return "%s"; }
__attribute__((noinline)) void sled(void) { __asm__ volatile(".rept 8192\\nnop\\n.endr"); }
__attribute__((noinline)) const char *cold(void) { return "%s"; }
"""
APP_SOURCE = """
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <sys/mman.h>
#include <sys/stat.h>

const char *warm(void);
const char *cold(void);

static unsigned long page_of(const void *address) {
    unsigned long page = sysconf(_SC_PAGESIZE);
    return (unsigned long) address & ~(page - 1UL);
}

/* Dropping a resident page is what memory pressure does without asking; doing it on purpose makes
   "was the page already faulted in?" an observable instead of a guess about dyld's read-ahead. */
static void evict(const void *address, const char *label) {
    unsigned long page = page_of(address);
    int rc = madvise((void *) page, (size_t) sysconf(_SC_PAGESIZE), MADV_DONTNEED);
    printf("EVICT %s=page=0x%lx rc=%d errno=%d\\n", label, page, rc, rc ? errno : 0);
    fflush(stdout);
}

int main(int argc, char **argv) {
    const char *dir = argc > 1 ? argv[1] : ".";
    const char *mode = argc > 2 ? argv[2] : "natural";
    char trigger[1024];
    snprintf(trigger, sizeof trigger, "%s/write.flag", dir);
    const char *early = warm();
    printf("CALL_EARLY warm=%s warm_page=0x%lx\\n", early, page_of(early));
    fflush(stdout);
    const char *prologue = NULL;
    if (strcmp(mode, "natural") != 0) {
        prologue = cold();
        printf("CALL_PROLOGUE cold=%s cold_page=0x%lx\\n", prologue, page_of(prologue));
        fflush(stdout);
        if (strcmp(mode, "resident") != 0)
            evict(prologue, "cold");
    }
    for (int seconds = 0; seconds < 120; seconds++) {
        struct stat st;
        if (stat(trigger, &st) == 0)
            break;
        usleep(20000);
    }
    printf("ARMED=before-write\\n");
    fflush(stdout);
    printf("TOUCHING=%s\\n", strcmp(mode, "natural") == 0 ? "warm-and-cold" : "cold");
    fflush(stdout);
    if (strcmp(mode, "natural") == 0)
        printf("CALL_AFTER warm=%s cold=%s\\n", warm(), cold());
    else
        printf("CALL_AFTER cold=%s\\n", cold());
    fflush(stdout);
    printf("DONE\\n");
    fflush(stdout);
    return 0;
}
"""

# (log name, app mode, payload kind)
SCENARIOS = (
    ("inplace-write-never-called", "natural", "substitute"),
    ("inplace-write-resident", "resident", "substitute"),
    ("inplace-write-after-eviction", "evict-cold", "substitute"),
    ("truncate-while-mapped", "evict-cold", "truncate"),
    ("interrupted-copy", "evict-cold", "partial-swap"),
    ("complete-signed-swap", "evict-cold", "full-swap"),
)


def run(command, timeout=180):
    result = subprocess.run(command, text=True, capture_output=True, timeout=timeout)
    return result.returncode, result.stdout + result.stderr


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_dylib(cold_text, output):
    source = WORK / "lib.c"
    source.write_text(LIB_TEMPLATE % (WARM_TEXT, "F" * FILLER_LENGTH, cold_text))
    code, output_text = run([CLANG, "-shared", "-arch", "arm64", "-o", str(output), str(source)])
    if code != 0:
        raise RuntimeError(f"dylib build of {output.name} failed:\n{output_text}")


def build_app():
    code, output = run([CLANG, "-arch", "arm64", "-o", str(WORK / "hazard_app"), str(WORK / "app.c"),
                        "-L", str(WORK), "-lmappedhazard", "-Wl,-rpath,@executable_path"])
    if code != 0:
        raise RuntimeError("app build failed:\n" + output)


def text_addresses(dylib):
    """`nm -m` gives addresses and sections; warm() and cold() must not share a page of __text."""
    code, output = run(["/usr/bin/nm", "-m", str(dylib)])
    if code != 0:
        raise RuntimeError("nm failed:\n" + output)
    addresses = {}
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 2 or "__text" not in line:
            continue
        try:
            addresses[fields[-1].lstrip("_")] = int(fields[0], 16)
        except ValueError:
            continue
    return addresses


def payload_for(kind, dylib):
    """The bytes to write into the mapped file, plus a description of what makes them a meaningful mutation."""
    original = dylib.read_bytes()
    if kind == "truncate":
        return b"", None
    if kind == "substitute":
        if original.count(COLD_V1_TEXT.encode()) != 1 or COLD_V2_TEXT.encode() in original:
            raise RuntimeError("the cold literal is not a unique, replaceable run in the mapped file; "
                               "the scenario would not know which bytes changed")
        payload = original.replace(COLD_V1_TEXT.encode(), COLD_V2_TEXT.encode())
        differing = [index for index, (a, b) in enumerate(zip(original, payload)) if a != b]
        if not differing or max(differing) - min(differing) + 1 != len(differing):
            raise RuntimeError(f"the payload differs in {len(differing)} non-contiguous bytes; the write would not "
                               "be one interpretable run")
        return payload, {"kind": kind, "file_offset": differing[0], "bytes_changed": len(differing)}
    # A swap payload is a second, independently signed build of the same source, so its bytes are self-consistent.
    build_dylib(COLD_V2_TEXT, dylib)
    payload = dylib.read_bytes()
    build_dylib(COLD_V1_TEXT, dylib)
    info = {"kind": kind, "swap_bytes": len(payload), "original_bytes": len(original)}
    if kind == "partial-swap":
        keep = len(payload) * 4 // 10
        payload = payload[:keep] + original[keep:]
        info["written_prefix_bytes"] = keep
    return payload, info


def scenario(name, mode, kind, log):
    """One process pair: build, start the app, mutate the file underneath it, read what each process says next."""
    (WORK / "write.flag").unlink(missing_ok=True)
    dylib = WORK / "libmappedhazard.dylib"
    build_dylib(COLD_V1_TEXT, dylib)
    build_app()
    v1_digest = digest(dylib)
    payload, payload_info = payload_for(kind, dylib)
    if digest(dylib) != v1_digest:
        raise RuntimeError("building the payload left the mapped path holding something other than the v1 image")
    digest_before, inode_before = v1_digest, dylib.stat().st_ino
    process = subprocess.Popen([str(WORK / "hazard_app"), str(WORK), mode],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def mutate():
        with open(dylib, "r+b") as handle:
            handle.write(payload)
            if kind == "truncate":
                handle.truncate(0)
            handle.flush()
            os.fsync(handle.fileno())
        (WORK / "write.flag").touch()

    try:
        log.extend(drive(process, name, mutate))
    finally:
        if process.poll() is None:
            process.kill()
        exit_code = process.wait(timeout=60)
    inode_after, size_after, digest_after = dylib.stat().st_ino, dylib.stat().st_size, digest(dylib)
    # Second process, same path, new mapping: this is who the deployed file is now meant for.
    control = subprocess.run([str(WORK / "hazard_app"), str(WORK), "natural"], text=True,
                             capture_output=True, timeout=90)
    control_lines = (control.stdout + control.stderr).splitlines()
    log.extend("SECOND-PROCESS " + line for line in control_lines if line)
    (WORK / "write.flag").unlink(missing_ok=True)
    words = {}
    for key in ("CALL_EARLY", "CALL_PROLOGUE", "EVICT", "TOUCHING", "CALL_AFTER", "DONE"):
        words[key] = next((line for line in log if line.startswith(key)), "")
    pages = dict(re.findall(r"(warm|cold)_page=(0x[0-9a-f]+)", " ".join(
        [words["CALL_EARLY"], words["CALL_PROLOGUE"]])))
    return {"mode": mode, "exit": exit_code,
            "signal": signal.Signals(-exit_code).name if exit_code is not None and exit_code < 0 else None,
            "inode_unchanged": inode_after == inode_before, "digest_changed": digest_after != digest_before,
            "bytes_after": size_after, "payload": payload_info, "pages": pages,
            "evict_line": words["EVICT"], "lines": words,
            "second_process": {"exit": control.returncode,
                               "signal": signal.Signals(-control.returncode).name if control.returncode < 0 else None,
                               "line": next((line for line in control_lines if line.startswith("CALL_AFTER")), ""),
                               "complaint": next((line for line in control_lines
                                                  if "dyld" in line or "Abort" in line), "")}}


def drive(process, name, on_armed):
    """Read the child to EOF, mutating the mapped file the moment it reports being ready for exactly that.

    One reader all the way: `communicate()` after `readline()` on the same pipe discards whatever the text wrapper
    had already buffered, and the first cut of this script lost the very line each scenario is about.
    """
    lines, armed = [], False
    for line in process.stdout:
        line = line.rstrip()
        if line:
            lines.append(line)
        if not armed and line.startswith("ARMED"):
            armed = True
            on_armed()
    if not armed:
        raise RuntimeError(f"{name}: the app died before it was armed to wait for the write\n" + "\n".join(lines))
    return lines


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "app.c").write_text(APP_SOURCE)
    page_size = os.sysconf("SC_PAGESIZE")
    evidence = {"page_size": page_size,
                "note": "two processes: this script writes the mapped image, the app reads what it next touches"}
    build_dylib(COLD_V1_TEXT, WORK / "libmappedhazard.dylib")
    addresses = text_addresses(WORK / "libmappedhazard.dylib")
    gap = abs(addresses["cold"] - addresses["warm"])
    evidence["symbol_gap_bytes"] = gap
    evidence["symbols"] = addresses
    if gap <= page_size:
        raise RuntimeError(f"warm() and cold() sit {gap} B apart, within one {page_size} B page — the sled did not "
                           "separate their code")
    for name, mode, kind in SCENARIOS:
        log = []
        result = scenario(name, mode, kind, log)
        (LOGS / f"{name}.log").write_text("\n".join(log) + "\n")
        evidence[name] = result
        second = result["second_process"]
        print(f"{name}: exit={result['exit']} signal={result['signal']} "
              f"first={result['lines'].get('CALL_AFTER', '')!r} second_exit={second['exit']} "
              f"second_signal={second['signal']} second={second['line']!r} {second['complaint']}")
    evicted = evidence["inplace-write-after-eviction"]
    truncated = evidence["truncate-while-mapped"]
    interrupted = evidence["interrupted-copy"]
    swapped = evidence["complete-signed-swap"]
    checks = {
        # (1)(2)(3)(5)(6): the write is accepted. No ETXTBSY anywhere, the inode survives, the bytes do not.
        "every in-place write was accepted (same inode, changed bytes)":
            all(evidence[name]["inode_unchanged"] and evidence[name]["digest_changed"]
                for name, _, kind in SCENARIOS),
        # (1): the assumption this script was written to demonstrate, refuted.
        "a never-called function is not an unloaded page":
            f"cold={COLD_V1_TEXT}" in evidence["inplace-write-never-called"]["lines"]["CALL_AFTER"],
        # (2): and the resident case agrees, so (1) is not a fluke of read-ahead alone.
        "resident pages keep the bytes the process already loaded":
            f"cold={COLD_V1_TEXT}" in evidence["inplace-write-resident"]["lines"]["CALL_AFTER"],
        "the two literals land on different pages": len(set(evicted["pages"].values())) == 2,
        "the eviction actually happened": evicted["evict_line"].endswith("rc=0 errno=0"),
        # (3): even a page the process no longer has comes back as it was when the image was mapped.
        "the mapped process kept its own image even after its page was dropped":
            f"cold={COLD_V1_TEXT}" in evicted["lines"]["CALL_AFTER"],
        "bytes that break the image's own signature kill the next process, not the running one":
            evicted["second_process"]["signal"] == "SIGKILL" and evicted["exit"] == 0,
        # (4): the running process cannot see that the deployed file is already destroyed.
        "a truncated image does not disturb the process that mapped it":
            truncated["exit"] == 0 and f"cold={COLD_V1_TEXT}" in truncated["lines"]["CALL_AFTER"],
        "and a truncated image cannot be mapped by the next process":
            truncated["second_process"]["exit"] != 0,
        # (5): a copy that stops halfway is the same shape one step earlier.
        "an interrupted copy leaves a file the next process cannot use":
            interrupted["second_process"]["exit"] != 0 and interrupted["exit"] == 0,
        # (6): a complete, self-consistent replacement is the ordinary deploy — future processes only.
        "a complete signed swap runs in the next process and not in the running one":
            f"cold={COLD_V2_TEXT}" in swapped["second_process"]["line"]
            and f"cold={COLD_V1_TEXT}" in swapped["lines"]["CALL_AFTER"],
    }
    evidence["checks"] = checks
    (LOGS / "mapped-inplace-write.json").write_text(json.dumps(evidence, indent=2) + "\n")
    failed = [label for label, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError("the measured shape differs from what this script documents: " + "; ".join(failed))
    print("measured: nothing refuses the write; a mapped process keeps the image it loaded, and the file it was "
          "loaded from is now only a promise about future processes")


if __name__ == "__main__":
    sys.exit(main())
