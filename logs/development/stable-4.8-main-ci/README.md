# Godot 4.8-stable · main 全量无头验收

2026-12-13，macOS arm64，官方普通版与官方 .NET 版 6b1d9928d，.NET SDK 10.0.403。首次在 04cd60c50 的第 4 步遇到压力场景 RSS 超限。[失败、修正方法与独立复测](../stable-4.8-viewport-apps/README.md)保留冷启动数据。

修复后由 9b38a3e8b 从头启动同一个 ci.py 进程，连续完成八步，全程没有拼接其他批次代替失败步骤。期间提交 f7d44e994，只涉及被动窗口专项驱动、文档及证据，未更改无头调用链、绑定或项目脚本。第 8 步记录的基线为 f7d44e994。示例在构建时通过 demo.py 同步插件，Int32 及长整数 Inspector 脚本与 test-project 逐字节一致。

| 步骤 | 秒 | 退出码 |
|---|---:|---:|
| 锁定工具安装 | 2 | 0 |
| Kotlin/Native 构建 | 10 | 0 |
| 原生依赖与 JVM 拒绝 | 140 | 0 |
| 无头主回归 | 18959 | 0 |
| Debug 导出 | 66 | 0 |
| Release 导出 | 54 | 0 |
| 示例构建、运行与包内检查 | 83 | 0 |
| 官方 C# 同工作流对照 | 1217 | 0 |

- 大型编译器补全检查耗时 965.2 秒，1116 个文件、34 层依赖、768 个文件预算及 800 个竞争引用下推断和跳转通过。编译器上下文、VCS、热重载、远程调试与 IDE 单步通过。
- 官方 Debug 和 Release 包各 65 个场景退出 0，回调平衡，清理计数归零。两档项目输入相同，PCK SHA-256 均为 `ec814e81f64559ad1ff915aa45a9391757081f063f2cce9f404f3aa4691c951e`。本地 codesign 严格检查通过，UUID 不同，无 JVM 链接及 Kotlin 源码入包。包含预期拒绝等引擎诊断，Debug 267 行、Release 227 行。
- 官方对照含 36 个共享探针与 209 组专项。共享轨迹中 337 行相同，14 个探针各语言合计另有 33 行差异。包括容器元数据、属性还原值与回收时机。驱动按照 LANGUAGE_DIFFERENCES 允许同名标记下的语言差异，未发现清单外错位或缺行。标记相同不保证值相同，仍需按游戏可见行为审查。
- [双档 GPU 与窗口交互](../stable-4.8-viewport-apps/README.md)使用单独的可选模板。无头流水线跳过窗口测试，不证明发行签名、公证、实体交互、其他设备或远端 CI。

[八步摘要](ci-results.json) · [C# 详细对照](csharp-reference.json) · [步骤日志及产物证据](logs.zip)

```sh
e=logs/development/stable-4.8-main-ci
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/verify.py"

# 复跑时 tools 指向锁定的官方归档目录，source_dir 指向对应 Godot 源码。
GODOT_KOTLIN_CSHARP_WORK="$(mktemp -d)/managed" PYTHONDONTWRITEBYTECODE=1 python3 -u ci.py \
  --tools "$tools" --engine-source "$source_dir" --headless \
  --mono-archive "$tools/Godot_v4.8-stable_mono_macos.arm64.zip"
```
