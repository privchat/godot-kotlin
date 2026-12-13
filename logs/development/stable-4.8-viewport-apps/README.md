# 4.8-stable 导出应用的离屏纹理与内存压力

## GPU 与应用

2026-12-13，Apple M3 Max。官方普通版与官方 .NET 版 6b1d9928d 运行无头控制组。图形组使用同源可选后台窗口引擎和配套模板，沿用[上轮构建](../stable-4.8-button-shortcut-tooltip/README.md)。应用通过 LaunchServices 启动，使用包内场景路由。每组均验证设备、渲染器、线程参数、退出码、资源清理、应用未激活、前台应用和指针位置不变。

| 后端与渲染线程 | Kotlin 编辑器运行 | C# 编辑器运行 | Debug 包 | Release 包 |
|---|---:|---:|---:|---:|
| Mobile 安全 | 8 | 8 | 8 | 8 |
| Mobile 独立 | 8 | 8 | 8 | 8 |
| Forward+ 安全 | 8 | 8 | 8 | 8 |
| Forward+ 独立 | 8 | 8 | 8 | 8 |

每格为完整比对通过的帧数。一个 SubViewport 同时驱动 Sprite2D 与 HUD。按红帧、冻结、刷新绿帧、放大蓝帧、保留、清屏、恢复黄帧、解绑排序。用独立构造的 RGB 画布核对每幅 960×540 的全部像素，精灵从 32×24 变到 48×36，HUD 维持 64×48。对照原始帧摘要与 PNG 哈希，共 66,355,200 个像素。两个导出档的 PCK 相同，UUID 各自独立。独立线程仍有引擎的实验性功能提示。

前三轮因外部指针位置或前台应用变化未通过，分别保留在 apps-first、apps-second、apps-third。前两轮还运行快捷键提示，最终 apps 只使用 --viewport-target 及默认点击拖拽检查。仅当应用未激活、行为及清理与参考一致、无错误且桌面状态变化时才间隔重试。未用实体指针注入。桌面操作手感和正式签名包待验。

## 官方压力场景

八步无头首跑在第 4 步 S-g 测得 9392 KiB 增量。六次独立冷进程中五次超出 8192 KiB，期间每轮单独的 400 次调用没有持续增长。9b38a3e8b 将首次装载与重复工作负载分开记录。每批用新实例，保留连接、销毁、静态内存、400 次循环 1024 KiB 限制和所有权检查，另检查释放两个宿主后的零计数。8192 KiB 整批上限应用于第二批，首批 RSS 单独报告。六次复测全部退出 0，第二批最高增长 288 KiB。此项只验证稳态，未消除或限制首次加载开销。完整回归结果独立记录。

## 复核

[实测摘要](result.json) · [日志、失败尝试和原图](evidence.zip)。归档 preflight.log 记录有效签名身份为 0、公证配置 godot-kotlin 查询退出 69、gh 认证检查退出 1。需 Developer ID Application、公证凭据和对应私有仓库 Actions 的读取权限。

```sh
e=logs/development/stable-4.8-viewport-apps
(cd "$e" && shasum -a 256 -c SHA256SUMS)
d=$(mktemp -d)
unzip -q "$e/evidence.zip" -d "$d"
# 使用已安装 Pillow 的 Python
python3 -B parity/viewport-render-target/verify.py "$d"
```

重新生成参考和应用证据时，work 为新的空目录，engine 和 mono_engine 为同一组合的普通和 .NET 可执行文件，mono 为官方 .NET 应用目录。

```sh
for method in mobile forward_plus; do
  for mode in safe separate; do
    python3 -B parity/macos_video_reference.py --engine "$engine" --mono-engine "$mono_engine" --official-mono-app "$mono" --case viewport-target --renderer "$method" --render-thread "$mode" --logs "$work/ref-$method-$mode" || exit 1
  done
done
python3 -B parity/macos_launchservices.py --debug-engine "$debug" --release-engine "$release" --viewport-target "$work" --logs "$work/apps"
python3 -B parity/viewport-render-target/verify.py "$work"
```

第 4 步[原位置复测](stress-retest.log)冷批 RSS 增量 9248 KiB、稳态 400 KiB，待释放为零，退出 0。此记录只判定该场景。
