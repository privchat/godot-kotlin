# 4.8-stable · Metal XR 可变着色率与多重采样

2026-12-14，main 起点 d96d55214，Apple M3 Max。本次扩展验收探针和校验器，未改产品库。窗口使用 Godot 6b1d9928d 的非激活构建与本地签名模板，[输入摘要](inputs.json)记录实际二进制。官方原版与 .NET 无头只对照接口行为。XR 接口由 Kotlin 和 C# 模拟，实际 GPU 路径为 Metal Mobile。

## 结果

- 两种渲染线程模式 safe、separate 分别实跑 Kotlin、C#、Debug 和 Release。双档导出退出 0，应用通过 LaunchServices 启动。计入的八个窗口均未激活，前台应用与指针位置保持不变。另一次 Kotlin 采集期间观察到桌面变化，已单独保留并重采，未计入。
- 同一视口顺序切换 2×、4×、关闭。每档分别检查停用可变着色率、全速、半速、空 RID 和恢复全速。全速与空 RID 均恢复该档基准，半速产生不同像素，关闭抗锯齿后恢复初始全速和半速画面。核对回调线程、禁用时零回调、资源释放及两路队列。
- [逐图复算](../../../parity/verify_xr_dual.py)从原始 PNG 解码后核对 RGBA 和日志摘要。320×180 基准图在 1×、2×、4× 分别有 0、790、792 个过渡像素。4× 的 137 亮度红绿像素分别为 3 和 1，离线校验初稿错误假定对称，已按 C# 原帧改正并复核全部入口。此分布只适用于归档设备。
- [原始窗口、导出与无头日志](windows.zip)和[复算结果](verified.log)覆盖 120 张新增帧及既有 408 张图。64 轮并行提交中 63 轮观察到两条队列的绘制阶段重叠，16 轮串行对照均无重叠。未验证跨物理设备或真机 XR。
- 本轮另复核[八步无头归档](../stable-4.8-main-ci/README.md)和[产品修复后双档及官方 C# 对照](../stable-4.8-inspector-unique/README.md)。两档各 65 个包内探针、36 对共享探针和 209 组专项通过。仍有 30 对已知输出差异。本轮未重新执行完整八步 CI。

## 阻碍

[Vulkan 主机查询](vulkan-host.log)与[沙箱查询](vulkan.log)均启用 portability enumeration，加载器报告找不到驱动，创建实例返回 -9，探针退出 77。需具备相应附件支持的 Vulkan 设备再跑真实渲染。[发布预检](preflight.log)有效签名身份 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证退出 1。仍需 Developer ID Application 证书和私钥、可用公证配置、私有仓库 Actions 读取权限。未确认远端 CI。

## 复核

窗口与导出使用[双队列命令](../stable-4.8-xr-dual/README.md#复核)及新的空输出目录。离线复核需 Pillow。

```sh
set -e
e=logs/development/stable-4.8-xr-msaa
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_dual.py "$e" | diff - "$e/verified.log"
python3 -B -m unittest parity.test_metal_stages
clang -std=c11 -Wall -Wextra -Werror -I/opt/homebrew/include -L/opt/homebrew/lib -Wl,-rpath,/opt/homebrew/lib parity/xr-vrs-metal/vulkan_preflight.c -lvulkan -o "$TMPDIR/vk-check"
VK_LOADER_DEBUG=error "$TMPDIR/vk-check"
```
