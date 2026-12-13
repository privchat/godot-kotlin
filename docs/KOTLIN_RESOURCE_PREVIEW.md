# Kotlin 资源预览

使用当前 `--editor-preview` 组合时，按路径调用 `queue_resource_preview` 可以刷新重新启用后的脚本缩略图。脚本磁盘元数据仍可读取，图像只在本次注册期间复用。首次升级时旧索引按需重建，之后成功的内置预览保留磁盘缓存。[缓存规则与验证](../logs/development/stable-4.8-preview-path/README.md)

使用当前 `--editor-preview` 组合时，添加或移除生成器后，请重新调用 `queue_edited_resource_preview`。引擎会丢弃已编辑资源的旧预览和空结果。已接收的纹理不会自动替换，调用方应忽略旧请求的延迟交付。[重启用与撤销验收](../logs/development/stable-4.8-preview-refresh/README.md)

在 Metal 组合中使用 `parity/metal_profile.py --editor-preview` 可加入预览代理，无需测试调度开关。常规组合默认不包含该入口。[双语预览的构建与复验](../logs/development/stable-4.8-preview-pair/README.md)

macOS 可选引擎补丁已在锁定 Godot 4.8-stable 验证无头预览和 Metal 像素。Kotlin 在编辑器主线程调用 `EditorInterface.getResourcePreviewer()` 后，可通过 `godot.scripting.addMainThreadPreviewGenerator` 注册已挂载脚本的 `EditorResourcePreviewGenerator`。原版编辑器没有该入口，包装方法返回 false。

预览工作线程只接触未挂载脚本的原生代理。代理向主线程发送 ID，主线程核对登记的代理仍是同一实例，再读取并调用 Kotlin 生成器。若渲染后端本身在主线程生成，代理直接调用。生成器始终由主线程持有和释放。支持 `_handles`、`_generate` 及 `_generate_from_path`，返回无脚本的原生 `ImageTexture` 或空值。旧 Map 回调收到只读文本快照。声明 PreviewMetadata 的新回调可按下述约束回写。请求尺寸沿用引擎回调签名。回调可生成 CPU 图像，须避免等待渲染器或同步等待预览工作线程。生成器应保持其纹理的工厂所有权凭证至引擎收到返回值，参见测试用例中的释放方式。

插件应在卸载时以生成器 ID 调用 `removeMainThreadPreviewGenerator`。注销、脚本改变和关闭都会唤醒等待中的代理，使未执行的 Kotlin 调用失效。已经在主线程执行的回调可以自然返回，结果在取消后丢弃。脚本改变后下一轮由宿主显式注册新实例。Godot 缓存仍按原有资源键和失效规则管理已经生成的纹理。旧的原生注册路径仍提供给原有引擎调用方。

## 4.8-stable 验收

锁定的 4.8-stable 源码可依次应用下列九份预览补丁。正式版无头工作线程、idle 和官方版拒绝对照均已通过。使用后台 Metal 编辑器时，原生预览工作线程沿正常的后端能力选择启动，代理在主线程交付 Kotlin 纹理。SubViewport 回读验证了缓存缩略图的像素，另验证了缩略图、元数据以及注销、重载和停止时的取消。 [正式版复验与结果](../logs/development/stable-4.8-kotlin-preview-metal/README.md)

## 源码检查

使用仓库 `tools.lock.json` 所指定的 Godot 提交。验证器读取提交中的三个源文件，在临时目录按顺序检查和应用补丁。原引擎仓库保持原状。

```sh
python3 parity/editor_kotlin_preview.py --check-source /path/to/godot
```

其中两个资源预览源文件在 beta2 与 beta3 之间内容一致。测试补丁涉及的 `editor_node.cpp` 上下文也保持可应用。beta3 复用以下同一组补丁，无需单独版本副本。

在 beta3 应用原有四个补丁后，可追加[小缩略图回调补丁](../patches/godot-4.8-beta3/editor-resource-preview-small-callbacks.patch)。它在主线程转发 `_can_generate_small_preview` 和 `_generate_small_preview_automatically`。随后应用[文本元数据补丁](../patches/godot-4.8-beta3/editor-resource-preview-kotlin-metadata.patch)。可选择将 `_generate` 和 `_generate_from_path` 的第三个参数声明为 `godot.scripting.PreviewMetadata`。`put` 只接收非空字符串键和字符串值。最多 32 项、每键 128 个 Unicode 码点、每值 4096 个 UTF-8 字节、总计 16 KiB。回调返回有效原生缩略图时一次写回，拒绝或过期的事务不会改缓存。已有 `Map<String, String>` 保持读取快照。无头门禁另应用[缓存测试补丁](../patches/godot-4.8-beta3/editor-resource-preview-kotlin-metadata-probe.patch)，最后应用[可选回调缺省值补丁](../patches/godot-4.8-beta3/editor-resource-preview-kotlin-default-small.patch)。[统一验收](../logs/development/beta3-p0-source-delivery-linked-commit-small-preview/README.md)

自动小图先检查源图存在且非空，保留原有主图交付。锁定官方 .NET 注册及释放对照在无头仍不生成缩略图。[统一验收](../logs/development/beta3-p0-author-source-linked-deletion-preview-guard/README.md)

## 无头复验

在隔离 Godot 源码目录，依次应用：

1. [P5-219 工作线程同步](../patches/godot-4.8-beta2/editor-resource-preview-thread-safety.patch)
2. [Kotlin 主线程代理](../patches/godot-4.8-beta2/editor-resource-preview-kotlin-main-thread.patch)
3. [P5-219 无头工作线程开关](../patches/godot-4.8-beta2/editor-resource-preview-headless-probe.patch)
4. [Kotlin 代理调度观察点](../patches/godot-4.8-beta2/editor-resource-preview-kotlin-probe.patch)

第 3、4 个补丁仅用于验收。在 beta3 无头验收中，依次追加小缩略图、文本元数据及缓存测试三个补丁。缓存测试补丁也仅用于验收。追加可选小图回调缺省值补丁，再应用[自动小图空图保护补丁](../patches/godot-4.8-beta3/editor-resource-preview-kotlin-auto-image.patch)。构建命令为 `BUILD_NAME=kotlin_abi_test scons platform=macos arch=arm64 target=editor precision=single vulkan=no -j4`。在 godot-kotlin 运行 `python3 dev.py build`，再运行：

```sh
python3 parity/editor_kotlin_preview.py \
  --godot /path/to/isolated-godot/bin/godot.macos.editor.arm64 \
  --official-app tools/Godot.app
```

探针先在临时项目完成导入，再分别进入工作线程和主线程 idle 调度。两条路径均核对真实预览队列、Kotlin 主线程回调、8×4 纹理和热缓存。idle 进程还验证排队后立即注销不再调用 Kotlin，并确认未经过工作线程派发。

工作线程进程的观察点在 Kotlin 回调派发前触发注销、重载和停止。重载通过临时项目内的新 dylib 路径调用引擎正常的 `reload_extensions()` 流程。测试钩子直接进入该流程，并等待引擎重载后启动的文档工作线程。探针核对旧请求取消、新脚本实例恢复、重新注册和生成。官方引擎对照核对可加载 Kotlin 生成器、注册被明确拒绝。三个进程均使用 `--headless`，核对每个 Kotlin 映像的实例与引用凭证账本。对 beta3 使用同一基线的 Kotlin 调试库及官方对照。beta3 已实测工作线程、空闲调度、重载、注销及停止。窗口渲染和 GPU 像素读回需要独立验收。

[beta3 无头实跑](../logs/development/beta3-p0-attachment-delivery-inline-float32-preview/README.md) · [beta2 实跑记录](../logs/development/kotlin-resource-preview.json)
