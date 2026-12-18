# 2026-12-18 · 窗口投递与接收坐标

基线 71e6e57d7。当前只有一个控制台登录，未开启真实窗口。原生测试的所有子窗口在挂入前设置 unfocusable，仍须独立图形会话和被动窗口监控。运行脚本先检查官方无头基线，原生阶段额外检查 18 条主目标、6 条备用接收方、6 条坐标和 Kotlin 42 个实例释放。禁止把合成日志当成原生结果。

在仓库根执行以下命令，退出均为 0。

```sh
python3 -Bu parity/clip-hover/window_pair.py --official-only --official-mono-app ../godot-kotlin-csharp-work/editor/Godot_mono.app --logs binding/build/route-control-dec18
python3 -B parity/clip-hover/test_guard.py -v
python3 -B parity/clip-hover/verify_packed.py logs/development/stable-4.8-evaluator-owners
```

- 本轮新运行官方 4.8-stable Kotlin 与 C# 嵌入窗口，各 19 条投递，含仅限嵌入窗口的失焦测试。官方旧命中行为按反例核实，未改变官方运行时。
- 回放[双档离屏证据](../stable-4.8-evaluator-owners/README.md)和[C# 图像](../stable-4.8-route-pixels/README.md)。两后端、两线程模式，112 张图像与 224 次快照核对通过。官方行为与修正模板在 clip、shift_out、ignore 的投递预期不同。新增独立检查接收窗口坐标、控件局部坐标、备用目标结果、损坏像素拒绝和调用顺序。
- guard.log 的原生格式测试拼接已有嵌入及离屏记录，逐行删除、落点偏移、匹配失败和少释放一次均被拒绝。未验证真实系统窗口显示、焦点或物理指针。
