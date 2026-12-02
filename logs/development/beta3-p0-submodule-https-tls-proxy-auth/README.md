# HTTPS 子模块组逐端点认证 TLS CONNECT 代理

官方 Godot 4.8-beta3 无头 Tools 原版拒绝两条可用的独立 TLS 代理认证路由。真实 Git 用临时凭据经两条回环代理验证固定提交和完整树。修复版支持独立 Basic、Basic 与 Digest 混合，以及认证与匿名代理混合。

交叉认证助手、错误代理或源凭据、Digest 不降级到 Basic、缺少助手、全局认证冲突和不受信任的代理证书均安全拒绝。证据仅保留请求头存在性、助手作用域和认证结果。代理从未收到源的 Authorization，源从未收到代理的 Proxy-Authorization。代理 CA 不匹配时，Git 可以先查询明确授权的本地助手，但不会发送 CONNECT 或请求源。代理拒绝时也没有直连重试。各次引用、索引、工作文件、对象库均保全，临时目录已清理。9 项匿名 TLS、9 项明文 HTTP CONNECT 和 7 项逐源 CA 回归通过。

[结果与哈希](manifest.json) · [原始日志](logs.zip) · [复验脚本](../../../parity/editor_vcs_multi_https.py)
