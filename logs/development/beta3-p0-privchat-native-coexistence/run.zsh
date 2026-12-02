set -e
r=$3
ref=$2
src=$1
order=$4
fixture=$(cd "$(dirname "$0")" && pwd)
target="$r/$order"
test "$order" = kotlin-first || test "$order" = privchat-first
mkdir -p "$target/addons/privchat/bin" "$target/addons/godot-kotlin/bin/debug" "$target/scripts" "$target/.godot"
git -C "$ref" rev-parse HEAD > "$target/privchat-source.sha"
git -C "$src" rev-parse HEAD > "$target/kotlin-source.sha"
for relative in addons/privchat/privchat.gdextension addons/privchat/bin/libprivchat_sdk_c_api.dylib addons/privchat/bin/libprivchat_godot.macos.template_release.dylib; do
    git -C "$ref" show "HEAD:$relative" > "$target/$relative"
    cmp "$ref/$relative" "$target/$relative"
done
cp "$src/test-project/addons/godot-kotlin/godot_kotlin.gdextension" "$target/addons/godot-kotlin/"
cp "$src/test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib" "$target/addons/godot-kotlin/bin/debug/"
cp "$src/test-project/scripts/debug_store.kt" "$target/scripts/"
cp "$fixture/probe.gd" "$target/"
printf 'config_version=5\n\n[application]\nconfig/name="Godot Kotlin Privchat coexistence"\n\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n' > "$target/project.godot"
k=res://addons/godot-kotlin/godot_kotlin.gdextension
p=res://addons/privchat/privchat.gdextension
if test "$order" = kotlin-first; then
    printf '%s\n' "$k" "$p" > "$target/.godot/extension_list.cfg"
else
    printf '%s\n' "$p" "$k" > "$target/.godot/extension_list.cfg"
fi
engine="$src/tools/Godot.app/Contents/MacOS/Godot"
"$engine" --version > "$target/engine.txt"
shasum -a 256 "$engine" "$target"/addons/privchat/bin/*.dylib "$target"/addons/godot-kotlin/bin/debug/*.dylib > "$target/hashes.txt"
for runtime in 1 2; do
    code=0
    "$engine" --headless --disable-crash-handler --path "$target" --script res://probe.gd --quit-after 300 > "$target/game-$runtime.log" 2>&1 || code=$?
    printf '%s\n' "$code" > "$target/game-$runtime.exit"
    test "$code" = 0 || exit "$code"
    rg -q '^PRIVCHAT_KOTLIN_COEXIST registered=true crossed=true released=true$' "$target/game-$runtime.log"
done
