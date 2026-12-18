# P0-03 · 可空下标的双重上界与双档回归

基线 b83aa7328。跨文件内联 get 和 set 的 J? 分别使用 Number 或 CharSequence 加 Comparable<J>，两端 where 声明顺序相反。第二个下标返回 null。字符串用例在修改前的 Native 后端抛出 NoSuchElementException。修复前后两份源码逐字节相同。插件核对非空主上界与 Comparable 的自身类型参数，只支持上述两种组合，不推断任意交叉类型或星投影。

```sh
d=binding/build/bounded-null-index
python3 -Bu parity/debugger_board_modes.py bounded-text "$d/text"
python3 -Bu parity/debugger_board_modes.py bounded-number "$d/number"
python3 -Bu -c 'import dev; dev.build(); dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-bounded-index/verify.py
```

[源码、构建失败及远程断点日志](logs.zip)。官方 4.8.stable.official.6b1d9928d，60 组游戏和调试接收端均退出 0，480 次停点的栈、位置、局部变量、结果和副作用顺序核对通过。

[工程构建及部署记录](build.zip)和[包内执行日志](exports.log)。Debug、Release、Debug 顺序用于更新双向 UUID 对照。最终 [Debug](macos-export.json) 与 [Release](macos-release-export.json) 各 65 个场景通过，PCK 摘要一致，绑定库 UUID 不同，连接平衡，清理计数为零。保留已有 debug_store.kt 空白改动，构建前后两份源码 SHA-256 均为 36e92b5133033a5a1094238c7cd197d1ef47caf03d000904c2b398ce682237c0。未验证内联函数内部任意行设断、原生窗口、远端 CI 或发行签名。
