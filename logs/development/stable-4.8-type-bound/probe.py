from pathlib import Path
import os, subprocess, shutil, sys
root=Path.cwd()
build=root/"binding/build"
tmp=build/"nav-instrument"
jdk=Path("/opt/homebrew/opt/openjdk@17/bin")
cache=Path.home()/".gradle/caches/modules-2/files-2.1/org.jetbrains.kotlin"
cp=[next((cache/name/"2.4.21").glob("*/"+name+"-2.4.21.jar")) for name in ("kotlin-compiler-embeddable","kotlin-stdlib")]
src=root/"binding/compiler-tools/editor-completion/src/godot/completion/CompletionRegistrar.java"
text=src.read_text()
mark="            if (type instanceof ConeErrorType || seen.size() > 4096) return false;"
assert text.count(mark)==1
output=tmp/"types.log"
code='''            if (seen.size() >= 4096) {
                try {
                    java.nio.file.Files.writeString(java.nio.file.Path.of("OUTPUT"), "visited=" + seen.size() + " error=" + (type instanceof ConeErrorType) + "\\n", java.nio.file.StandardOpenOption.CREATE, java.nio.file.StandardOpenOption.APPEND);
                } catch (java.io.IOException e) { throw new IllegalStateException(e); }
            }
'''.replace("OUTPUT",str(output))
(tmp/src.name).write_text(text.replace(mark,code+mark))
jar=tmp/"compiler-tools/godot-editor-completion.jar"
jar.parent.mkdir(exist_ok=True)
shutil.copy2(build/"compiler-tools"/jar.name,jar)
subprocess.run([jdk/"javac","-proc:none","--release","17","-cp",os.pathsep.join(map(str,[jar,*cp])),"-d",tmp/"out",tmp/src.name],check=True)
subprocess.run([jdk/"jar","uf",jar,"-C",tmp/"out","."],check=True)
if not (tmp/"classes").exists(): (tmp/"classes").symlink_to(build/"classes")
driver=root/"parity/editor_dirty_property_navigation.py"
sys.path.insert(0,str(driver.parent))
sys.argv=[str(driver),"--case","dirty-limit","--case","dirty-over","--log-dir",str(tmp/"runs")]
output.write_text("")
exec(compile(driver.read_text().replace('probe.ROOT / "binding/build"', 'probe.ROOT / "binding/build/nav-instrument"'),str(driver),"exec"))
