# 4.8-stable · Inspector 资源独立化、清空及 GPU 读回

2026-12-14，macOS arm64，Apple M3 Max。以 d2b9821b5 为起点。普通版和 .NET 版用官方 6b1d9928d 签名应用做无头测试。同提交的非激活构建接受窗口内定向输入，使用真实 Metal 渲染。最终两个窗口均记录未激活、前台不变、系统指针不变。

## 修复前后

1. 在派生场景和子实例中共享 GradientTexture2D。Inspector 执行 Make Unique，撤销并重做。此时纹理已经分开，仍共享 Gradient。取消递归复制保留对象，确认后 Gradient 也独立。仅改根纹理宽度为 64、渐变首色为红，子实例仍为 32 和黑。
2. 从原生资源菜单选择 Clear。旧库在窗口保留 64×16 并记一次 prop_set_fail，C# 清空成功。无头属性信号传入普通 NIL，两边都能清空，漏掉了这个差异。详见 unique.zip 的 initial4。
3. 绑定现在区分未持有对象的零 ID、仍存活的对象和已经释放的非零 ID。只把导出对象属性的零 ID 映射到与 NIL 相同的空值。工具库重新编译后，原生菜单清空成功，撤销恢复独立资源，四路编辑及八次重载均无属性写入失败。所有 Kotlin 进程退出时脚本实例和持有对象计数归零。
4. 另用官方普通版与 .NET 版，从 Sprite2D.texture 读取 TYPE_OBJECT 空引用，确认两边都清空字段。部署的 Kotlin 库持有计数从 2 降到 1，写入已释放节点时保留原绑定，obj_gone 与 prop_set_fail 各增加一次。C# 同一时点仍为 2，GC 时机不计作同步释放。

## 验收范围

- 四路各 11 个状态。两次快速属性写入合为一次撤销。单独清空在上次编辑至少 900 毫秒后发起，增加一个历史项。依据 core/object/undo_redo.cpp 的 800 毫秒条件与 Inspector 的 MERGE_ENDS。无头使用属性信号，取消步骤只检查状态未变。实际取消和确认由两个原生窗口验证。
- 两种语言各四次菜单操作、两次递归弹窗。确认和取消前的对照截图逐字节一致。实际渲染两份纹理到同一 128×16 子视口，修改后与撤销清空后共四帧 RGB 一致。逐行检查副本红到白、共享纹理黑到白。保存后由官方引擎分别加载两版父场景，派生覆盖保持 64×16 红色，子实例跟随父场景从 32×16 变为 48×16 黑色。
- 保留首次错误假设、误点展开按钮和后台等待绘制信号失败的日志 initial1 至 initial3。改为显式绘制后才采样。initial5 有桌面变化，舍弃。最终证据仅来自同一轮双语四路运行。

## 双档导出

- Debug 包内 65 个场景通过。arm64 UUID 为 73C858B9-8CBE-3D2B-BDBA-9B8D2E284E25。
- Release 包内 65 个场景通过。arm64 UUID 为 AA374444-9559-3FAB-B372-C1194D71042A。

两档 PCK 的 SHA-256 均为 22e8a019e8a67bb9e5a2b7e56f72b8230070868a5230d6dd14307ded389d83f5。包内 dylib UUID 与各自部署记录匹配。回调平衡，清理计数归零。Kotlin/Native 的九个 JVM 反例逐项拒绝，两个库均未链接 JVM。

## 官方对照

[官方 C# 全组对照](csharp-reference.json)返回 0，36 对共享探针与 209 组专项通过。342 行一致，13 个探针的 30 对差异逐字对比[上批记录](../stable-4.8-inspector-flags/README.md)没有变化。导出对象的错类写入仍保留原值。对照开始和结束时的部署库及构建库 SHA-256 与本次 Debug 包一致。本批重跑了双档构建、导出、Native 门禁、官方 C# 对照和资源专项，未重跑八步 ci.py 的其他环节。

[窗口及初始反例](unique.zip) · [官方进程和双档产物记录](headless.zip)

## 发布条件

[预检](preflight.log)显示没有可用的 Developer ID Application 签名身份，需带私钥的证书。公证配置 godot-kotlin 查询退出 69。GitHub CLI 认证检查退出 1，私有 Actions 运行与产物尚需读取授权。本机包签名完整性检查与 SSH 推送不能替代上述验收。

## 复验

```sh
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-unique
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_unique.py" "$e"
# ordinary 和 managed 为同提交非激活编辑器，mono_app 为官方 .NET 应用
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --nodes
GODOT_KOTLIN_LONG_QUIET=1 python3 -B "$i/run.py" --unique --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/run"
# 在根目录构建部署后，tools 为官方归档目录
GODOT_KOTLIN_CSHARP_WORK="$out/managed" python3 -B parity/csharp_reference.py --mono-archive "$tools/Godot_v4.8-stable_mono_macos.arm64.zip"
REFERENCE_LANGUAGE=csharp "$out/managed/editor/Godot_mono.app/Contents/MacOS/Godot" --headless --path "$out/managed/project" --script "$PWD/$i/null_object.gd" --quit-after 240
REFERENCE_LANGUAGE=kotlin tools/Godot.app/Contents/MacOS/Godot --headless --path test-project --script "$PWD/$i/null_object.gd" --quit-after 240
```
