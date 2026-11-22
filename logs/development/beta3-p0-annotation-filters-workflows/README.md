# beta3 注解跳转、筛选谓词调试及引擎工作流

被测提交 `75d7f342827e62f1b028d7c6028139b2d1b0f678`。基线 `c37b95b4c305ecfa21f4bd99860e613600117457`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头全部退出 0，36 个共享 C# 探针及工作流对照通过。Debug／Release 各 64／64 场 ARM64 零失败，PCK SHA-256 均为 `d3757706c7f961255ced6da303620ef2c8183be5ffd0604d1cfa8a98c4ba5384`。

- **P0-01／02 · CodeEdit 注解源码跳转**。无实参注解、导入别名、全限定名和使用位置目标精确定位，未改写缓冲区。不可见、歧义和标签拒绝，注解补全范围维持原合同。
- **P0-03 · Iterable 筛选谓词断点**。filter 和 filterIndexed 通过真实远程调试，核对六处停点、索引、解构局部值、短路、副作用和作用域退出。空集合、自定义重名和惰性 Sequence 通过对照。
- **P0-04／07 · glTF 类型化二进制缓冲区**。Kotlin 方法及可写导出支持 List<PackedByteArray>，实际 GLTFState 消费。C# 同输入验证精确字节、拷贝、二进制和文本存档，Kotlin 同时实测越界拒绝、Inspector 撤销重做及清理。
- **P0-05／07 · 游戏 Control 提示框**。官方 Kotlin 与 C# 经真实 Viewport 调度验证自定义内容、回退、隐藏与空内容、定时取消、重复运行和对象释放。
- **P0-06 · 非回环 IPv6 SOCKS**。同机拥有的非回环 IPv6 地址覆盖匿名 SOCKS5 和 SOCKS5h，20 项真实 VCS 面板试验通过。验证 HTTPS 来源身份、代理端和客户端解析、规范地址及拒绝。

首次正式运行在标签切换完成前读取了上一个编辑器。修复后等待目标脚本与 CodeEdit 配对，并保留真实未保存计数、源码定位和磁盘校验。修复前日志随归档保存。

关联工作树异树 Pull 仍待完成。真实 Git/APFS 隔离实跑覆盖强制中断和身份复核，并复现外部编辑器通过旧文件描述符写入后，自动清理使新内容失去文件路径。保留原 inode 的持久归档通过对照，生产接入还需要恢复入口、实际事务协调和归档清理合同。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [IPv6 专项](focus-ipv6-socks.json) · [原始证据](raw-logs.zip)
