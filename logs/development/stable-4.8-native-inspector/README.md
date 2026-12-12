# Godot 4.8-stable Inspector 原生窗口与场景回放

在 Apple M3 Max 上，用[同提交源码的后台 Metal 编辑器](../stable-4.8-native-pointer/README.md)完成十二个 Inspector 与 Connections 编辑步骤。窗口驱动发送带窗口 ID 的进程内指针和按键。应用激活观察器与前台进程和系统指针采样一同归档。

| 流程 | 窗口和回放证据 |
|---|---|
| 资源与节点 | 原生资源菜单新建 KotlinItem，原生节点对话框只提供符合类型的 Rider。保存后从官方引擎读回同类型实例。 |
| 数据与编辑历史 | 点击添加、编辑和移除数组及字典行。通过 Inspector 撤销和重做，保存的字典值为 StringName，保留可空节点槽。 |
| 继承属性与工具 | 核对继承属性、工具按钮、默认参数和方法显示。官方引擎读回继承属性的编辑值。 |
| 引用与清理 | 保存再加载只调用一次 Kotlin 资源属性 setter。验证资源数组的可空和非空约束，清除后弱引用失效。 |
| 信号 | 通过原生选择器连接 Kotlin 信号并存盘。独立官方引擎进程读回后，接收器得到 `hits=5 calls=1`。 |

原生资源菜单和节点对话框均保持未获焦点。十二项后台窗口和 Metal 回归全部通过。实体键鼠、系统级文件选择框和发行包经 LaunchServices 打开仍随独立图形会话验收。

本轮发布预检仍发现零个有效代码签名身份，找不到 `godot-kotlin` 公证配置（退出 69），GitHub CLI 缺少私有 Actions 读取认证（退出 4）。原始输出见归档的 `release-preflight.log`。

```sh
python3 -B parity/macos_passive.py --engine /path/to/godot/bin/godot.macos.editor.arm64 --logs /tmp/godot-inspector --case inspector
```

[结果清单](manifest.json) · [原始日志、实际保存的场景和窗口帧](raw-logs.zip)
