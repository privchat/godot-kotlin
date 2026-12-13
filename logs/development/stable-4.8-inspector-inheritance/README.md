# 4.8-stable · 继承场景和场内实例的属性还原

2026-12-14，macOS arm64。基线 a5d43bf0f。复用上轮 Kotlin/Native Debug 库，SHA-256 为 `5d3c140af36141ac7e0a03f71eaba0adb56d2391c09465943d746f710a04a518`。本次只修改测试和文档。引擎、导出模板和绑定保持原样。[上轮双档导出与 C# 对照](../stable-4.8-inspector-revert/README.md)已离线核对，未重做双档打包。

## 结果

同一份 derived.tscn 的根节点 Derived 继承 base.tscn，子节点 Unit 实例化同一父场景。两者都在打开前写入覆盖。通过 Inspector 编辑整数和脚本枚举，验证旧覆盖、越界警告、撤销、重做、还原、撤销还原和重做还原。每个编辑器运行核对 2 个节点 × 2 个属性 × 7 个状态。Kotlin 的越界警告随历史变化。保存后检查两条实例引用仍在，只有各自独立的速度覆盖保留。

| 属性 | 脚本默认 | 本地覆盖 | 编辑器越界输入 | 还原后游戏读数 | 只改父场景后游戏读数 |
|---|---:|---:|---:|---:|---:|
| lives | 3 | 27 | 4294967296 | 12 | 19 |
| stance | GUARD | IDLE | 3 | CHARGE | IDLE |
| speed | 10 | 41／42 | 未编辑 | 41／42 | 41／42 |

官方 6b1d9928d 普通版和 .NET 版分别执行无头编辑。无头使用 EditorProperty 写入父值，保存调用 save_scene_as 并关闭缩略图。两套同源被动 Metal 编辑器在真实属性行注入进程内事件点击还原，保存时保留预览。每种语言各存两次，每份存档均由官方游戏进程先按原父场景加载，再在只更新父文件后另起进程加载。逐项核对 Godot 属性及脚本字段，共 48 条，Kotlin 每次退出均无残留实例和写入失败。

四次编辑器运行共 112 个状态。16 张 Metal 属性行截图中，默认分栏下还原图标区域的亮像素掩码双语相同，还原后该区域亮像素为零。比较只针对图标，不要求文字逐像素一致。两种语言各排除两次前台或指针发生变化的采样，均未激活测试窗口。最终采样均未激活、前台和指针保持不变。没有测试实体键鼠。

[归档](review.zip)包括完整轨迹、场景、截图、驱动输入摘要和未采纳的采样。首轮驱动误用 EditorPlugin._edit 名称，已改名。第二轮在两个官方无头编辑器均遇到虚拟渲染器无法生成保存缩略图的错误，进程退出 0 仍判失败。最终无头关闭预览且仍核对落盘文件。该处理不改变官方引擎的缩略图行为。

## 复验

从项目根目录运行。窗口需提供同源被动普通版及被动 .NET 版，省略两个窗口参数则只运行官方无头路径。

```sh
e=logs/development/stable-4.8-inspector-inheritance
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/inspector-revert/verify_inheritance.py "$e/review.zip"
python3 -B parity/inspector-revert/run.py --inheritance --official-mono-app "$mono_app" \
  --engine "$passive_engine" --mono "$passive_mono" --logs "$(mktemp -d)/results"
```

## 发布边界

本机有效代码签名身份 0，notarytool 查询 godot-kotlin 配置退出 69，GitHub CLI 认证检查退出 1。Developer ID Application 签名、公证及远端 Apple Silicon CI 仍需相应签名身份、公证凭据和 Actions 读取权限。

共享驱动的普通场景路径另在两个官方无头编辑器各复验 20 个状态及 8 个读回值，退出码均为 0。日志在归档 scalar-check 目录。
