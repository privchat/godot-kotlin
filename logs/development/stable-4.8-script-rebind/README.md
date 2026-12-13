# 4.8-stable · 同一攻击按钮跨脚本换绑

2026-12-14，macOS arm64，Apple M3 Max。被测绑定来自 main 的 aacf01a35，与[无头对照](../stable-4.8-cross-script/README.md)的 Debug 库哈希相同。两个后台编辑器的 SHA-256 与[快捷键批次](../stable-4.8-button-shortcut-tooltip/pair.json)的 after 版本相同，均从 6b1d9928d 构建。官方原版只做无头信号对照。以下窗口采用可选后台引擎，事件仅进入 Godot 输入队列，不驱动实体鼠标。

## 结果

官方普通版 Kotlin 与官方 .NET C# 各通过一次无头对照。后台窗口覆盖两种语言 × Metal Mobile / Forward+ × safe / separate，共八次，退出码均为 0。每次先点按钮外部确认没有触发，再点击同一个 Button 五次。按钮通过真实节点路径调用 CrossActor，按 CrossTarget 借用 CrossHeir。色块由实际调用返回值、节点存在状态和命中计数决定。

| 操作 | 结果 | 状态区 |
|---|---|---|
| 首次点击 | 攻击值 15，命中 1 | 绿 |
| 再次点击 | 攻击值 15，命中 2 | 黄 |
| 同节点改挂不兼容脚本 | 查找失败 | 红 |
| 挂回派生脚本，写入 24 | 新计数从 0 到 1，攻击值 24 | 蓝 |
| 释放目标后再次点击 | 缺失节点，无旧结果 | 黑 |

40 张 480×260 PNG，按后端、阶段跨语言和线程模式逐张哈希一致。独立核对每张 160×128 状态区全部像素，共 819,200 个。Kotlin 每次创建和销毁各 4 个脚本实例，无创建失败。两端检查场景节点失效。此处验证画面反馈和脚本生命周期，不涵盖实体鼠标、发行包或 C# 托管对象 GC 时机。

第一轮四步检查和第二轮五步检查均遇到桌面变化，原始失败记录保留于归档 ui1、ui2。最终批次等待前台和指针稳定一秒后才启动窗口，运行中每约 25 ms 采样并检查结束状态，监测应用激活通知。八次均无激活、前台或指针变化、超时和重试。此项只证明监测覆盖的状态。签名、公证及远端 CI 条件见[前次预检](../stable-4.8-cross-script/README.md)。

[对照结果](result.json) · [截图和日志](evidence.zip)

## 复跑

在仓库根目录使用上述后台引擎和官方 .NET 应用，输出目录须尚不存在。离线核查使用 Pillow。

```sh
python3 -B parity/script-rebind/run.py --engine "$ordinary" --mono "$mono" --official-mono-app "$official" --logs "$out"
python3 -B parity/script-rebind/verify.py logs/development/stable-4.8-script-rebind
```
