# 4.8-stable 双档包内 Metal 触控对照

基线 c7f1577c4。以官方 4.8-stable 导出器和锁定模板归档为底，替换 arm64 可执行文件为同一[本地测试引擎](../stable-4.8-touch-metal/README.md)的无窗口 Metal 模板。未应用子视口触控修正补丁。应用实际加载 Kotlin/Native，两份 PCK 摘要一致，绑定库 UUID 不同，各自匹配部署产物，排除 429 份 Kotlin 源码。本地签名检查不能替代 Developer ID 或公证。

每档 2 个场景 × 默认与脚本适配 × Mobile 与 Forward+ × safe 与 separate。32 次退出 0，实际渲染线程与配置一致，七项清理计数为零。默认边缘命中 2/5，适配后 5/5。缩放、取消、旋转和复用七阶段均通过。两档 192 张 GPU 读回图逐行核对事件、按 960×540 布局独立验证 99,532,800 个像素。每张左上角 480×260 与对应本地 C# 离屏帧逐像素相同。外侧区域按背景色验收。C# 默认缩放组原先缺少同尺寸对照，本次补跑了两语言八组共 56 帧，见 resize.zip。其余双语对照来自上批 runs.zip。

products.zip 保留本地模板包内日志和图像。official.zip 保留另行复跑的未修改官方模板，仅验证事件、导出和释放。未验证实际窗口呈现、LaunchServices 或实体触控。独立图形会话仍待提供。

## 复验

沿用上批归档的 canvas-host.patch 和构建参数，target 分别使用 template_debug 和 template_release。BIN 为引擎 bin 目录，SDK 为官方 Godot_mono.app。仓库根运行以下命令。

```sh
python3 -Bu parity/check_touch_exports.py --canvas-bin "$BIN" --logs "$OUT/products"
python3 -Bu parity/touch_canvas.py --bin "$BIN" --sdk "$SDK" --logs "$OUT/canvas-test4" --stock-resize
python3 -Bu parity/check_touch_exports.py --logs "$OUT/official"
python3 -B logs/development/stable-4.8-touch-metal-products/verify.py
```
