# 4.8-stable 末级读回检查

官方 macOS arm64 普通版在空项目执行 `Godot --headless --render-thread MODE --path PROJECT --script ABSOLUTE_PATH/tail_control.gd`。safe 与 separate 均在创建局部设备时退出 2，未执行 GPU 读回。verify.py 的合成序列只测试日志解析。

新探针检查两份 176304 字节纹理的初始值、每轮更新后和异步回调完成后的同步内容。需在独立图形会话复跑官方引擎并核对八轮 SYNC 和 TAIL。此前六份离屏记录沿用当时脚本，不能证明新检查通过。
