# 从 FileSystem 拖动外部纹理到 Inspector

2026-12-14，main 起点 a72130b75，macOS arm64。双语使用 Godot 4.8-stable 6b1d9928d，窗口使用同源非激活构建，官方普通版和 .NET 版负责无头写入对照及重载。复用上批 Kotlin 工具库，构建摘要见归档。没有改动产品绑定或开发项目部署库。

## 结果

- [窗口驱动](../../../parity/inspector-revert/file_drop.gd)在 FileSystem 中定位实际选中行，核对命中位置。向编辑器窗口注入按下、越过拖动阈值、移动至资源选择器和松开事件，直接读回 Viewport 的拖放数据。全程不操作系统指针。上一批使用 force_drag 的入口仍保留为[单独对照](../stable-4.8-inspector-drop/README.md)。
- 两种语言都从 FileSystem 收到单文件路径。LabelSettings 文件被拒绝，零变更且没有撤销记录。GradientTexture2D 文件被接受，产生一次变更、一条历史。拖放结束后无活动拖动。首次 C# 采集遇到前台应用变化，已保留日志并重采。计入的两个窗口均未激活，前台和指针保持不变。
- 外部纹理与加载缓存中的对象相同，保存后只在目标节点记录一次指向 res://icon.tres 的 ExtResource 引用。撤销回到继承的 32×16 黑色渐变，重做恢复 64×16 红色渐变。Metal Mobile 六帧逐行抽查两侧端点，两个语言的对应 PNG 完全相同。
- 每份场景在两个独立的官方进程重载。外部文件首色由红变绿，父场景纹理由 32 变为 48 像素。目标继续引用 64 像素的外部纹理并读到新颜色，另一实例保持黑色并继承新宽度。Kotlin 退出时属性写入失败、存活脚本实例和持有对象数均为零。
- [原始证据](file-drop.zip)和[离线复算](verified.log)覆盖四次窗口拖放、24 个属性快照、六张画面和八次重载。官方无头只执行有效属性写入、撤销重做、保存和重载。系统 Finder、物理鼠标操作仍待独立桌面验证。本轮为编辑器专项，未重跑双档打包或全套 CI。

## 复验

在仓库根目录执行。ordinary 和 managed 指向同源非激活编辑器，mono_app 指向官方 .NET 应用。

```sh
set -e
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-file-drop
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_drop.py" "$e"
python3 -B "$i/verify_drop.py" logs/development/stable-4.8-inspector-drop
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --nodes
export GODOT_KOTLIN_LONG_QUIET=1
python3 -Bu "$i/run.py" --unique --file-drop --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/files"
```

[发布预检](preflight.log)有效签名身份为零，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证退出 1。分发仍需 Developer ID Application 证书和私钥、公证配置及私有仓库 Actions 读取权限。远端 CI 未核验。
