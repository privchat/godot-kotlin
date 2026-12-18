set -e
b=$PWD/binding/build/metal-dec18
app=$PWD/binding/build/stable-run-1797348022/managed/editor/Godot_mono.app
for backend in metal vulkan; do
 bin=$b/passive/roundtrip/removal/engine/bin
 mono=$bin/godot.macos.editor.arm64.mono
 extra=()
 if [[ $backend == vulkan ]]; then
  bin=$b/remove-packed/vk-engine/bin
  mono=$b/volume-vk/engine/bin/godot.macos.editor.arm64.mono
  export DYLD_LIBRARY_PATH=/opt/homebrew/lib
  extra=(--vulkan-icd "$b"/volume-vk/molten-vk/*/etc/vulkan/icd.d/MoltenVK_icd.json)
 fi
 python3 -Bu parity/texture-async-mip-readback/export_metal.py --integer --clip-drag --debug "$bin/godot.macos.template_debug.arm64" --release "$bin/godot.macos.template_release.arm64" --mono "$mono" --official-mono-app "$app" --logs "$b/thread2-packed/$backend" "${extra[@]}" >"$b/thread2-$backend.log" 2>&1
 tail -3 "$b/thread2-$backend.log"
done
