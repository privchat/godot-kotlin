# P0-09 · 静止指针下的镜像接收区

2026-12-19，基线 97ea40028。无头输入只发往 SubViewport 及嵌入窗口。父控件旋转 90°，指针保持不动，接收控件在拖动开始后沿 X 轴翻转。分别验证变换逆算点、拖动中状态、释放次数、投递参数和清理。

| 用例 | 控件局部点 | 官方 4.8-stable 两语言 | 保护构建两语言 |
|---|---|---|---|
| 中心翻转 | (24.5,14.5) | 投递 (24,14) | 同左 |
| 原点翻转 | (-75.5,14.5) | 误投 (-75,14) | 取消，无第二次询问 |
| 原点翻转后恢复中心 | (24.5,14.5) | 投递 (24,14) | 同左 |

两种线程模式、两个版本、两语言的 8 次编辑器实跑各 36 行。回放拒绝 56 个缺行和清理异常样例。每次 Kotlin 脚本计数中创建、释放各 108，无存活实例、待释放或持有残留。未修改官方引擎。此结果只证明官方两语言行为一致及已有保护构建覆盖该反例。

重新导出离屏 Metal 和 MoltenVK 两档包，沿用[上批官方导出清单](../stable-4.8-reified-index/README.md)核对绑定摘要和 UUID。两种线程共 8 次各 36 行与保护版 C# 编辑器逐行相同。另核对 128 张接收区 PNG 和 256 个快照，参考图来自[恢复接收区](../stable-4.8-restore-hit/README.md)，不作为镜像用例的截图证据。无独立桌面，未测原生窗口或实体鼠标。

在仓库根运行，重跑导出时改用新的输出目录名。最后两条只回放本批归档。

```sh
b=binding/build/metal-dec18
e=logs/development/stable-4.8-mirror
python3 -B parity/clip-hover/headless.py --virtual-only "$b/passive/roundtrip/removal/engine/bin" binding/build/stable-run-1797348022/managed/editor/Godot_mono.app "$b/mirror1"
zsh "$e/run.sh"
python3 -B "$e/verify.py"
python3 -B parity/clip-hover/verify_packed.py "$e" --restored --mirror
```
