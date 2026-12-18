# P0-09 · 跨窗口镜像接收区

2026-12-19，基线 6fe845e8a。原生窗口驱动和双档离屏驱动新增三个场景、四个画面。指针始终停在接收窗口 (90,60)，事件通过视口注入。源窗口保留捕获直到释放。

| 操作 | 绿色区域横向范围 | 局部点 | 官方 4.8-stable 两语言 | 保护构建两语言 |
|---|---|---|---|---|
| 绕中心翻转 | [20,120) | (30,40) | 投递一次 | 投递一次 |
| 绕原点翻转 | [0,20) | (-70,40) | 错误投递 | 取消 |
| 绕原点翻转后恢复中心 | [0,20) → [20,120) | (-70,40) → (30,40) | 投递一次 | 投递一次 |

官方签名应用两语言无头 22 项记录一致，仍复现负坐标误投及独立失焦反例。另跑两版本、两语言、两线程组合共 8 次。未修改官方二进制。

首次离屏运行 first.log 中四张镜像图失败。原遮罩取控件矩形，不能反映负缩放后原点位于右边界。现用完整变换投影局部矩形，再与视口相交。独立按预期矩形计算 RGBA 摘要，每帧故意损坏一个像素验证拒绝。Metal、MoltenVK 离屏编辑器合计 160 帧、320 份快照。重新导出的两档保护包共 160 张 PNG 与 C# 参考逐字节相同，320 份快照及 8 组各 55 条纹理检查通过。沿用 [官方绑定清单](../stable-4.8-reified-index/README.md)核对库摘要与 UUID。

当前无独立桌面。未验证原生窗口实际显示、系统焦点或实体指针。独立桌面须运行 window_pair.py 原生链，核对 21 个投递场景、20 张截图及捕获释放。离屏图由 GPU 按实际控件范围绘制，不是系统截图。

从仓库根复跑，重跑时换用空输出目录，run.sh 内也需更换输出名称。最后两条可直接回放。

```sh
e=logs/development/stable-4.8-mirror-window
b=binding/build/metal-dec18
app="$PWD/binding/build/stable-run-1797348022/managed/editor/Godot_mono.app"
python3 -B parity/clip-hover/headless.py --window-only "$b/passive/roundtrip/removal/engine/bin" "$app" "$b/wmirror1"
python3 -B parity/clip-hover/window_pair.py --official-only --official-mono-app "$app" --logs "$b/wmirror-official1"
zsh "$e/control.sh" wmirror-gpu2
zsh "$e/run.sh"
python3 -B "$e/verify.py"
python3 -B parity/clip-hover/verify_packed.py "$e" --restored --mirror --window-mirror
```
