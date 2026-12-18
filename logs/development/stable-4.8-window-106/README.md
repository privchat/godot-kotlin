# 4.8-stable · 原生窗口及 LaunchServices 纹理检查范围

基线 f18433222。窗口双语探针、LaunchServices 计算探针与离屏驱动现在共同要求 13 条基础、33 条扩展、36 条整数及 24 条归一化纹理结果。归档的 82 项旧合同保持可回放。当前仅一个控制台登录，未运行原生窗口或 LaunchServices。

Apple M3 Max 本地 6b1d9928d 离屏构建，每组 Kotlin/C# × safe/separate 各 106 条逐行对照。修正 Metal 与 MoltenVK 合计 848 条符合预期。未修正 Metal 另核 424 条，非方形末级异步错误按反例验证。12 次无设备对照包括官方普通版、官方 .NET 及禁用本地设备的构建。共 24 次退出码 0。归档复核拒绝归一化记录替换、缺失、重复或错误结果。guard.log 为 3 项窗口保护与脚本生成单测。

沿用[双档包](../stable-4.8-normalized-packed/README.md)环境，zsh 在仓库根执行，确保输出路径未占用。归档目录运行 python3 -B verify.py 与 shasum -a 256 -c SHA256SUMS。

```sh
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
 python3 -Bu parity/texture-async-mip-readback/headless_metal.py --editor "$editor" --mono "$mono" --official "$PWD/tools/Godot.app/Contents/MacOS/Godot" --official-mono-app "$app" --logs "$b/combined106-$v" "${extra[@]}"
done
```
