# macOS 启动预检与裁剪悬停

基线 e231b1ab5。仅测试显式启用的可选构建。旧版 metal_profile.py 漏掉 macos-passive-startup，且鼠标穿透标志原先要等事件泵处理。现在显示前设置并确认原生穿透，禁止撤销无焦点和穿透标志，阻止鼠标约束与回绕，原生警告框和意外 key 通知改为报错退出。此处未证明前次激活的根因，也不能保证 AppKit 绝不激活。

从 6b1d9928d 运行 parity/metal_profile.py ENGINE OUTPUT --editor-preview --interactions --local-device --button-shortcuts --control-hover --word-hover，应用后与源码 diff 逐字节核对。BUILD_NAME=kotlin_passive，scons platform=macos arch=arm64 metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j6，普通与 Mono 编辑器、两种非 Mono 模板。首次普通编辑器未带源码后缀，恢复锁定源码 Git 元数据后重编。四份 --headless --version 均核对。

xcrun swiftc parity/macos-passive/watch.swift -o WATCH。执行 python3 -B parity/macos-passive/preflight.py WATCH BIN，逐一删除四种标记的负例和四个构建各六项。20 次拒绝、8 次允许，均仅预检，不启动子程序。标记检查仅表示构建兼容。

python3 -B parity/clip-hover/headless.py BIN OFFICIAL_MONO_APP LOGS。120 帧截断反例见 frame-cutoff.log，移除帧限制，保留 120 秒进程超时。官方与保护构建双语言双线程模式均通过五个状态和实例释放。仅有一个图形登录会话，未运行可见窗口，12 组真实窗口验收仍待独立会话。归档复核用 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。
