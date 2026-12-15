# 2026-12-15 · 双档导出包的无窗口 Metal 复验

基线 e02cf2b09。官方 Godot 4.8-stable 编辑器在临时测试项目中将驱动放入主场景，导出使用[无窗口 Metal 四补丁](../stable-4.8-headless-metal/patches.sha256)重编的模板。仅修改临时包的测试入口，正式安装包和项目入口不变。两个测试包的 PCK 摘要相同，均排除 429 份 Kotlin 源文件。Debug 库 UUID 以 D37C0D3C 开头，Release 以 76882AA4 开头，均核对编译与部署摘要、包内库 UUID、模板 UUID 和本机签名。

- packs1 的 Debug 运行中两条队列可各自绘制，但导入失败。旧探针用全局显示后端判断 Metal，无头合成器返回 dummy。修复仅在显式启用本地 Metal 的无头模式下允许额外路径，核对双方 Metal 缓存标识及同一非零逻辑设备后才传递纹理。仍要求原生句柄一致。
- packs4 两档分别使用 safe 和 separate。28 组纹理传输与上轮 C# 读回一致。计算着色器核对 128 和 8192 字节，验证空载荷、类型拒绝和设备释放。两种生产者顺序下，生产者退出后另一队列仍能读回导入的纹理并继续绘制。40 份 RGBA 哈希按颜色和尺寸独立重建，并逐行对照本轮同补丁 .NET 编辑器运行的 C# 脚本。Kotlin 额外覆盖线程所有权和外部释放。两档禁用设备对照均无 GPU 结果。
- [原始日志](logs.zip)包含构建、导出、签名检查、退出码和摘要。测试包为临时产物。没有通过 LaunchServices 开窗，不覆盖官方模板显示、实体交互或其他硬件。签名仅核对本地完整性，[Developer ID、公证和 Actions](../stable-4.8-multi-writeback/preflight.log)仍缺对应身份、配置或授权。

在 6b1d9928d 源码上按上一轮构建参数将 target 分别换成 template_debug 和 template_release，均不启用 Mono。MONO 指向上一轮可选 .NET 编辑器，APP 指向官方 .NET 应用。运行以下命令。

```sh
python3 -B parity/texture-async-mip-readback/export_metal.py --debug "$DEBUG" --release "$RELEASE" --mono "$MONO" --official-mono-app "$APP" --logs "$OUT"
python3 -B logs/development/stable-4.8-metal-products/verify.py
```
