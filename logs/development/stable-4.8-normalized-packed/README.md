# 4.8-stable · 归一化纹理双档包复验

2026-12-18，基线 a10b1e11b 与本批驱动。Apple M3 Max。保留工作区已有 debug_store.kt 空白差异。未启动系统窗口，未移动指针。

## 实测结果

- 官方 macOS 模板 Debug、Release 各 65 场景通过。首次 Debug 发现旧 Release 记录，重导 Release 和 Debug 后两份报告交叉比对通过。PCK 摘要一致，绑定 UUID 不同。
- 本地修正模板 Metal、MoltenVK × Debug、Release × safe、separate，归一化 8 × 24 项、整数 8 × 36 项通过。同后端本地 Mono 编辑器分别对照 96、144 项。逐包检查加载 UUID 与官方导出绑定摘要、旧快照、层拒绝、实例释放和退出。官方模板没有执行离屏 GPU 专项。
- 另通过 8 × 55 项传输检查、112 张嵌入窗口接收区图像与 224 份快照。图像逐字节对照此前归档的 C# 图像。没有覆盖原生窗口显示或实体输入。

## 环境限制

[预检](preflight.txt)只有一个控制台登录。有效签名身份为零，notarytool 报钥匙串没有 godot-kotlin 配置，gh 未登录。继续等待独立图形会话、Developer ID Application 身份及私钥、公证凭据和 Actions 读取权限。本地临时签名不证明发行签名通过。未运行全量 CI。

## 复验

从根目录用 zsh 运行。使用[上轮 Debug 绑定](../stable-4.8-normalized/README.md)、[修正模板](../stable-4.8-source-exit/README.md)及已解包的官方 .NET 应用。若重跑，更换日志输出目录。归档目录执行 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。

```sh
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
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
 python3 -Bu parity/texture-async-mip-readback/export_metal.py --integer --clip-drag --debug "$bin/godot.macos.template_debug.arm64" --release "$bin/godot.macos.template_release.arm64" --mono "$mono" --official-mono-app "$app" --logs "$b/norm-packed/$backend" "${extra[@]}" >"$b/norm-$backend.log" 2>&1
 tail -3 "$b/norm-$backend.log"
done
```
