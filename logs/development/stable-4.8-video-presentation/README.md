# 视频与前景控件合成

基线 bd29a52d0。[运行记录与 PNG](runs.zip)。同一驱动将 32×16 解码子视口以最近邻放大到 320×160，放置在 960×540 红底画布的 (320,190)。绿色前景控件从 (400,330) 起覆盖视频下缘并延伸至背景。三段暂停和解绑后分别读取整幅图。校验器按独立的矩形坐标生成期望像素，解绑后视频区域须露出底色，前景仍在。

本地离屏 Metal 使用额外的 SubViewport。受监控窗口路径将同一 CanvasLayer 挂入根视口，要求 root=true 并读取根视口纹理。共享桌面未启动窗口，尚无原生窗口证据。根视口读回也不能代替操作系统最终呈现检查。

在仓库根目录使用空日志路径复跑。verify.py 只读归档。
```sh
b=binding/build/race-proof
python3 -B parity/check_touch_exports.py --video --canvas-bin "$b/engine/bin" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/present2"
python3 -B logs/development/stable-4.8-video-cross/stock.py "$b/present2"
python3 -B logs/development/stable-4.8-video-presentation/verify.py
```

官方普通版和 .NET 无头七事件一致。本地 Metal 的 C#、Kotlin Debug 与 Release 各跑 Mobile、Forward+ × safe、separate，共 12 次退出 0。每次 17 帧，合计 204 帧含 48 张合成图。离线复验拒绝 48 个遮挡、边缘或残帧异常、12 次将离屏冒充根视口、144 个片源异常及 6 种事件交换。

发布预检复核 security find-identity -v -p codesigning 返回 0 valid identities found，gh auth status 退出 1。缺 Developer ID Application 身份，公证未验证。缺私有 Actions 访问凭据，未核对远端任务。
