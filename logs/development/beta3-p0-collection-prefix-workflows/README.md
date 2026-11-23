# beta3 注解补全、集合谓词与引擎工作流

被测提交 `6ffc4507758030704443f091ed53b49aed9c4fde`。基线 `195e11195edb4696fd0893702c6573dc5c026bcc`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头全部退出 0，36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `e1b491d0fce2b2e87d228affa541a6bc30b00072983a8a8407f2712ab73618df`。

- **P0-01 注解名补全**。真实 CodeEdit 验证直接导入、使用位置别名和未保存本地注解。拒绝普通类、不可见和不适用目标。
- **P0-03 标准集合谓词断点**。Iterable.filterNot、takeWhile、dropWhile 与 Map.filter、filterNot 覆盖十五个真实远程停点，核对局部值、提前终止和副作用顺序。
- **P0-05／07 glTF 场景节点生成**。官方 Kotlin 与 C# 同输入验证自定义生成、原生回退、所有权、PackedScene 持久化与注销清理。
- **P0-04／08 GridMap 网格与碰撞形状所有权**。原始网格、烘焙网格和 MeshLibrary 碰撞形状可绑定显式 Kotlin 脚本拥有者。实测同一资源独立凭证、主动释放、销毁清理及官方 C# 的输出形状。
- **P0-06 关联工作树 SSH Fetch 和同树 Pull**。IPv4、IPv6 真实编辑器入口通过 24 项验证，错误主机密钥与身份、异树及不安全写入拒绝。

第一次干净副本回归发现新的 GridMap 夹具缺部署清点身份方法。补齐后使用真实 phase1l 提前核对，正式回归及原始失败分别归档。

- P0-02 外部文件写入仍有最后采样时隙。隔离 CodeEdit 复现项目和授权工作区可在最终回执后新增候选，原目标摘要仍有效。继续保留快照与并发写入边界。
- P0-06 异树关联 Pull 的文件、索引和引用协调及旧 inode 归档生命周期仍需实现。
- P0-10 开发签名 Godot 与 Xcode LLDB DAP 可复验，本机未检出 VS Code 和 CodeLLDB。真实 IDE 附着和恢复需要该安装与独立图形环境。
- P0-12 默认和强制 Metal、Vulkan 的官方无头模式都未创建全局或本地 RenderingDevice。GPU 读回需在独立图形环境先验证设备可用。
- P0-08 官方 GridMap 编辑器仍缺可替换注册入口。Privchat 暂存头分别缺少 10 和 9 项所需声明，二进制仍与此前卡在 dyld 的版本相同。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [SSH 专项](editor-vcs-linked-ssh.json) · [原始证据](raw-logs.zip)
