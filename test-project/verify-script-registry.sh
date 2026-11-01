#!/usr/bin/env bash
# Path-registry verification for the generated script tables (#28).
#
# The claim under test: `res://` path → ScriptClass comes from the generator, not from the file name,
# and a path the generator never recorded has no class at all. Adding, renaming and deleting a script
# source is therefore a *build* event, not a runtime discovery, and each of the three has to move the
# registry and the deployed copy together.
#
# Each step asserts three things it can only learn from the artifacts:
#   * the generated registry's path list,
#   * what the running engine resolves each deployed file to (`PHASE1L_MAP`, printed by scene/phase1l.gd),
#   * the deployed `res://scripts/` file list (a rename or delete must not leave a stale copy).
# The harness diffs them; a mismatch is a failure even if the engine run itself is green.
#
# Logs land in ../logs/registry-*.log. Every run uses `--quit-after` so a hung driver fails the step
# instead of hanging the harness.

set -u
cd "$(dirname "$0")/.." || exit 1
ROOT=$(pwd)
BINDING=$ROOT/binding
GEN=$ROOT/tools/Godot.app/Contents/MacOS/Godot
REGISTRY=$BINDING/build/generated/godotScripts/generated-script-registry.kt
DEPLOYED=$ROOT/test-project/scripts
LOGS=$ROOT/logs
export JAVA_HOME=${JAVA_HOME:-/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home}
# These ABI drivers deliberately install and remove their own loader instances.
export GODOT_KOTLIN_MANUAL_LOADER=1

mkdir -p "$LOGS"
FAILED=0

step() { echo; echo "=== $* ==="; }

fail() { echo "HARNESS_FAIL: $*"; FAILED=$((FAILED + 1)); }

# Gradle writes to the same log as the assertions so a failure has its own evidence file.
build() { # build <log-name> <expect: ok|fail>
  local name=$1
  local expect=$2
  local log="$LOGS/registry-$name-gradle.log"
  (cd "$BINDING" && ./gradlew --console=plain deployDebugMacos) >"$log" 2>&1
  local code=$?
  if [ "$expect" = ok ] && [ $code -ne 0 ]; then fail "$name: expected a green build, gradle exit=$code (see $log)"; return 1; fi
  if [ "$expect" = fail ] && [ $code -eq 0 ]; then fail "$name: expected the build to refuse, gradle exit=0 (see $log)"; return 1; fi
  echo "gradle exit=$code as expected ($expect)"
  return 0
}

# The registry's own path list, as bare file names, sorted.
registry_files() {
  sed -n '/generatedScriptPaths/,/^)/p' "$REGISTRY" |
    grep -o '"res://scripts/[^"]*"' | sed 's|.*scripts/||; s|"||' | sort | tr '\n' ',' | sed 's/,$//'
}

# What the engine resolved each loaded file to: `a.kt=Class,b.kt=Class`, already sorted by the driver.
engine_map() { grep -o 'PHASE1L_MAP=.*' "$1" | sed 's/PHASE1L_MAP=//'; }

# Bare file names from that map, sorted.
engine_files() { engine_map "$1" | tr ',' '\n' | sed 's/=.*//' | sort | tr '\n' ',' | sed 's/,$//'; }

# `res://scripts/` as it sits on disk, sorted.
deployed_files() { (cd "$DEPLOYED" && ls *.kt 2>/dev/null | sort | tr '\n' ',' | sed 's/,$//'); }

run_driver() { # run_driver <log-name>
  local name=$1
  local log="$LOGS/registry-$name-phase1l.log"
  "$GEN" --path "$ROOT/test-project" --headless --quit-after 600 --verbose scene/phase1l.tscn >"$log" 2>&1
  local code=$?
  echo "phase1l exit=$code map=$(engine_files "$log") failures=$(grep -c 'PHASE1L_FAIL' "$log")"
  [ $code -eq 0 ] || fail "$name: phase1l exited $code (see $log)"
  [ "$(grep -c '^PHASE1L_RESULT failures=0$' "$log")" = 1 ] || fail "$name: missing successful result marker (see $log)"
  [ "$(grep -c 'PHASE1L_FAIL' "$log")" = 0 ] || fail "$name: phase1l reported failures (see $log)"
  [ "$(grep -c 'Leaked instance' "$log")" = 0 ] || fail "$name: an object was still referenced at exit (see $log)"
  LAST_LOG=$log
}

# Assert the three views of the file set agree, and return the engine's map for content checks.
agree() { # agree <step> <expected-registry-list>
  local name=$1 want=$2
  local reg eng dep
  reg=$(registry_files); eng=$(engine_files "$LAST_LOG"); dep=$(deployed_files)
  echo "registry : $reg"
  echo "engine   : $eng"
  echo "deployed : $dep"
  [ "$reg" = "$want" ] || fail "$name: registry is [$reg], expected [$want]"
  [ "$eng" = "$want" ] || fail "$name: the engine resolved [$eng], registry says [$reg]"
  [ "$dep" = "$want" ] || fail "$name: stale copies in res://scripts/: [$dep]"
}

SRC=$BINDING/src/scripts/kotlin
DYLIB=$ROOT/test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib

step "0 baseline: the two committed sources"
build baseline ok || exit 1
run_driver baseline
agree baseline "enemy.kt,player.kt"

step "1 add: a third script appears in the registry, the engine, and res://scripts/"
cat >"$SRC/npc.kt" <<'EOF'
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript

class Npc : GodotScript() {
    @Export var dialogueLines: Long = 2

    var greeting = "hello"

    fun _ready() { greeting = "npc-ready" }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName greeting=$greeting lines=$dialogueLines"
    }

    fun kotlin_greet(): String { return greeting }
}
EOF
build add ok || exit 1
run_driver add
agree add "enemy.kt,npc.kt,player.kt"
[ "$(engine_map "$LAST_LOG")" = "enemy.kt=Enemy,npc.kt=Npc,player.kt=Player" ] ||
  fail "add: wrong class per path: $(engine_map "$LAST_LOG")"

step "2 collision: two files declaring the same class must fail the build, not drop one"
BEFORE=$(stat -f %z-%m "$DYLIB" 2>/dev/null || echo none)
sed 's/class Npc : GodotScript/class Player : GodotScript/' "$SRC/npc.kt" >"$SRC/dupe.kt"
build collision fail
rm -f "$SRC/dupe.kt"
echo "generator message:"
grep -Eo "two script files declare class [A-Za-z]+ \([^)]*\)" "$LOGS/registry-collision-gradle.log" | head -1
AFTER=$(stat -f %z-%m "$DYLIB" 2>/dev/null || echo none)
[ "$BEFORE" = "$AFTER" ] || fail "collision: the deployed dylib changed even though the build failed ($BEFORE -> $AFTER)"

step "3 rename: enemy.kt becomes foe_enemy.kt, the class stays Enemy"
mv "$SRC/enemy.kt" "$SRC/foe_enemy.kt"
build rename ok || exit 1
run_driver rename
agree rename "foe_enemy.kt,npc.kt,player.kt"
# The filename no longer matches anything derivable from it: `FoeEnemy` would be the guessed class,
# and `FoeEnemy` is not in the class-name registry at all. Resolving to Enemy proves the mapping is
# the generator's path table, not a name transform.
[ "$(engine_map "$LAST_LOG")" = "foe_enemy.kt=Enemy,npc.kt=Npc,player.kt=Player" ] ||
  fail "rename: foe_enemy.kt did not resolve to Enemy: $(engine_map "$LAST_LOG")"
[ -f "$DEPLOYED/enemy.kt" ] && fail "rename: the old path is still deployed as a stale copy"

step "4 delete: npc.kt leaves all three views"
rm -f "$SRC/npc.kt"
build delete ok || exit 1
run_driver delete
agree delete "foe_enemy.kt,player.kt"
[ -f "$DEPLOYED/npc.kt" ] && fail "delete: the deployed copy survived the source removal"

step "5 restore: back to the committed pair, and the multi-script scene is green again"
mv "$SRC/foe_enemy.kt" "$SRC/enemy.kt"
build restore ok || exit 1
run_driver restore
agree restore "enemy.kt,player.kt"
KLOG="$LOGS/registry-restore-phase1k.log"
"$GEN" --path "$ROOT/test-project" --headless --quit-after 600 --verbose scene/phase1k.tscn >"$KLOG" 2>&1
KCODE=$?
echo "phase1k exit=$KCODE failures=$(grep -c 'PHASE1K_FAIL' "$KLOG") leaked=$(grep -c 'Leaked instance' "$KLOG")"
[ "$KCODE" -eq 0 ] || fail "restore: phase1k exited $KCODE"
[ "$(grep -c '^PHASE1K_RESULT failures=0$' "$KLOG")" = 1 ] || fail "restore: phase1k did not report success"
[ "$(grep -c 'Leaked instance' "$KLOG")" = 0 ] || fail "restore: phase1k leaked an object"
[ -s "$KLOG" ] || fail "restore: phase1k produced no log"

echo
if [ $FAILED -eq 0 ]; then
  echo "REGISTRY_VERIFICATION_OK (logs: $LOGS/registry-*)"
  exit 0
fi
echo "REGISTRY_VERIFICATION_FAILED count=$FAILED"
exit 1
