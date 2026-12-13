# 已编辑资源的预览与缩略图

基于 godot-kotlin `5a3c2de2e`，使用 Godot 4.8-stable `6b1d9928d`、Apple M3 Max。两份官方应用签名校验通过。普通版无头没有 Kotlin 代理，注册返回 false。.NET 无头原生注册成功，发出请求后 0.6 秒内没有交付。两项都是边界对照，无头不作 GPU 验收。

可选编辑器组合沿用 Metal 补丁，加上六项预览修复及编辑器帮助退出修复。没有预览测试调度补丁。常规组合差异仍与上批逐字节一致。新增组合与实编源码差异逐字节一致，并在锁定源码通过 git apply --check。

| 同一 EditorPlugin 请求 | Kotlin 与 C# 的结果 |
|---|---|
| 直接生成 | 8×4 主图、3×2 小图，未请求自动缩放 |
| 自动生成 | 一次生成，方形小图保留透明边缘 |
| 主动拒绝 | 第二次返回空且禁止自动生成，仅交付主图 |
| 允许回退 | 第二次返回空后自动缩放并保留透明边缘 |
| 生命周期 | 各模式再次请求同一资源，复用纹理且调用次数不变。移除后新资源返回空，生成器弱引用失效，Kotlin 实例与待释放计数归零 |

两个语言各跑 Metal Mobile 与 Forward+。每窗 9 次主线程交付，7 张 SubViewport 读回图，逐后端比较 14 对 PNG 的 SHA-256 全相同。四窗均未激活，前台应用和指针位置不变，退出 0。临时 Mono 包有 macOS sandbox_extension_issue_file_to_process 提示，保留在原始日志中。未涉及正式分发签名。

[结果及输入摘要](result.json) · [编译日志、引擎差异、运行日志和 28 张读回图](evidence.zip)

## 复验

在锁定引擎源码生成差异，应用于干净的同提交构建副本。使用已部署的 Kotlin Debug 绑定。Mono 编辑器使用官方 GodotSharp 资源与本地 NuGet 包。

```sh
python3 -B parity/metal_profile.py --editor-preview "$SOURCE" "$TMP/profile.patch"
git -C "$BUILD" apply "$TMP/profile.patch"
(
  cd "$BUILD" || exit 1
  for mono in no yes; do
    BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 module_mono_enabled=$mono -j5 || exit 1
  done
)
python3 -B parity/editor_preview_pair.py "$BUILD/bin/godot.macos.editor.arm64" "$BUILD/bin/godot.macos.editor.arm64.mono" "$MONO_APP" "$TMP/results"
```

## 全量回归与发布条件

本次为编辑器专项。已重核[分段全量记录](../stable-4.8-graph-drag-targets/full-ci.json)和原始日志归档摘要。Debug、Release 各 65 项，导出退出 0。官方 C# 有 36 个共享探针，209 组中首次通过 207 组，首次命令退出 1，资源 UID 与 Inspector 两组单独复跑通过。保留初始失败，不将分段结果标作一次性全绿。本次未重新导出。

本机有效签名身份 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。正式签名需要 Developer ID Application，公证需要有效配置，远端 CI 需要 Actions 访问及对应运行记录。Git 推送不证明远端验收通过。
