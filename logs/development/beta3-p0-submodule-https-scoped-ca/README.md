# HTTPS 子模块预检按端点使用 CA 文件

官方 Godot 4.8-beta3 无头 Tools 基线拒绝两个使用不同证书、证书主题相同的 IPv4 回环服务。真实 Git 分别使用各自证书时成功验证固定分支和完整对象。共享证书集合的对照仍拒绝该组合。修复版通过逐端点 CA，并通过一端走 HTTP CONNECT 的混合流程。

交叉使用另一端 CA、同时声明共享 CA、非规范证书路径和缺少证书文件均拒绝，未修改引用、索引、工作文件或对象库，临时对象目录均清理。8 项直连和 9 项 HTTP CONNECT 回归通过。

[结果与哈希](manifest.json) · [原始日志](logs.zip) · [复验脚本](../../../parity/editor_vcs_multi_https.py)
