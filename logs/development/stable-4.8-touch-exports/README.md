# 触控映射 · 官方 4.8-stable macOS 双档导出

基线 284f4583e。使用锁定的官方 macOS 模板与项目 Kotlin/Native 动态库。临时项目加入两个测试场景和可选映射，导出后改名移开项目，从各自空目录启动包内可执行文件。未打开原生窗口。两档均排除 429 份 Kotlin 源码，映射脚本各打包一次，应用签名检查通过，动态库 UUID 不同且与各自部署版本一致。仅为本地签名检查。

| 每档无头运行 | 默认 | 挂载映射 |
|---|---|---|
| 双触点边缘 | 2/5，复现三种漏接 | 5/5 命中 |
| 缩放、旋转、取消、复用 | 七阶段通过 | 非整除尺寸开始，七阶段通过 |

八个进程均退出 0，事件序列与[官方 .NET 同输入归档](../stable-4.8-touch-mapped/README.md)逐行一致，七项清理计数均为零。默认漏接是预期反例。未验证物理触控、GPU 呈现、LaunchServices 启动或发行公证。报告与日志仅保留传入独立工作目录后的最终复跑。

在仓库根目录用 python3 -B parity/check_touch_exports.py --logs binding/build/new-touch-exports 复跑，输出目录须未创建。用 python3 -B logs/development/stable-4.8-touch-exports/verify.py 复核归档。
