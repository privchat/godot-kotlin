# Godot 4.8-stable MovieWriter 项目设置过滤项

在 Apple M3 Max 的真实后台编辑器窗口验证了「项目设置 → 常规 → Movie Writer → Movie File」的 Godot 保存对话框。两份引擎都使用锁定的 4.8-stable 源码、被动窗口补丁及脚本录制补丁。旧构建复现注册后扩展名缺失，修复版在每次打开项目设置时重新生成属性提示。

| 阶段 | 旧构建 | 修复版 |
|---|---|---|
| 首次打开 | AVI、OGV、PNG | AVI、OGV、PNG |
| 注册返回重复扩展名的录制器后重开 | AVI、OGV、PNG | AVI、KCAP、OGV、PNG |
| 释放录制器后重开 | AVI、OGV、PNG | AVI、OGV、PNG |
| 探针退出码 | 1，命中预期回归 | 0 |

探针用进程内快捷键打开原生项目设置入口，经实际属性按钮回调打开 Godot 对话框，读取可见对话框的过滤项并保存窗口纹理。修复版中的首帧与释放后截图 SHA-256 相同，注册帧不同。两次运行均使用 Metal Forward Mobile，监视器观察到应用始终未激活，前台应用和物理指针未变。

这个专项通过通用脚本验证编辑器入口，测量窗口关闭后重开的刷新。Kotlin 和 C# 的录制生命周期与输出由上一批真实 Metal 测试覆盖。官方未修改引擎仍待上游修复后复验。 [双语录像对照](../stable-4.8-script-movie-writer/README.md)

复验时使用带被动窗口和指针补丁的同源构建。旧构建应用脚本录制补丁，修复版再叠加过滤项补丁。

```sh
python3 -B parity/movie-writer-editor-filters/run.py \
  --before /path/to/before/godot.macos.editor.arm64 \
  --after /path/to/after/godot.macos.editor.arm64 \
  --logs /tmp/movie-filter-qualification
```

[构建日志](build.log) · [运行清单](result.json) · [原始日志与窗口截图](windows.zip) · [过滤项补丁](../../../patches/godot-4.8-stable/movie-writer-editor-filters.patch)
