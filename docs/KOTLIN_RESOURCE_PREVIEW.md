# Kotlin 资源预览

macOS 可选引擎补丁在锁定 Godot 4.8-beta2 `cafc17a19` 上提供 CPU 缩略图生成。Kotlin 在编辑器主线程调用 `EditorInterface.getResourcePreviewer()` 后，可通过 `godot.scripting.addMainThreadPreviewGenerator` 注册已挂载脚本的 `EditorResourcePreviewGenerator`。原版编辑器没有该入口，包装方法返回 false。

预览工作线程只接触未挂载脚本的原生代理。代理向主线程发送 ID，主线程核对登记的代理仍是同一实例，再读取并调用 Kotlin 生成器。若渲染后端本身在主线程生成，代理直接调用。生成器始终由主线程持有和释放。支持 `_handles`、`_generate` 及 `_generate_from_path`，返回无脚本的原生 `ImageTexture` 或空值。输入的元数据是空字典，忽略写入。请求尺寸沿用引擎回调签名。回调可生成 CPU 图像，须避免等待渲染器或同步等待预览工作线程。生成器应保持其纹理的工厂所有权凭证至引擎收到返回值，参见测试用例中的释放方式。

插件应在卸载时以生成器 ID 调用 `removeMainThreadPreviewGenerator`。注销、脚本改变和关闭都会唤醒等待中的代理，使未执行的 Kotlin 调用失效。已经在主线程执行的回调可以自然返回，结果在取消后丢弃。脚本改变后下一轮由宿主显式注册新实例。Godot 缓存仍按原有资源键和失效规则管理已经生成的纹理。旧的原生注册路径仍提供给原有引擎调用方。

## 无头复验

在隔离 Godot 源码目录，依次应用：

1. [P5-219 工作线程同步](../patches/godot-4.8-beta2/editor-resource-preview-thread-safety.patch)
2. [Kotlin 主线程代理](../patches/godot-4.8-beta2/editor-resource-preview-kotlin-main-thread.patch)
3. [P5-219 无头工作线程开关](../patches/godot-4.8-beta2/editor-resource-preview-headless-probe.patch)
4. [Kotlin 代理调度观察点](../patches/godot-4.8-beta2/editor-resource-preview-kotlin-probe.patch)

第 3、4 个补丁仅用于验收。构建命令为 `BUILD_NAME=kotlin_abi_test scons platform=macos arch=arm64 target=editor precision=single vulkan=no -j4`。在 godot-kotlin 运行 `python3 dev.py build`，再运行：

```sh
python3 parity/editor_kotlin_preview.py \
  --godot /path/to/isolated-godot/bin/godot.macos.editor.arm64 \
  --official-app tools/Godot.app
```

探针在临时项目中使用真实预览队列，核对 Kotlin 回调线程、8×4 纹理、热缓存、在途注销、编辑器真实 GDExtension 重载及停止取消。它通过临时项目内的新 dylib 路径触发重载，核对恢复后的脚本实例重新注册及新调用。官方引擎对照核对可加载 Kotlin 生成器、注册被明确拒绝。两个进程均使用 `--headless`，核对退出的实例与引用凭证账本。窗口渲染和 GPU 像素读回需要独立验收。
