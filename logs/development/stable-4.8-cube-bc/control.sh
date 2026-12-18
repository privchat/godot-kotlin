set -e
b=$PWD/binding/build/metal-dec18
app=$PWD/binding/build/stable-run-1797348022/managed/editor/Godot_mono.app
bin=$b/passive/roundtrip/removal/engine/bin/godot.macos.editor.arm64
vk=$b/volume-vk/engine/bin/godot.macos.editor.arm64.mono
mkdir "$b/$1"
common=(--official "$PWD/tools/Godot.app/Contents/MacOS/Godot" --official-mono-app "$app")
python3 -B parity/texture-async-mip-readback/headless_metal.py --editor "$bin" --mono "$bin.mono" "${common[@]}" --logs "$b/$1/metal"
DYLD_LIBRARY_PATH=/opt/homebrew/lib python3 -B parity/texture-async-mip-readback/headless_metal.py --editor "$vk" --mono "$vk" "${common[@]}" --logs "$b/$1/vulkan" --vulkan-icd "$b"/volume-vk/molten-vk/*/etc/vulkan/icd.d/MoltenVK_icd.json
