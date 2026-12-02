# Git 子模块组按端点核验固定 SSH 提交

官方 Godot 4.8-beta3 无头 Tools 与真实 SSH 服务分别验证 IPv4、IPv6 回环源。两端点分别使用独立已知主机密钥和身份文件。真实 Git 先验证每个端点的固定分支、提交、祖先关系与完整对象。原版菜单拒绝同一组；修复版接受两个 SSH 端点及 SSH 与 HTTPS 的组合。

缺少端点、重复端点、沿用全局身份、交叉主机密钥或身份、错误分支公告均按预期拒绝。记录中仅有发往已获授权端点的 upload-pack。临时对象目录均清理，索引、引用、对象库和工作文件保持原状。24 项原 linked SSH 与 8 项多 HTTPS 兼容性测试通过。

[结果与哈希](manifest.json) · [原始日志](logs.zip) · [复验脚本](../../../parity/editor_vcs_group_ssh.py)
