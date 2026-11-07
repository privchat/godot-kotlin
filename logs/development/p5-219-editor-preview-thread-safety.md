# P5-219 资源预览工作线程

核对源码为 Godot 4.8-beta2 的 `cafc17a192acf67903910a68aeb3c076c0907a4b`。本项提供一个可选的引擎补丁。官方引擎、Kotlin 绑定和导出模板继续沿用仓库的锁定版本。

[引擎补丁](../../patches/godot-4.8-beta2/editor-resource-preview-thread-safety.patch) 在现有预览互斥锁内同步注册表、首次缩略图尺寸和候选生成器快照。实际回调在锁外运行。每个候选在调用前重新检查注册状态，注销后不会再被选中，已经选中的回调可完成。停止时在锁内标记退出并快照待中止的生成器，纳入已注销但正在调用的实例，在锁外执行 `abort()` 和等待。热缓存仍在调用线程同步交付，纹理引用在锁内复制，接收者在锁外执行。冷结果仍通过主线程的延迟调用交付。

`abort()` 需要生成器配合。引擎内置 Material、Mesh、Font 生成器的 DrawRequester 持有信号量，提早发布的令牌可供后续等待消费。脚本调用 `request_draw_and_wait` 会建立独立 DrawRequester。Kotlin 回调的跨线程进入、脚本换代和工厂票据、实际渲染后端及 GPU 同步属于独立验收。

## 复跑

在锁定提交的隔离源码中先应用生产补丁，再应用 [仅供验证的补丁](../../patches/godot-4.8-beta2/editor-resource-preview-headless-probe.patch)。后者仅为显式设置 `GODOT_PREVIEW_WORKER_PROBE=1` 的 headless 会话接通真实预览工作线程，并提供停止及中止派发的观察点。发布或常用编辑器只应用生产补丁。

```sh
# 在隔离的 Godot 源码目录执行
git apply /path/to/godot-kotlin/patches/godot-4.8-beta2/editor-resource-preview-thread-safety.patch
git apply /path/to/godot-kotlin/patches/godot-4.8-beta2/editor-resource-preview-headless-probe.patch
BUILD_NAME=kotlin_abi_test scons platform=macos arch=arm64 target=editor precision=single vulkan=no -j4

# 在 godot-kotlin 仓库执行
python3 parity/editor_preview_worker.py --godot /path/to/isolated-godot/bin/godot.macos.editor.arm64
python3 parity/editor_preview_boundary.py
```

运行器复制可执行文件并使用临时项目及 `_sc_` 编辑器配置，固定传入 `--headless --editor`。Godot 退出后清理测试缓存和项目数据。GDScript 探针独立于 Kotlin 库，用信号量控制注销与工作线程的交错。

## 验收记录

- [工作线程实跑](p5-219-preview-worker.log) 三次均退出 0，无引擎错误或退出泄漏。阻塞在途生成期间轮换注册 32 次。已注销的在途生成器保持存活，完成后释放。生成回调在工作线程执行，两个冷请求返回 8×4 纹理并在主线程接收。工作线程跳过从候选快照取出前已注销的生成器。
- 编辑资源和文件路径各有一个热命中。主线程接收者返回前，另一个线程完成同一缓存键的同步重入。文件路径的冷生成回调以空缩略图覆盖缓存路径。移除一个正在阻塞的生成器后调用真实 `stop()`，验证观察点在 `abort()` 调用之后释放阻塞，停止顺利返回。
- [回归负例](p5-219-preview-worker-red.log) 仅将两个热缓存排队方法还原为锁定提交的实现，其余补丁和 headless 验证入口保留。另一个线程被同一互斥锁挡住，探针报告 `PREVIEW_WORKER_HOT_BLOCKED`，Godot 退出 1。运行器传入 `--expect-unsafe` 时把此确切失败作为负例通过。
- [官方引擎对照](p5-219-preview-official.log) 退出 0，能注册、排队和注销，生成及结果交付次数均为 0。官方引擎的 headless 预览仍停用。

| 测试构建 | 可执行文件 SHA-256 |
| --- | --- |
| 补丁及验证入口 | `cb6f422558863b439da79bb5afd73f150cd71059d15059153b0f8b01f9d4852b` |
| 还原热缓存锁负例 | `934f17ec5b80f686a7682495fa14fa7fbc9c3afec63d4f942a14eee57a474cb6` |
