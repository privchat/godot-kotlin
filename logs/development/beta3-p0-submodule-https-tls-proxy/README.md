# HTTPS 子模块组分别验证 TLS CONNECT 代理

官方 Godot 4.8-beta3 无头 Tools 基线拒绝两套有效的独立回环 TLS 代理。相同夹具中，真实 Git 分别经各自代理和源证书验证两个固定分支与完整对象。修复版通过双代理和代理与直连混合。代理预检分别验证源和代理 TLS，授权源助手只用于隧道内对应的源。

两类 CA 交叉、缺少或冲突代理 CA、代理与源使用同一 authority、407 代理认证要求以及错误源认证助手均拒绝。夹具只记录请求头是否出现，验证代理从未收到 Authorization 或 Proxy-Authorization。失败时未直连回退。各次均核对引用、索引、工作文件和对象库，私有探测目录已清理。8 项直连、9 项 HTTP CONNECT 和 7 项逐源 CA 回归通过。

[结果与哈希](manifest.json) · [原始日志](logs.zip) · [复验脚本](../../../parity/editor_vcs_multi_https.py)
