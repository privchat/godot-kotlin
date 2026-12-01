# Partial-index navigation through generic typealias chains

Baseline `bc2c4b30`. The source-only driver asks the production
`project_sources` function to prove the exact UTF-16 range for a callable
reference in an unsaved fixture. It puts 260 unrelated source declarations in
the visible package. Both runs select 256 files and report partial coverage.

On the baseline, the complete Int and String overload sets and all three files
in the alias chain are already selected. Navigation is nevertheless refused
before K2 runs. The reader only interpreted a bare identifier as an alias hop.
The patch also admits a generic hop when every declared formal parameter is
passed through in its original order. It carries the unchanged arity across an
explicitly imported hop and preserves the existing eight-link cap, package
visibility, declaration uniqueness, compiler-clean and complete-candidate
requirements.

Run the proof driver on the patched checkout:
```sh
PYTHONDONTWRITEBYTECODE=1 python3 generic-hop-scope.py /path/to/checkout assert
```

The one- and two-parameter chains become provable. An intermediate alias beyond the 16 KiB
index header, an omitted Int overload, reordered formal parameters, duplicate
target aliases and untyped references remain refused. A separate same-file
control accepts eight aliases and rejects nine. The recorded source-only
test does not verify a Godot destination. The patch includes the prepared
beta3 headless CodeEdit fixture:
```sh
python3 parity/editor_tooling.py --only kbudgetgenerichopsreference
```
The fixture checks exact Int and String source coordinates in a read-only
preview along with untyped, omitted-hop and omitted-winner refusals and
unchanged disk and caret.

## Official engine results

Both disposable checkouts used identical copies of official Godot
`v4.8.beta3.official.c51ff06e8`, editor compiler plugin, and deployed debug
dylib from the frozen `bc2c4b30` native build. The test and harness sources
match byte for byte. The editor compiler host is the only red/green delta.
The controlled sessions did not rebuild the binding or change watchdogs.

- Baseline host. Godot exit 1 after 108.7 seconds. Both exact jumps failed.
  Untyped, omitted intermediate and omitted exact-overload requests still
  refused. The saved source and target contents were unchanged.
- Patched host. Godot exit 0 after 74.9 seconds. Both exact jumps
  opened the correct read-only overload declaration. All refusal, editor,
  disk and budget conditions passed.

The engine captures are `codeedit-before.log` and `codeedit-after.log`.
The runner output is saved separately. A shell variable name collision
prevented the outer shell from saving its additional exit-code files.
The recorded engine exit codes and runner outcomes remain in the raw logs.
Find hashes of both hosts and the tested native artifacts in
`result.json`.

This proof covers explicitly typed initializers with concrete type arguments
and unchanged, positional forwarding through supported alias links. The old
limits on argument count and chain length remain in force. Reordered or
transformed arguments and implicit cross-file imports remain outside this proof.

The pre-existing non-generic cross-file alias chain passed its full
CodeEdit scenario with the patched host. Both exact jumps and all three
refusals were observed. The engine and runner exited 0 in 73.2 seconds.
