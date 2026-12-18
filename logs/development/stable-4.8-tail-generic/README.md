# P0-01 · 泛型接收者和公开标签接口

2026-12-19，main 79a881445，macOS arm64。仅增补验收驱动，沿用上批绑定和产品。官方 Godot 4.8-stable 无头普通脚本标签检查确认及撤销，保留以下两个接收者的完整源文。

- generic 使用 `listOf<List<Actor>>(listOf(actor)).firstOrNull()?.getOrNull(0)?.player`。
- nullable 使用 `mapOf<String, Actor?>("k" to actor)["k"]?.player`。
- 上一批 multi_raw 只验证双美元前缀的普通内容。本批修正测试文本，确保实际包含双美元表达式和内部单美元插值。

首次用 --editor 在初始化时立即退出触发 RID 清理错误，early.log 不计通过。改用官方二进制的无头 SceneTree 单独查询 ClassDB，classes.log 退出 0。基类不可直接实例化，未列出公开子类，ScriptEditor 自有公开方法未见自定义标签注册入口。这不能证明内部没有子类。若获得可注册未知标签的宿主，须在未保存脚本旁插入该标签并确认拒绝配对且源码不变。

```sh
python3 -Bu parity/editor_source_root_completion.py --case script-tail --case script-keys --case script-template --case helper-self --case stock --log-dir binding/build/tail-generic/verified
e=logs/development/stable-4.8-tail-generic
d=$(mktemp -d)
touch "$d/project.godot"
tools/Godot.app/Contents/MacOS/Godot --headless --path "$d" --script "$PWD/$e/classes.gd"
python3 -B "$e/verify.py"
```
