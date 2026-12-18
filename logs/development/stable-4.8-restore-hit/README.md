# P0-09 · 静止指针下恢复接收区

2026-12-19，基线 565ac5b73。旧驱动只在撤销裁剪或重新启用接收之前取图。现保留原帧，在不补发移动事件的情况下，恢复后等两帧，于源窗口释放之前再取图。要求拖动仍在进行，父控件不裁剪，接收控件仍属于原窗口且过滤模式为 STOP。窗口点 (90,60) 对应控件内 (70,40)，最终只投递一次。16 张图对应 14 种情形。

- restore 裁剪时绿色区横向 [20,50)，恢复后 [20,120)。落点由区外变成区内。
- reenable 前后图像相同，按控件过滤模式、回调次数和实际投递判断恢复。仅有像素相同不能证明可接收。
- 编辑器离屏对照使用保留旧投递行为的设备构建。首次误用已修正的 Metal 编辑器跑旧行为预期，clip、shift_out、ignore 三项因正确取消而失败，保留 first.log。随后使用原对照构建；修正版在双档包中独立核对，仍要求这三项取消。
- 官方签名引擎与 .NET 无头各 19 条嵌入投递相同，均复现已知误投及失焦残留。未修改官方二进制。独立桌面未配置，未运行原生窗口，不声称系统合成、实体鼠标或失焦问题已解决。

## 复跑

在仓库根执行。依赖与[线程归属对照](../stable-4.8-mip-owner/README.md)相同，沿用该批官方双档导出清单核对绑定。输出目录需为空，control.sh 的参数是设备构建目录下的新目录名。

```sh
e=logs/development/stable-4.8-restore-hit
zsh "$e/control.sh" restore-hit2
zsh "$e/run.sh"
python3 -B parity/clip-hover/window_pair.py --official-only --official-mono-app "$PWD/binding/build/stable-run-1797348022/managed/editor/Godot_mono.app" --logs binding/build/metal-dec18/restore-official1
python3 -B parity/clip-hover/test_guard.py
python3 -B "$e/verify.py"
```

编辑器和双档包两条离屏链均退出 0，各核对 128 张图、256 份快照。回放拒绝 48 条缺记录、局部落点偏移或帧匹配失败的轨迹。对照官方两语言各退出 0。
