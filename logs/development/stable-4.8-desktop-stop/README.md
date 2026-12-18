# 4.8-stable · 前台或指针变化时停止窗口验收

基线 5c3787962，macOS。旧 OBSERVATION 正则接受两个状态为 false。使用模拟输出分别复现 GPU 判定与 LaunchServices 派发前未拒绝前台变化或指针变化（before.log，4 条失败）。修复后两项必须同时为 true。即使监控器退出 0，异常记录仍中止整组。保留两个捕获组供原有调用方使用。after.log 四个测试通过。

Swift 在启动前重采样，拒绝无效初值。运行期间采样变化后即使回到起点也判失败，停止直接子进程。应用包等待唯一注册实例后再请求退出，竞争注册时禁止按路径终止应用。变化可能来自其他用户操作，不能据此归因。轮询无法证明采样间隔内没有移动。

swift.log 为状态类型与三种无独立桌面声明的拒绝验证，preflight.log 为四个保护构建的检查和缺标记拒绝，共 28 次 child_started=false。仅单一控制台登录，未运行系统窗口。需在独立图形会话验证真实焦点和指针变化、注册延迟、超时与子进程清理。未重跑产品导出，未改动 Kotlin 绑定。

```sh
python3 -B -m unittest parity.test_window_mips -v
b=binding/build/desktop-stop
mkdir -p "$b"
xcrun swiftc -module-cache-path "$b/cache" parity/macos-passive/watch.swift -o "$b/watch"
python3 -B parity/macos-passive/test_observation.py "$b/watch"
python3 -B parity/macos-passive/preflight.py "$b/watch" binding/build/metal-dec18/passive/roundtrip/removal/engine/bin
```
