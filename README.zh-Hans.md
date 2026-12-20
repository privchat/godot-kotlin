# Godot Kotlin

[English](README.md) · **简体中文** · [繁體中文](README.zh-Hant.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Tiếng Việt](README.vi.md)

用 **Kotlin/Native** 在 Godot 中开发 2D 和 3D 游戏、场景脚本与编辑器工具。Godot Kotlin 遵循官方 GDExtension ABI 和 ScriptLanguage 接口规范，直接集成到 Godot 引擎。Gradle 将脚本与绑定编译成原生库，导出的游戏无需 JVM。

> **当前为 Apple Silicon Mac 集成预览版。** 项目目标是 **100% 对标官方 Godot C# 开发工作流**。这是独立实现，部分能力仍有差异。详见[对标矩阵](docs/CSHARP_PARITY_MATRIX.md)和[剩余工作](TODO.md)。

[Godot 4.8-stable](tools.lock.json) · macOS arm64 · Kotlin/Native · GDExtension · [Apache-2.0](LICENSE)

## 快速开始

安装 Xcode 命令行工具、Python 3 和 JDK 17 或更高版本。将以下两个官方归档下载到 `~/Downloads`，无需解压。首次构建可能下载 Gradle、Kotlin/Native 和 LLVM。

- [Godot_v4.8-stable_macos.arm64.zip](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_macos.arm64.zip)
- [Godot_v4.8-stable_export_templates.tpz](https://github.com/godotengine/godot-builds/releases/download/4.8-stable/Godot_v4.8-stable_export_templates.tpz)

```sh
git clone https://github.com/privchat/godot-kotlin.git
cd godot-kotlin
python3 dev.py setup --from "$HOME/Downloads"
python3 dev.py build
python3 dev.py run
```

`setup` 校验文件大小与 SHA-256，`build` 将调试库和脚本部署到 `test-project`，`run` 无头运行基础场景。执行 `python3 dev.py editor` 可打开编辑器查看工程。

**体验 [Kotlin Dodge](examples/kotlin-dodge/README.md)。** 以下命令构建游戏，从标题画面自动游玩至游戏结束再返回，最后导出并测试 macOS 应用。参阅[玩家输入与碰撞处理](examples/kotlin-dodge/kotlin/dodge_player.kt)。

```sh
python3 demo.py build
python3 demo.py play
python3 demo.py export
```

## 接入自己的游戏

### 1. 创建空白 Godot 工程并关闭编辑器。将 `GAME` 改为工程绝对路径，在同一终端中从仓库根目录执行命令。请将 `scripts/` 留给部署流程使用。

```sh
GAME="$HOME/Games/MyGame"
test -f "$GAME/project.godot" && (
  set -e
  mkdir -p "$GAME/addons" "$GAME/kotlin"
  touch "$GAME/kotlin/.gdignore"
  rsync -a --exclude=bin/ test-project/addons/godot-kotlin/ "$GAME/addons/godot-kotlin/"
)
```

### 2. 将代码保存为 `$GAME/kotlin/mover.kt`

```kotlin
package game

import godot.scripting.Export
import godot.scripting.Node2D
import godot.scripting.Vector2

class Mover : Node2D() {
    @Export var speed: Double = 100.0

    override fun _ready() {
        setProcess(true)
    }

    override fun _process(delta: Double) {
        position = Vector2(position.x + speed * delta, position.y)
    }
}
```

### 3. 构建并部署调试库

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployDebugMacos
```

打开自己的 Godot 工程，在「项目设置 → 插件」中启用 **Godot Kotlin**，将 `res://scripts/mover.kt` 挂到 Node2D。添加带纹理的 Sprite2D 子节点，把父节点放在视口内。运行场景后，精灵以每秒 100 像素向右移动。在 Inspector 中修改 `speed` 即可调整速度。请编辑 `kotlin/` 下的源码，关闭游戏与编辑器后重新构建并打开工程。部署可能覆盖 `scripts/` 中的文件。

## 模块能力与 C# 对照

| 模块 | 当前可以使用的能力 | 差异与限制 |
| --- | --- | --- |
| [脚本](docs/M2_SCRIPT_LANGUAGE_ABI.md) | Node 和 Resource 脚本、生命周期回调、继承、信号、RPC、GDScript 互调。 | 向 Godot 暴露的重载需要通过参数数量区分。生成器会拒绝歧义。 |
| [引擎 API](docs/API_SURFACE.md) | 类型化类、属性、枚举、向量、变换、Variant、打包数组和已支持的 List、Map 结构。 | 具体签名与虚方法请查清单。深层嵌套容器仍有限制。 |
| [游戏玩法](examples/kotlin-dodge/README.md) | 场景、Control、HUD、InputMap、2D/3D 物理查询、导航、瓦片地图与多人联机。 | 原生拖放、悬停和多窗口焦点仍需桌面验收。 |
| [图形与媒体](logs/development/stable-4.8-video-holds/README.md) | 相机、网格、着色器、动画树、骨骼、音频与视频播放。 | 部分画面已通过离屏 Metal 验收。窗口最终显示和部分设备路径仍待验。 |
| [资源与存档](parity/scene-transfer/README.md) | ResourceLoader、ResourceSaver、后台加载、本地化和 `user://` 存储。 | 迁移 C# 存档前先核对整数位宽、枚举映射、空槽与默认值。 |
| [编辑器扩展](docs/KOTLIN_RESOURCE_PREVIEW.md) | Inspector 导出属性、撤销与重做、工具、菜单、导入器、glTF 回调和 CPU 预览。 | 部分平台导入器、Gizmo 和虚方法回调仍待验。 |
| [源码分析](binding/compiler-tools/editor-completion/README.md) | Kotlin PSI 和 K2/FIR、补全、类型推断、扩展查找、KLIB 源码导航。 | 语义工具需启用编译器宿主。跳转期间修改文件可能导致目标失效。 |
| [调试](docs/CSHARP_PARITY_MATRIX.md) | 源码断点、单步、局部变量、Watch 表达式与性能分析。 | 内联单步、工作线程求值、混合调用栈和 CodeLLDB 集成尚未全面覆盖。 |
| [Git](docs/LINKED_PULL_RECOVERY.md) | 历史、暂存、差异、冲突预览及部分 Fetch、Pull 流程。 | 复杂目录冲突和子模块恢复仍有限制。 |
| [发行](docs/MACOS_SIGNOFF.md) | 原生 Debug 和 Release 构建、不含 Kotlin 源码的 PCK、独立 macOS 应用。 | Developer ID 签名、公证及远端 CI 仍待验。其他平台不在当前支持范围内。 |

## 导出与验证

```sh
./binding/gradlew -p binding \
  -Pgodot.project="$GAME" \
  -Pgodot.scripts="$GAME/kotlin" \
  -Pgodot.buildDir="$GAME-build" \
  deployReleaseMacos
```

为自己的游戏部署两种库后，使用 macOS arm64 预设导出。加载失败时，检查 `addons/godot-kotlin/bin/{debug,release}/` 对应的库以及 `godot_kotlin.gdextension` 中的路径。以下命令用于测试和导出仓库自带的**测试工程**。

```sh
python3 dev.py check --headless
python3 dev.py verify-native-only
python3 dev.py verify-debugger-break
python3 dev.py build-release
python3 dev.py export-macos
python3 dev.py export-macos-release
```

若 Godot 4.8 首次无头导入完成后在退出时崩溃，可按 [dev.py](dev.py) 的流程重试导入一次。如再次崩溃，请保留两份日志并先排查原因。

## 从 C# 迁移

参数数量相同的重载请使用不同名称，Godot 可能只公开首个 C# 签名。省略参数时，可用[迁移助手](examples/call-transfer/ExplicitArguments.cs)读取受支持基础类型的编译期默认值。参阅[跨语言测试](parity/call-transfer/run.py)。

[架构规范](docs/SPEC.md) · [已验收能力](docs/COMPLETED_CAPABILITIES.md) · [剩余工作](TODO.md) · [旧版详细指南](https://github.com/privchat/godot-kotlin/blob/ee6fd305556a36942e4a836622ab8e339bd0af01/README.md)

## 开源协议与联系方式

Copyright 2026 Shanghai Boyu Information Technology Co., Ltd.（上海博予信息技术有限公司）

[Apache License, Version 2.0](LICENSE) · [NOTICE](NOTICE)

联系人 · 邹佳庆 (zoujiaqing) · [zoujiaqing@gmail.com](mailto:zoujiaqing@gmail.com)
