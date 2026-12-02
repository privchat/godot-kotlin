# HTTPS 子模块组逐端点认证本机 SOCKS 代理

官方 Godot 4.8-beta3 无头 Tools 原版拒绝两条可用的独立数字回环路由，也拒绝两个不同私有 Unix socket。真实 Git 对这两组分别经临时凭据验证分支、固定提交、祖先关系和完整树。修复版通过数字回环的 SOCKS5 客户端地址与 SOCKS5h 代理解析、两个同用户名但不同路径的 socket，以及认证与匿名 socket 混合。

路径交叉、错误密码、HTTP 认证方式、socket 别名和全局凭据均按预期拒绝，未泄漏到另一代理或源，也未回退为直连。证据只有凭据匹配与作用域结果，不保存测试密码。引用、索引、工作文件和对象库均保全，临时探测目录清理。6 项匿名 SOCKS、10 项 TLS 代理认证和 9 项 HTTP CONNECT 回归通过。

[结果与哈希](manifest.json) · [原始日志](logs.zip) · [复验脚本](../../../parity/editor_vcs_multi_https.py)
