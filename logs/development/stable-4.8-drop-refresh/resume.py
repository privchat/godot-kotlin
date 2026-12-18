from pathlib import Path
import sys,os
sys.path.insert(0,"parity/texture-async-mip-readback")
from export_metal import run,check_all_cube_faces,check_readback_threads
d=Path("binding/build/metal-dec18/refresh-prod-packed/metal")
root=Path("binding/build/rd-bszg8jrk").resolve()
home=str(root/"home")
env=dict(os.environ,HOME=home,CFFIXED_USER_HOME=home,GODOT_KOTLIN_HEADLESS_METAL="1",GODOT_KOTLIN_HEADLESS_VULKAN="0",GODOT_KOTLIN_QUEUE_SNAPSHOTS="1",DYLD_PRINT_LIBRARIES="1")
for case in "separate pending-safe pending-separate integer-safe integer-separate normalized-safe normalized-separate".split():
    mode=case.split("-")[-1]
    cmd=[root/"release/KotlinPreview.app/Contents/MacOS/godot-kotlin-phase1","--headless","--quit-after","600","--render-thread",mode]
    if "-" in case:
        cmd+=["--","--pending" if case.startswith("pending") else "--integer"]
    if case.startswith("normalized"):
        cmd.append("--normalized")
    path=d/f"release-{case}.log"
    rc,data=run(cmd,path,env=env)
    print(case,rc,flush=True)
    if rc: raise SystemExit(rc)
    path.write_text("".join(x for x in data.splitlines(True) if not x.startswith("dyld[") or x.endswith(("/godot-kotlin-phase1\n","/libgodot_kotlin_binding.dylib\n"))))
    if case=="separate":
        check_all_cube_faces(data)
        check_readback_threads(data,mode,2)
