# 音频播放器参数 C# 对照

锁定 beta3 的普通版和 .NET 版使用 Dummy 音频驱动。AudioStreamPlayer、AudioStreamPlayer2D 和 AudioStreamPlayer3D 都从实际参数属性把值传给脚本的播放回调。正例包含 Long 精确边界、实数、布尔值、Unicode、空值和未知参数保全。两端四行行为输出逐字一致，均退出 0。实际卸下脚本及测试托管保留后验证资源释放，Kotlin 六个实例成对创建及销毁。

回放使用官方 AudioStreamGeneratorPlayback 混合器。归档保留早期直接使用 AudioStreamPlayback 时两版均要求实现原始音频缓冲区回调的日志。自定义混合输出和回调线程安全仍需独立验收。
