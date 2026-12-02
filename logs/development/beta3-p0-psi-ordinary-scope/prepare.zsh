set -eu
r=/tmp/godot-r137-nav.xERS1U
frozen=/tmp/godot-r136-combined.RxqGYn
baseline=cd8de2ac6a71ab1935e78abf5bb9bf540ecefd72
source_repo=$frozen/repo
cd "$r"
test "$(cat "$frozen/base.sha")" = "$baseline"
test "$(cat "$frozen/build.exit")" = 0
git clone -q --shared "$source_repo" stock
git -C stock checkout -q "$baseline"
cp repo/parity/editor_tooling.py stock/parity/editor_tooling.py
cp repo/test-project/addons/kotlin-editor-probe/probe.gd stock/test-project/addons/kotlin-editor-probe/probe.gd
for side in repo stock; do
    cp -cR "$source_repo/tools/Godot.app" "$side/tools/Godot.app"
    cp -p "$source_repo/tools/release-4.8-beta3.json" "$side/tools/"
    cp -cR "$source_repo/test-project/addons/godot-kotlin/bin" "$side/test-project/addons/godot-kotlin/"
    mkdir -p "$side/test-project/.godot"
    cp -p "$source_repo/test-project/.godot/extension_list.cfg" "$side/test-project/.godot/"
    mkdir -p "$side/binding/build/compiler-tools"
    cp -cR "$source_repo/binding/build/classes" "$side/binding/build/"
    cp -p "$source_repo/binding/build/konan.txt" "$side/binding/build/"
    cp -p "$source_repo/binding/build/compiler-tools/godot-editor-completion.jar" "$side/binding/build/compiler-tools/"
    shasum -a 256 "$side/test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib" > "$side-library.sha"
    test "$(cut -d' ' -f1 "$side-library.sha")" = "$(cat "$frozen/library.sha")"
done
konan=$(cat repo/binding/build/konan.txt)
jdk=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home/bin
baseline_jar=stock/binding/build/compiler-tools/godot-editor-completion.jar
candidate_jar=repo/binding/build/compiler-tools/godot-editor-completion.jar
mkdir classes
"$jdk/javac" --release 17 -cp "$baseline_jar:$konan/konan/lib/kotlin-native-compiler-embeddable.jar" -d classes repo/binding/compiler-tools/editor-completion/src/godot/completion/SourceLookupShape.java
"$jdk/jar" --update --file "$candidate_jar" -C classes .
shasum -a 256 "$baseline_jar" "$candidate_jar" > compiler-plugin.sha
