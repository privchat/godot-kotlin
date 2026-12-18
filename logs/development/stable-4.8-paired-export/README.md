# Godot 4.8-stable · 包内拖放与双语纹理对照

2026-12-18，基于 66b4f49eb。官方编辑器导出临时验收项目，Apple M3 Max 以本地离屏模板运行。C# 用对应后端的本地 Mono 编辑器运行。没有启动系统窗口或移动鼠标。包内比较原先仅将 33 项扩展纹理与 C# 对齐，本次加入 13 项基础纹理和精确字节数。每组再比 8 对传输与 1 条复用汇总（12 份快照）。

首次 Metal Debug 用未修正拖放的离屏模板，接收窗口缩小后仍收到 payload，坐标 (75,14)。进程正常退出，验收按预期失败。保留 metal.log 和 metal/。改用[已修正模板](../stable-4.8-packed-clip/README.md)，并在[MoltenVK 构建](../stable-4.8-vulkan-local/README.md)副本追加 control-clip-drop.patch，按原参数重编两个模板。没有替换官方程序，也没有修改断言。

Metal 与 MoltenVK 各 Debug、Release × safe、separate。8 组各 55 行与 C# 一致，另核对计算、跨队列绘制、240 条控件拖放路径、8 次在途退出、4 次无设备对照。四个包 PCK SHA-256 相同，均排除 429 个 Kotlin 源文件。每组拖放创建及释放 90 个实例，退出存活数为零。仅覆盖嵌入窗口和离屏设备。临时导出包用于验收，非发行包。

按后端分别指定模板目录 BIN、对应 Mono 编辑器 MONO、官方 .NET 应用 APP、新目录 OUT。Vulkan 另加 --vulkan-icd 和本地 loader 环境，见上方 MoltenVK 构建说明。

```sh
python3 -B parity/texture-async-mip-readback/export_metal.py --clip-drag \
  --debug "$BIN/godot.macos.template_debug.arm64" --release "$BIN/godot.macos.template_release.arm64" \
  --mono "$MONO" --official-mono-app "$APP" --logs "$OUT"
```

归档目录执行 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。preflight.txt 首行为 console 登录数。可用签名身份为零，公证配置 godot-kotlin 查询退出 69，gh auth status 退出 1。需要独立桌面、Developer ID Application 私钥及证书、有效公证配置和 Actions 读取授权。未验收公证或远端 CI。
