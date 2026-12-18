set -e
b=$PWD/binding/build/metal-dec18
app=$PWD/binding/build/stable-run-1797348022/managed/editor/Godot_mono.app
bin=$b/after
vk=$b/volume-vk/engine/bin/godot.macos.editor.arm64.mono
mkdir "$b/$1"
python3 -B parity/clip-hover/mask.py "$bin" "$bin-mono" "$app" "$b/$1/metal"
DYLD_LIBRARY_PATH=/opt/homebrew/lib python3 -B parity/clip-hover/mask.py "$vk" "$vk" "$app" "$b/$1/vulkan" "$b"/volume-vk/molten-vk/*/etc/vulkan/icd.d/MoltenVK_icd.json
