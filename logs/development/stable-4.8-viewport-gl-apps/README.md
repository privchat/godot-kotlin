# Godot 4.8-stable · Compatibility 双档应用和交互

2026-12-14，基线 a262a3d07，macOS arm64，Apple M3 Max。原应用驱动固定请求 Metal。新增 --viewport-compatibility，要求模板实际报告 OpenGL API 和 Compatibility。沿用同源被动构建，未修改引擎与绑定。

## 实测

- 新跑 OpenGL 独立线程双语参考，官方 6b1d9928d 普通版和 .NET 版无头核对绑定与释放，同源被动图形版读回 14 帧。首次 C# 观察到前台应用变化，first-ref 保留但不计通过。其余五组双语参考从[上一轮归档](../stable-4.8-viewport-switch/README.md)逐文件比对后复用。
- 用同一组被动模板重新导出 Debug、Release。LaunchServices 分别启动 Metal Mobile、Forward+ 和 OpenGL Compatibility，每种都验安全及独立渲染线程，12 次应用视口运行共 168 帧。加上双语参考 168 帧，共 336 帧、174,182,400 像素。Metal 逐像素核对 RGB，OpenGL 核对 RGBA。所有帧与独立构造的预期画面相同。独立线程仍属实验功能。
- 另有 8 次应用输入运行，两种构建分别测试 Metal 两后端默认线程和 OpenGL 两种线程模式。均通过进程内单击、拖放、焦点路由、触控、同名菜单重排及选择。输入和菜单截图在同配置两档间逐文件一致。核查窗口未激活、前台及指针不变，回调平衡、清理计数为零。没有验收实体键鼠或触屏。
- 两档各排除 429 个 Kotlin 源文件，部署摘要和库 UUID 分别与[官方无头导出](../stable-4.8-inspector-single/README.md)一致。两档专项包 PCK 相同，包含额外验收场景。临时签名检查通过。有效签名身份 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证退出 1。正式发行仍需 Developer ID Application、有效公证配置，以及查看私有仓库 Apple Silicon CI 的 Actions 权限。

[结果与输入摘要](result.json) · [原始截图、启动与退出记录](evidence.zip)

## 离线复核

使用装有 Pillow 的 Python。negative.py 只修改临时副本，验证驱动错配、释放计数异常、指针变化、键盘失败与旧视口销毁帧缺失都会被拒绝。

```sh
e=logs/development/stable-4.8-viewport-gl-apps
(cd "$e" && shasum -a 256 -c SHA256SUMS)
d=$(mktemp -d)
unzip -q "$e/evidence.zip" -d "$d"
python3 -B parity/viewport-render-target/verify.py --require-compatibility "$d"
python3 -B "$d/negative.py"
```

## 重跑

work 使用空目录。engine、mono_engine、debug、release 分别指向同源被动普通版、.NET 版及两档被动模板。mono 指向锁定的官方 .NET 应用。

```sh
for method in mobile forward_plus gl_compatibility; do
  for mode in safe separate; do
    python3 -B parity/macos_video_reference.py --engine "$engine" --mono-engine "$mono_engine" --official-mono-app "$mono" --case viewport-target --renderer "$method" --render-thread "$mode" --logs "$work/ref-$method-$mode" || exit 1
  done
done
GODOT_KOTLIN_WAIT_QUIET=1 python3 -B parity/macos_launchservices.py --debug-engine "$debug" --release-engine "$release" --viewport-target "$work" --viewport-compatibility --logs "$work/apps"
python3 -B parity/viewport-render-target/verify.py --require-compatibility "$work"
```
