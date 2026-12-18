# P0-01 · 显式跨行替换模板尾部

2026-12-19，main 基线 341a7e878，官方 Godot 4.8-stable 6b1d9928d，macOS arm64。保留工作区原有 debug_store.kt 空白修改。

启用 Kotlin 插件、内置脚本编辑和编译器宿主。在普通 Kotlin 脚本中输入以下草稿。

```kotlin
class Actor(val playerName: String)
fun inspect(actor: Actor) = """🧪 ${actor.playerOld
    .obsolete
    .suffix} keep"""
```

从 player 后选到 suffix 末尾，包含 Old 和两个换行，保留右花括号。在项目工具菜单选 Replace Selected Kotlin Template Tail，再选 playerName。预期结果如下。

```kotlin
fun inspect(actor: Actor) = """🧪 ${actor.playerName} keep"""
```

普通补全仍拒绝选区。专用命令只接受单个选区，第一行选中标识符余部或从行尾开始，其后每行只允许一个点或安全访问符加普通属性名，最多 64 行、4096 字符。保留有效成员前缀，末行不能截断标识符。含括号、注释、字符串边界的选区拒绝。仅临时编译查询去掉选中部分，确认时在原缓冲一次写入，可一次撤销。取消时仅在版本、光标、文本和选区仍匹配时恢复选区。未验证任意跨行表达式替换、原生菜单点击或全量 CI。

initial 记录早期实现保留无效链时的空候选及退出 1。正式用例调用菜单处理函数并向无头视口发送按键。运行 verify.py 检查官方编辑器日志和两个导出报告。

```sh
python3 -Bu -c 'import dev; dev.build(); dev.build(release=True)'
python3 -Bu parity/editor_source_root_completion.py --case script-tail --case script-keys --case script-template --case helper-self --case stock --log-dir binding/build/template-tail/verified
python3 -Bu -c 'import dev; dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-template-tail/verify.py
```

首轮 Debug 引用旧 Release 摘要，交叉检查跳过，故 Release 后复跑 Debug。coverage-snapshot.json 单独摘录本机 4.8-stable API 生成与探针清单及文件摘要。生成计数不含部分手写入口，探针声明覆写不证明实际引擎已调用。
