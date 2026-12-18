set -e
b=$PWD/binding/build/metal-dec18
app=$PWD/binding/build/stable-run-1797348022/managed/editor/Godot_mono.app
for v in before after vulkan; do
 editor=$b/$v
 mono=$b/$v-mono
 extra=()
 if [[ $v == before ]]; then extra=(--expect-incorrect-mips); fi
 if [[ $v == vulkan ]]; then
  editor=$b/volume-vk/engine/bin/godot.macos.editor.arm64.mono
  mono=$editor
  extra=(--vulkan-icd "$b"/volume-vk/molten-vk/*/etc/vulkan/icd.d/MoltenVK_icd.json)
  export DYLD_LIBRARY_PATH=/opt/homebrew/lib
 fi
 python3 -Bu parity/texture-async-mip-readback/headless_metal.py --editor "$editor" --mono "$mono" --official "$PWD/tools/Godot.app/Contents/MacOS/Godot" --official-mono-app "$app" --logs "$b/dispatch106-$v" "${extra[@]}"
done
