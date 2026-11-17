#!/usr/bin/env python3
"""P5-342 — triage the `virtual (an override, not a call)` denominator by what the engine actually does with it.

`logs/development/api-coverage.json` skips one member per inherited virtual of every generated class with the reason
`virtual (an override, not a call)`: the wrapper has nothing to call, because the *engine* is the caller. The count
(1114 members at the dump this report was built from) has never been split, so the work list behind matrix 1.x/5.x's
"pick the ones a current platform can trigger and give a real caller" was the whole number.

The engine writes its own side of that pair down in one place: `core/object/class_db.h`'s `GDVIRTUAL_*` macros. A class
that wants a script override registers it in its `_bind_methods()` with `GDVIRTUAL_BIND(_name, "arg", …)`, and every
place that means to run one says `GDVIRTUAL_CALL(_name, …)`. Scanning the pinned engine source therefore answers, per
name, whether the engine ever asks for it — and per (class, name), whether that class's inheritance chain binds it,
which is the pair this repository skipped.

Buckets for each skipped member (chain resolved through the dump's `inherits`):
  engine-calls-it                a call site ships in every build *and a product can run it* — triggerable; the
                                 caller's file:line is the evidence
  engine-calls-it-editor-hint-only
                                 the call site compiles into every product, but every path to it sits behind the
                                 runtime flag `Engine::…is_editor_hint()`: the binary is loaded, the branch is not
  engine-calls-it-editor-or-module-only
                                 call sites exist, but all of them sit under `editor/`, `modules/<x>/` or `platform/`
                                 or inside a preprocessor guard a default build leaves off, so only a matching binary
                                 asks for the override. The guard has to be read with its sense: `#ifndef M` asks for M
                                 to be *absent*, which is the ordinary build for the macros in
                                 `PRODUCT_ON_DEFAULT_MACROS` — P5-348b, six live call sites
  bound-not-called               the chain binds it, no call site exists — nothing in this engine tree asks for it
  not-a-script-virtual           the dump calls it virtual yet nothing binds it — the `StyleBox._get_draw_rect` shape
  not-in-the-dump                no call site, no binder, and the dump does not mark the method virtual either — the
                                 report and the dump disagree, so the run refuses

Call sites carry their area: `editor/…` runs only in the editor binary, `modules/<x>/…` needs that module in the build,
`platform/…` is per-OS, the rest ships everywhere. That split is what turns "current platform can trigger" from a
claim into a computed statement.

Shipping the code is not the same as being able to run it, and a `#if` is not the only gate — P5-346 added the second
kind. `Container._get_allowed_size_flags_horizontal`/`_vertical` are the shape that exposed it: their `GDVIRTUAL_CALL`
sits in a plain public getter (`scene/gui/container.cpp:210`/`:225`) with no preprocessor guard, so area-and-`#if`
bucketing called the pair triggerable from any product. The engine's only callers of that getter are
`scene/gui/control.cpp:647`/`:649`, inside `else if (Engine::get_singleton()->is_editor_hint() && …)` at `:642`, and
`editor/scene/gui/control_editor_plugin.cpp:1203`/`:1212`, which no product compiles. So each site now also carries the
function it sits in and whether it lies inside a brace-delimited branch whose opening condition calls
`is_editor_hint()` — and that branch ends where its own `}` or its sibling `else` begins, so a second
`else if (… is_editor_hint() …)` cites itself instead of inheriting the first. A site counts for `engine-calls-it`
only when the function holding it is product-reachable too: some line compiled into every build calls it, outside any
flag branch and outside `TOOLS_ENABLED`. Three cases stay reachable because the scan cannot see far enough to deny
them, and denying them would be a guess — a function no line calls under either spelling (the shape of an override
dispatched through a base pointer, or one a class calls on itself), a function whose spelling the dump also binds for
scripts (there a script is the caller), and a chain that only supports itself. Support is matched by method name and
never by the static type of the receiver, which is what `x->name(` does not tell you; that can keep a chain alive on a
same-named neighbour, and it can never cut one. The analysis only ever withholds a product claim it cannot prove; it
never grants one, so an unrecognised gate shape — `if (!is_editor_hint()) return;`, a condition wrapped across two
lines — leaves a name in the bigger bucket.

Run `python3 parity/api_virtual_census.py` for the numbers, `--write` to save `logs/development/api-virtual-census.json`
(that is what `dev.py verify-virtual-census` does, and it refuses any member it cannot place).
"""

import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "logs/development/api-coverage.json"
OUT = ROOT / "logs/development/api-virtual-census.json"
LOCK = ROOT / "tools.lock.json"
AREAS = ("core", "scene", "modules", "editor", "servers", "platform", "main")
# A call site living here needs a build that contains it: the editor binary, an optional module, or one OS.
EDITOR_ONLY_AREAS = ("editor", "modules", "platform")
# Sources that carry an executed assertion for a virtual: the scene probes and the Kotlin bodies they drive.
PROBE_SOURCES = ("test-project/scene", "test-project/scripts", "binding/src/scripts/kotlin")
BIND_RE = re.compile(r"^\s*GDVIRTUAL_BIND(?:_COMPAT)?\(\s*([A-Za-z_][A-Za-z0-9_]*)")
CALL_RE = re.compile(r"\bGDVIRTUAL_CALL\(\s*([A-Za-z_][A-Za-z0-9_]*)")
OWNER_RE = re.compile(r"^\s*(?:template\s*<[^>]*>\s*)?(?:[A-Za-z_][A-Za-z0-9_]*(?:\s*\*{1,2}\s*|\s+)|const\s+)*"
                      r"([A-Za-z_][A-Za-z0-9_]*)(?:<[^>]*>)?::_bind_methods\s*\(\s*\)")
GUARD_RE = re.compile(r"^\s*#(ifdef|ifndef|if|elif|else|endif)\b(.*)")
# How one `#if*` line reads once its directive kind is folded in. `#ifdef`/`#ifndef` name a bare macro and dropping the
# `n` inverted their sense, which is what P5-348b found: six call sites under `#ifndef DISABLE_DEPRECATED` — code the
# ordinary build compiles in — were reported as sitting under `#if DISABLE_DEPRECATED` and left the product bucket.
# The engine's other gate is a runtime flag: `Engine::get_singleton()->is_editor_hint()` (280 sites in the pinned
# tree, plus one `Engine::is_editor_hint()`) asks the *running binary* whether it is the editor. Code behind it
# compiles into every product and still never runs in one, which `#if` cannot express.
HINT_RE = re.compile(r"\bis_editor_hint\s*\(")
# A definition, recognised by the `Class::name(` spelling at brace depth 0 with nothing but the return type in front
# of it: `Vector<int> Container::get_allowed_size_flags_horizontal() const {`. `if (Engine::get_singleton()->…)` is
# excluded by the `(` that precedes the `::`.
FUNC_RE = re.compile(r"^[^(){};=]*\b([A-Za-z_][A-Za-z0-9_]*)::([A-Za-z_~][A-Za-z0-9_]*)\s*\(")
# The one spelling by which a C++ function reaches a member of another object. A definition is `Class::name(` and a
# header declaration is a bare `name(…) const;`, so requiring the `->`/`.` keeps this to calls.
MEMBER_CALL_RE = re.compile(r"(?:->|\.)\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(")
# … and the shape that names no object: `write_end();` on line 254 of the file that defines `MovieWriter::write_end`,
# called by the class itself. Reading only `->name(` demoted functions their own class calls every frame, so the bare
# spelling counts too. A definition is still excluded (the `Class::name(` line names itself), and `if (`-style
# keywords survive because they are never the name being asked about.
BARE_CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
# Which `#if` takes code out of *every* product. `TOOLS_ENABLED` is the editor's own define. A feature toggle such as
# `!defined(PHYSICS_2D_DISABLED)` is the opposite: the ordinary build is the one where the code is IN, so a call under
# it is still a product calling and must keep its chain alive. Only the direct `GDVIRTUAL_CALL` site is held to the
# stricter question — "is this call compiled into every build" — because that one is a claim about the site itself,
# and since P5-348b that question is asked of the guard's sense (`guard_opens_in_product`), not of its mere presence.
EDITOR_GUARD_RE = re.compile(r"\bTOOLS_ENABLED\b|\bEDITOR_MODULES\b|\bMACOS_EDITOR_BUILD\b")
# Macros whose *absence* is the ordinary build, so `#ifndef`-style code behind them ships in every product. An entry
# needs a line in the engine's own build script, not a hunch: `DISABLE_DEPRECATED` exists only because SCons'
# `deprecated` flag defaults to True (`SConstruct:190`) and the macro is written when that flag is off
# (`SConstruct:608-609`), so the stock editor and both official export templates compile the branch in. `DEBUG_ENABLED`
# is absent from this map on purpose — `target=template_release` is a shipping product that does not define it, so code
# behind it really does need "a matching binary".
PRODUCT_ON_DEFAULT_MACROS = {"DISABLE_DEPRECATED"}
NEGATED_MACRO_RE = re.compile(r"^!\s*(?:defined\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)|([A-Za-z_][A-Za-z0-9_]*))$")


def guard_clause(kind: str, condition: str) -> str:
    """One `#if*` line as a clause that carries its own sense.

    `#ifdef M`/`#ifndef M` name a macro without writing `defined()`, `#if` already spells an expression, and `#else`
    /`#elif` mean "not what came before", which no single line says outright — those two keep a marker so the gate can
    still find the directive they came from instead of reading them as a plain condition.
    """
    condition = " ".join(condition.split())
    if kind == "ifdef":
        return f"defined({condition})"
    if kind == "ifndef":
        return f"!defined({condition})"
    if kind == "else":
        return "(else)"
    if kind == "elif":
        return f"{condition or '1'} (elif)"
    return condition or "1"


def guard_opens_in_product(guard: str) -> bool:
    """Whether every clause of a rendered `#if` stack holds in the ordinary build, so the code behind it ships.

    Only a negative test of a macro in `PRODUCT_ON_DEFAULT_MACROS` counts, and a stack of several clauses has to
    qualify clause by clause: `defined(MODULE_MSDFGEN_ENABLED) && !defined(DISABLE_DEPRECATED)`, the shape at
    `modules/text_server_adv/text_server_adv.cpp:8494`, still needs a module in the build. Anything the renderer
    marked `(else)`/`(elif)`, or any positive test, stays demoted — withholding the product claim is what this
    analysis is allowed to do.
    """
    if not guard:
        return True
    for clause in guard.split(" && "):
        found = NEGATED_MACRO_RE.match(clause.strip())
        macro = found and (found.group(1) or found.group(2))
        if macro not in PRODUCT_ON_DEFAULT_MACROS:
            return False
    return True


# `fun` and `func` in one pattern: the alternation is tried longest-first by the backtracker, so GDScript's `func`
# is not read as Kotlin's `fun` glued to a `c`.
FUN_RE = re.compile(r"\bf(?:un|unc)\s+(_[a-z][a-z0-9_]*)\s*\(")


def scrub(line: str, in_block: bool):
    """`(code, in_block)` for one raw line: comments and string bodies gone, block-comment state carried over.

    Brace counting is what decides who sits inside an `if`, so a brace living in a string (`"{0}"`), in a char
    literal (`'{') or in commented-out code has to be invisible to it.
    """
    code, i, block = [], 0, in_block
    while i < len(line):
        two = line[i:i + 2]
        if block:
            if two == "*/":
                block, i = False, i + 2
            else:
                i += 1
            continue
        if two == "//":
            break
        if two == "/*":
            block, i = True, i + 2
            continue
        if line[i] == '"':
            j = i + 1
            while j < len(line) and line[j] != '"':
                j += 2 if line[j] == "\\" else 1
            code.append('""')
            i = j + 1
            continue
        if line[i] == "'":
            i += 2
            continue
        code.append(line[i])
        i += 1
    return "".join(code), block


def scan_lines(text: str):
    """Yield `(number, raw, code, depth, hint, hint_at, function, guard)` for each line of one C++ file.

    `hint` is true while the file is inside a brace-delimited block whose opening condition called `is_editor_hint()`,
    and `hint_at` is the line number that opened the innermost such block — the evidence a `--write` row can cite.
    `function` is the enclosing `Class::method` once its body has opened, and `guard` is the `#if` stack the line sits
    under, joined the way `GUARD_RE` always wrote it, with the directive kind folded in so `#ifndef M` reads
    `!defined(M)` instead of the `M` that P5-348b found it claiming. `guard_at` lists the line numbers those clauses
    came from, which is what lets the gate read the directives back out of the engine. Two shapes stay unrecognised
    on purpose and leave the site in the bigger bucket: an early-return guard (`if (!is_editor_hint()) { return; }`),
    whose effect the branch's closing brace ends as far as this scan is concerned, and a definition whose signature is
    wrapped across lines and then meets a `;` inside a parameter list, which clears the pending attribution.
    """
    depth, hints, block, pending, function, guards = 0, [], False, None, None, []
    for number, raw in enumerate(text.splitlines(), 1):
        code, block = scrub(raw, block)
        while hints and depth < hints[-1][0]:
            hints.pop()
        opens, closes = code.count("{"), code.count("}")
        if depth == 0 and not function:
            if found := FUNC_RE.match(code):
                pending = f"{found.group(1)}::{found.group(2)}"
            if ";" in code and not opens:
                pending = None
            if opens and pending:
                function, pending = pending, None
        if found := GUARD_RE.match(raw):
            kind, condition = found.group(1), found.group(2).strip()
            if kind == "endif":
                if guards:
                    guards.pop()
            elif kind in ("else", "elif"):
                # The branch replaces the clause above it and is written on its own line, so the line the gate reads
                # back has to be this one rather than the `#if` it replaced.
                if guards:
                    guards[-1] = [number, guard_clause(kind, condition)]
            else:
                guards.append([number, guard_clause(kind, condition)])
        yield (number, raw, code, depth, bool(hints), (hints[-1][1] if hints else 0), function,
               " && ".join(clause for _line, clause in guards), [line for line, _clause in guards])
        after = max(depth + opens - closes, 0)
        # The branch a `}`-led line ends and the branch it starts are siblings at the same depth, so the closing brace
        # retires the scope it was covering: `} else {` after an editor-flag `if` must not mark the else-branch, and
        # `} else if (Engine::get_singleton()->is_editor_hint()) {` must cite itself, not the flag test above it.
        if closes and hints:
            limit = after if code.rstrip().endswith("{") else after + 1
            while hints and hints[-1][0] >= limit:
                hints.pop()
        if HINT_RE.search(code) and code.rstrip().endswith("{"):
            hints.append((after, number))
        depth = after
        if depth == 0:
            function = None


def engine_files(engine: Path):
    for area in AREAS:
        root = engine / area
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.cpp")):
            if "third_party" not in path.relative_to(engine).parts:
                yield path, str(path.relative_to(engine))



def engine_commit(engine: Path) -> str:
    expected = json.loads(LOCK.read_text())["engine_commit"]
    got = subprocess.run(["git", "-C", str(engine), "rev-parse", "HEAD"], text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.strip()
    if got != expected:
        raise SystemExit(f"api_virtual_census: {engine} is at {got[:9] or 'unknown'}, the lock pins {expected[:9]} — "
                         "the census would describe a different engine than the products")
    changes = subprocess.run(["git", "-C", str(engine), "status", "--porcelain", "--untracked-files=all",
                              "--", *AREAS], check=True, text=True, capture_output=True).stdout
    if changes:
        raise SystemExit(f"api_virtual_census: source files in {engine} differ from the pinned checkout")
    return expected


def scan_engine(engine: Path):
    """`(class, name) -> bindings` plus `name -> call sites`, read off the pinned engine source.

    A virtual is bound by the class whose `_bind_methods()` body contains the `GDVIRTUAL_BIND` line: the region starts
    at the signature and ends at the brace in column 0. Attributing by "nearest enclosing `X::y(`" instead would read
    the `ClassDB::bind_method(...)` statements that fill the same body as a definition of a class named `ClassDB`,
    which then hides every real binder. Call sites need no owner at all — the file:line is the evidence — but since
    P5-346 they do record the runtime gate they sit behind and the `Class::method` that holds them, because that pair
    is what decides whether a product can ever reach the call.
    """
    binds, calls, stray = collections.defaultdict(list), collections.defaultdict(list), 0
    for path, relative in engine_files(engine):
        text = path.read_text(encoding="utf-8", errors="replace")
        owner = None
        for number, raw, code, _depth, hint, hint_at, function, guard, guard_at in scan_lines(text):
            if match := OWNER_RE.match(raw):
                owner = match.group(1)
            elif owner and raw.startswith("}"):
                owner = None
            if found := BIND_RE.match(raw):
                if owner:
                    binds[(owner, found.group(1))].append({"at": f"{relative}:{number}", "guard": guard})
                else:
                    stray += 1
            elif found := CALL_RE.search(code):
                calls[found.group(1)].append({"at": f"{relative}:{number}", "guard": guard, "hint": hint,
                                              "hintAt": f"{relative}:{hint_at}" if hint else "",
                                              "guardAt": [f"{relative}:{line}" for line in guard_at],
                                              "fn": function or ""})
    return binds, calls, stray


# Reviewed receiver declarations and calls in the pinned engine source.
REVIEWED_MEMBER_CALLS = {
    "AnimationNode::get_caption": (
        "editor/animation/animation_blend_tree_editor_plugin.cpp:182",
        "editor/animation/animation_blend_tree_editor_plugin.cpp:177",
        "Ref<AnimationNode> agnode = blend_tree->get_node(E);",
        "agnode->get_caption()",
    ),
    **{
        f"Container::get_allowed_size_flags_{axis}": (
            f"scene/gui/control.cpp:{line}", "scene/gui/control.cpp:644",
            "Container *parent_container = Object::cast_to<Container>(parent_control);",
            f"parent_container->get_allowed_size_flags_{axis}()",
        )
        for axis, line in (("horizontal", 647), ("vertical", 649))
    },
}


def scan_members(engine: Path, names, owners=None):
    """`name -> member calls` for the `Class::method` spellings that hold a `GDVIRTUAL_CALL`.

    This is the other half of the runtime gate: `Container::get_allowed_size_flags_horizontal` is an ordinary
    compiled function, so the question the bucket has to answer is who calls *it*. Both call spellings count —
    `x->name(`/`x.name(` and the bare `name(` a class uses on itself — while a definition is skipped (`Class::name(`
    names itself) and only `.cpp` files are read (an inline definition lives in a header, and calling a function is
    what the engine's own code does). Each call keeps the gate state of the line it sits on.

    Matching is by method name, never by class: `->get_caption(` tells us nothing about the object's static type, and
    the census keys its call sites the same way. That lets a same-named function in another class keep a chain alive,
    which is the direction this analysis is allowed to err in — an unprovable chain stays in the bigger bucket.
    """
    wanted = set(names)
    out = collections.defaultdict(list)
    if not wanted:
        return out
    for path, relative in engine_files(engine):
        text = path.read_text(encoding="utf-8", errors="replace")
        for number, _raw, code, _depth, hint, hint_at, function, guard, _guard_at in scan_lines(text):
            if not function:
                continue
            definition = FUNC_RE.match(code)
            if owners is not None and definition and definition.group(2) in wanted:
                owners[definition.group(2)].add(definition.group(1))
            named = {found.group(1) for found in MEMBER_CALL_RE.finditer(code)}
            named |= {found.group(1) for found in BARE_CALL_RE.finditer(code)}
            for name in sorted(named & wanted):
                if definition and definition.group(2) == name:
                    continue  # an override definition of the same name, not a call
                out[name].append({"at": f"{relative}:{number}", "guard": guard, "hint": hint,
                                  "hintAt": f"{relative}:{hint_at}" if hint else "", "fn": function})
    return out


def product_reachable(members, script_bound):
    """Which of these `Class::method` spellings product-compiled code actually calls.

    A name is reachable when one of its calls is compiled into every build (not `editor/`, `modules/…` or
    `platform/…`, no editor-only `#if`), sits outside any `is_editor_hint()` branch, and sits in a function that is
    itself reachable. The walk starts with every name reachable and shrinks until it stops moving, so a chain of
    helpers that only the editor calls falls as one unit. Three cases stay reachable because the scan cannot see far
    enough to deny them, and denying them would be a guess: a name no code calls at all (the shape of an override
    dispatched through a base pointer), a name the dump also binds for scripts (there a script is the caller), and a
    name that only calls itself. A feature `#if` around the call does not disqualify it — see `EDITOR_GUARD_RE`.
    """
    def method_of(function):
        return function.partition("::")[2]

    live = set(members)
    while True:
        nxt = set()
        for name, calls in members.items():
            if name not in live:
                continue
            if not calls or name in script_bound:
                nxt.add(name)
                continue
            for call in calls:
                caller = method_of(call["fn"])
                if call["hint"] or EDITOR_GUARD_RE.search(call["guard"]) or \
                        call["at"].split("/")[0] in EDITOR_ONLY_AREAS:
                    continue
                if caller in members and caller not in live:
                    continue
                nxt.add(name)
                break
        if nxt == live:
            return live
        live = nxt


def probe_spellings():
    """`(mentions, overrides)` over the probe sources: every `_name` written down, and the subset a probe answers.

    The two came apart in P5-346. A *mention* is any `_name` token in a probe file — including the header comment that
    walks through a whole family, the P5-345 refusal cell that names `Mesh._set_blend_shape_name` precisely to assert
    no script can reach it, and `animation_store.kt:1025-1031`, which lists seven virtuals only to ask `hasMethod()`
    whether the class advertises them. An *override* is a `fun _name(`/`func _name(` outside a comment, which is what
    makes a fixture the answer the engine is looking for. Counting mentions as coverage inflates the result, so the
    report carries both numbers and the names that differ (`namedButNotOverriddenInAProbe`) rather than one figure that
    would then drift from the probes it claims to measure.
    """
    mentions, overrides = set(), set()
    for directory in PROBE_SOURCES:
        root = ROOT / directory
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.suffix not in {".gd", ".kt", ".tscn"}:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            mentions.update(re.findall(r"\b_[a-z][a-z0-9_]*\b", text))
            if path.suffix == ".tscn":
                continue  # a scene instantiates a script, it cannot answer a virtual itself
            for line in text.splitlines():
                cut = line.find("//" if path.suffix == ".kt" else "#")
                if cut >= 0:
                    line = line[:cut]
                if not line.lstrip().startswith("*"):
                    overrides.update(FUN_RE.findall(line))
    return mentions, overrides


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", default=str(ROOT.parent / "godot"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    engine = Path(args.engine)
    if not engine.is_dir():
        raise SystemExit(f"api_virtual_census: no engine source at {engine}")
    commit = engine_commit(engine)
    report = json.loads(REPORT.read_text())
    dump = ROOT / report["dump"]
    if not dump.is_file():
        raise SystemExit(f"api_virtual_census: the report names a dump that is not on disk: {report['dump']}")
    api = json.loads(dump.read_text())
    inherits = {c["name"]: c.get("inherits") for c in api["classes"]}
    declared = {(c["name"], m["name"]) for c in api["classes"] for m in c.get("methods", []) if m.get("is_virtual")}
    binds, calls, stray = scan_engine(engine)
    # Who calls the functions that hold a `GDVIRTUAL_CALL`? That is what decides whether a site is behind a *runtime*
    # editor gate rather than merely compiled in. One widening round pulls in the names of the callers too, so a chain
    # of helpers that only the editor calls can fall as a unit; `script_bound` is the dump's own answer to "can a
    # script call this spelling", which is a caller this scan cannot see and must not assume away.
    holders = {site["fn"].partition("::")[2] for sites in calls.values() for site in sites if site["fn"]}
    member_calls = scan_members(engine, holders)
    widened = holders | {call["fn"].partition("::")[2] for listed in member_calls.values() for call in listed
                         if call["fn"]}
    holder_owners = collections.defaultdict(set)
    member_calls = scan_members(engine, widened, holder_owners)
    holders = widened
    script_bound = {m["name"] for c in api["classes"] for m in c.get("methods", []) if not m["name"].startswith("_")}
    reachable = product_reachable({name: member_calls.get(name, []) for name in holders}, script_bound)
    for owner in api["classes"]:
        for method in owner.get("methods", []):
            holder_owners[method["name"]].add(owner["name"])
    for sites in calls.values():
        for site in sites:
            owner, _, method = site["fn"].partition("::")
            if method:
                holder_owners[method].add(owner)
    chains = {}

    def chain_of(cls):
        if cls not in chains:
            seen, out, walk = set(), [], cls
            while walk and walk not in seen:
                seen.add(walk)
                out.append(walk)
                walk = inherits.get(walk)
            chains[cls] = out
        return chains[cls]

    mentions, overrides = probe_spellings()
    members = sorted({(c["name"], m["name"]) for c in report["classes"] for m in c["members"]
                      if m["kind"] == "method" and m.get("reason") == "virtual (an override, not a call)"})
    census, rows, refused, outside = collections.Counter(), [], [], []

    def product_site(site):
        """Whether this `GDVIRTUAL_CALL` runs in a product: compiled in, and not behind the editor's runtime flag.

        Returns `(yes, why_not, evidence)` so a row that leaves the product bucket cites the branch and the caller
        that moved it there, which is the line pair the gate reads back out of the engine. `evidence` carries the
        `Class::method` whose reachability decided it and the lines that called it, because a `why` a gate cannot
        parse is a claim, not a check.
        """
        if site["at"].split("/")[0] in EDITOR_ONLY_AREAS:
            return False, f"{site['at']} is not compiled into a product", {}
        if site["guard"] and not guard_opens_in_product(site["guard"]):
            # `guardAt` is part of the claim, not decoration: the gate re-reads each of those directive lines from the
            # engine and re-renders its sense, which is the check that would have caught `#ifndef DISABLE_DEPRECATED`
            # being reported as `#if DISABLE_DEPRECATED`.
            return False, (f"{site['at']} sits under `#if {site['guard']}` "
                           f"(directives {', '.join(site['guardAt'])})"), \
                {"guard": site["guard"], "guardAt": site["guardAt"]}
        if site["hint"]:
            # The site itself is inside the branch, so `at` and `hintAt` are the whole claim; there is no caller to
            # cite. A `holder` here would tell the gate to look for a call of it on the `GDVIRTUAL_CALL` line itself.
            return False, (f"{site['at']} sits in the `is_editor_hint()` branch opened at {site['hintAt']}"), \
                {"hintAt": site["hintAt"]}
        holder = site["fn"].partition("::")[2]
        if holder and holder not in reachable:
            seen = member_calls.get(holder, [])
            hint = next((c for c in seen if c["hint"]), None)
            reviewed = REVIEWED_MEMBER_CALLS.get(site["fn"])
            verified = next((call for call in seen if reviewed and call["at"] == reviewed[0]), None)
            ranked = [call for call in (verified, hint) if call is not None]
            ranked.extend(seen)
            cited = list(dict.fromkeys(call["at"] for call in ranked))[:4]
            owner_count = len(holder_owners[holder])
            evidence = {
                "holder": site["fn"], "callers": cited,
                "verifiedCallers": [verified["at"]] if verified else [],
                "nameOwnerCount": owner_count, "nameShared": owner_count > 1,
                "hintAt": hint["hintAt"] if hint else "",
            }
            if hint:
                return False, f"name-based reachability uses the is_editor_hint() branch at {hint['hintAt']}", evidence
            return False, f"name-based reachability found no product path for {site['fn']}", evidence
        return True, "", {}

    for cls, name in members:
        binder = next((ancestor for ancestor in chain_of(cls) if (ancestor, name) in binds), None)
        sites = calls.get(name, [])
        if binder is None and sites:
            # The engine binds some virtuals on a native parent the dump never lists (AStar2D's `_compute_cost` is
            # bound inside `AStar::_bind_methods`, and `AStar` is not a script class), so a call site with no dump-side
            # binder is still the engine asking for the override — recorded, not refused.
            outside.append(f"{cls}.{name}")
        if sites:
            areas = sorted({"/".join(s["at"].split("/")[:2 if s["at"].startswith("modules/") else 1])
                            for s in sites})
            guards = sorted({s["guard"] for s in sites if s["guard"]})
            verdicts = [product_site(site) for site in sites]
            # A call site that is compiled into every product and runs there makes the override reachable from any
            # build. Behind the runtime editor flag the code still ships everywhere but no product ever asks; behind
            # an area or a `#if` it needs a matching build at all.
            if any(ran for ran, _why, _evidence in verdicts):
                bucket = "engine-calls-it"
            elif any("is_editor_hint()" in why for _ran, why, _evidence in verdicts):
                bucket = "engine-calls-it-editor-hint-only"
            else:
                bucket = "engine-calls-it-editor-or-module-only"
            # A row with ten call sites still has to show the branch that decided it, so the sites whose verdict the
            # analysis actually derived are cited before the ones it merely walked past.
            cited = [{"at": site["at"], **evidence, "why": why}
                     for site, (_ok, why, evidence) in zip(sites, verdicts)]
            asked = ([] if bucket == "engine-calls-it" else
                     sorted(cited, key=lambda row: 0 if "holder" in row or "is_editor_hint()" in row["why"] else 1)[:4])
            census[bucket] += 1
            rows.append({"class": cls, "method": name, "bucket": bucket, "boundBy": binder,
                         "callers": [s["at"] for s in sites[:4]], "callerAreas": areas,
                         "callerGuards": guards, "notProductBecause": asked,
                         "mentionedInAProbe": name in mentions, "overriddenInAProbe": name in overrides})
        elif binder:
            census["bound-not-called"] += 1
            rows.append({"class": cls, "method": name, "bucket": "bound-not-called", "boundBy": binder,
                         "mentionedInAProbe": name in mentions, "overriddenInAProbe": name in overrides})
        elif (cls, name) in declared:
            census["not-a-script-virtual"] += 1
            rows.append({"class": cls, "method": name, "bucket": "not-a-script-virtual",
                         "mentionedInAProbe": name in mentions, "overriddenInAProbe": name in overrides})
        else:
            census["not-in-the-dump"] += 1
            refused.append({"class": cls, "method": name, "why": "the dump does not mark this method virtual"})

    def names(bucket):
        return sorted({r["method"] for r in rows if r["bucket"] == bucket})

    asked_for = (names("engine-calls-it") + names("engine-calls-it-editor-hint-only")
                 + names("engine-calls-it-editor-or-module-only"))
    product = names("engine-calls-it")
    out = {
        "report": str(REPORT.relative_to(ROOT)), "reportApiVersion": report.get("apiVersion"),
        "dump": str(dump.relative_to(ROOT)), "dumpVersion": api["header"]["version_full_name"],
        "engineSource": str(engine), "engineCommit": commit,
        "bindPairs": len(binds), "bindsOutsideBindMethods": stray,
        "callNames": len(calls), "callSites": sum(len(v) for v in calls.values()),
        "memberCallNames": len(member_calls), "memberCalls": sum(len(v) for v in member_calls.values()),
        "denominator": len(members), "buckets": dict(sorted(census.items())),
        "boundOutsideDump": len(outside), "boundOutsideDumpNames": sorted(set(outside)),
        # `triggerableDistinctNames` is every name the engine asks for somewhere in this tree; `productReachable…` is
        # the work list, the subset any product can actually reach. A probe *mentions* a name in any spelling and
        # *overrides* it by answering, so the coverage claim quotes the second number.
        "triggerableDistinctNames": len(set(asked_for)),
        "triggerableNamedInAProbe": len({n for n in asked_for if n in mentions}),
        "triggerableOverriddenInAProbe": len({n for n in asked_for if n in overrides}),
        "namedButNotOverriddenInAProbe": sorted({n for n in asked_for if n in mentions and n not in overrides}),
        "productReachableDistinctNames": len(set(product)),
        "productReachableOverriddenInAProbe": len({n for n in product if n in overrides}),
        "names": {bucket: names(bucket) for bucket in census},
        "members": rows,
    }
    if refused:
        raise SystemExit(f"api_virtual_census: {len(refused)} members could not be placed, first "
                         f"{refused[:3]} — see the bucket rules in this file's docstring")
    print(f"api_virtual_census: denominator={out['denominator']} engineBindPairs={out['bindPairs']} "
          f"callSites={out['callSites']} buckets={out['buckets']} boundOutsideDump={out['boundOutsideDump']}")
    print(f"  names the engine asks for: {out['triggerableDistinctNames']}, of which a product can reach "
          f"{out['productReachableDistinctNames']}; a probe overrides "
          f"{out['triggerableOverriddenInAProbe']} of them and merely names {len(out['namedButNotOverriddenInAProbe'])} "
          f"more: {', '.join(out['namedButNotOverriddenInAProbe'][:6])}")
    if census["engine-calls-it-editor-hint-only"]:
        print("  behind the runtime editor flag: "
              + ", ".join(f"{r['class']}.{r['method']}" for r in rows
                          if r["bucket"] == "engine-calls-it-editor-hint-only"))
    if args.write:
        OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
        print(f"  wrote {OUT} ({len(rows)} members)")
    else:
        print("  (dry run; --write to save)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
