# P0-02 · 类型别名失效时禁止误跳

2026-12-19，main 0a3893745，官方 macOS arm64 Godot 4.8-stable。编辑器宿主插件改动，未更改游戏运行库或导出包。

同包 InputKey 为 String。显式导入 bridge.Payload as InputKey，Payload 经改名导入的 model.Identifier 展开成 Int。打开两个未保存标签，在调用位置触发 CodeEdit.symbol_lookup。正常导入选第 4 行 Int，去掉导入选第 3 行 Any。把 Identifier 指向缺失类型或指回 Payload 时，旧版均误跳第 4 行，见 before。负例中 exact=true 仅表示命中禁止到达的声明。

错误发生在调用范围之外，K2 恢复出的候选仍可能指向 Int。现对每个实参检查原类型及完整展开后的错误类型，无法确定类型时不返回该调用的导航位置。重建插件后两组反例在 22 秒内无跳转，保留调用和声明文本，正常用例不变。首次仅改 Java 源文件复跑仍加载旧 JAR，须显式重建。未证明泛型内部所有投影、超预算候选或打开瞬间的文件竞态。

```sh
(cd binding && ./gradlew --offline editorCompletionPluginJar)
python3 -Bu parity/editor_dirty_property_navigation.py --log-dir binding/build/alias-full
python3 -B logs/development/stable-4.8-alias-error/verify.py
```
