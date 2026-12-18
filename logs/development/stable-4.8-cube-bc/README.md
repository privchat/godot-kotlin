# BC1–BC7 立方体逐面读回

2026-12-19，在 3964debf0 已实现的逐面读回上增加压缩格式实测和窗口验收检查。绑定代码未变，沿用[同一构建的官方双档导出清单和拖放基准](../stable-4.8-cube-faces/README.md)，按 UUID 与部署摘要核对新导出的离屏包。没有重新编译 Kotlin 库。

16 种格式包括 BC1 RGB/RGBA、BC2、BC3、BC7 的 UNORM 和 SRGB，BC4、BC5 的 UNORM 和 SNORM，以及 BC6H 的 UFLOAT 和 SFLOAT。每种均检查六面贴图和十二面数组。16、8、4、2、1 五级的压缩块数分别为 16、4、1、1、1。每面 BC1 和 BC4 共 184 字节，其余共 368 字节。每面初始数据不同，只更新第 0 或第 6 面。C# 以同步读回核对，Kotlin 同时检查同步与逐级暂存结果、旧快照、不相关面、越界拒绝和释放。只验传输字节，不推断采样或颜色空间转换。

Metal 和 MoltenVK 的 safe、separate 各运行 Kotlin、C# 编辑器及包对照（C# 参考、Debug、Release），两后端共 20 次设备运行，640 个压缩用例。8 次无设备对照未产生 GPU 成功标志。另跑 Metal 组合场景 4 次，每次按预期退出 1，拒绝无显示器的截图并清理 19 个实例，外层验收退出 0。回放还核对 128 张接收区图、256 份快照以及旧版仅含 RGBA8 的两份记录被拒绝。

实际设备为同一 Apple GPU，使用本地离屏修正模板和 Mono 编辑器。官方无头版本只验证无设备路径。独立桌面未配置，官方原生窗口、跨物理设备、XR 均未验证。

从仓库根复跑，使用新输出目录。最后一条仅回放归档。

```sh
e=logs/development/stable-4.8-cube-bc
b=binding/build/metal-dec18
zsh "$e/control.sh" cubebc1-editor
zsh "$e/run.sh"
python3 -Bu parity/texture-async-mip-readback/bundle_control.py --capture "$b/passive/roundtrip/removal/engine/bin" "$b/cubebc1-control"
python3 -B "$e/verify.py"
```
