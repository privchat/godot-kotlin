# P0-12 · 点击及拖放后主画面检查

基线 094b938e8。双语输入与 LaunchServices 导出验收共用检查。检查本次进程的唯一 MOUSE_FRAME 保存记录、PNG 完整性和尺寸，并抽查 mouse_probe.gd 中三个蓝色控件各自的内部与四边外侧。没有本次截图时不能借用日志目录中的旧文件。目标为 960×540 或等比双倍像素。其他尺寸需复核缩放后再支持。

运行 python3 -B parity/test_mouse_frame.py 和 python3 -B parity/test_window_mips.py。历史 beta2 Debug、Release 图像及其合成双倍尺寸对照通过。各拒绝缺图、缺标记、重复标记、错误尺寸、保存失败、截断、空白、三种单控件缺失、横移、纵移及间隙填满共 13 项。窗口保护等 13 项测试通过。输入与脚本摘要见 checks.log。

尚未启动原生窗口。独立桌面需用官方 stable 重跑 Kotlin、C# 及两档导出并核对实际画面。当前仅一个共享控制台。沙箱内 security find-identity -v -p codesigning 返回零有效身份，gh auth status 退出 1，无法确认发行签名和远端 CI。公证仍需可用凭据。
