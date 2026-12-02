# 音视频播放位置的有限值

官方 Godot 4.8-beta3 无头运行两个公开入口。音频通过 AudioStreamPlayback.get_playback_position 查询，视频由 VideoStreamPlayer 挂载独立 VideoStream 和 VideoStreamPlayback 后通过 get_stream_position 查询。

正负无穷和 NaN 在基线全部透传。修复后六组查询均返回引擎默认的 0，随后合法位置仍可读取。两种语言的合法 seek、长度、卸载和三个实例释放均通过。探针没有开始播放，也没有进行窗口或设备验收。基线使用上一批干净构建且源树对应路径和工具锁相同的绑定。

[原始日志、退出码和摘要](manifest.json)
