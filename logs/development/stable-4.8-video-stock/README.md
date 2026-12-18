# 官方 4.8-stable 无头视频生命周期与离屏 Metal 复验

基线 0bc891862。[日志、导出清单及帧](runs.zip) 含三组独立记录。video-stock2 的官方 .NET 无头进程退出 0，但首帧像素为透明零，外层像素检查失败。对应引擎 servers/rendering/dummy/storage/texture_storage.h 的 texture_2d_update 为空实现，不能以此证明像素正确。

video-stock3 使用官方 .NET 和原版 macOS arm64 Debug、Release 模板。测试包移开源项目后运行。三者均退出 0，Godot 解码 Theora 后经脚本回调交给第二个播放器。0.35、1.35、约 2.367 秒累计收到 5、17、29 次纹理 changed，分别暂停三帧，位置和更新计数不变，恢复后仅结束一次，解绑后两端纹理为空。两包清理计数归零。此路径不判定像素。

theora4 使用同源本地离屏 Metal 引擎，另验暂停期间像素不变与清空。双渲染器、两种线程下 C# 与双档包共 12 次退出 0，156 帧通过。原生桌面显示和真实音频仍待验。

在仓库根目录使用未占用的日志目录运行。verify.py 只读归档。
```sh
b=binding/build/race-proof
python3 -B parity/check_touch_exports.py --video --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/video-stock3"
python3 -B parity/check_touch_exports.py --video --canvas-bin "$b/engine/bin" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/theora4"
python3 -B logs/development/stable-4.8-video-stock/verify.py
```
