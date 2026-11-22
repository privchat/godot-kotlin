# 官方 beta3 附件复查、内联调试、行容器、Git 恢复与资源预览验收

被测候选 `000964239868d58931647d0d053d04ab3a67da13` 的官方 beta3 十步无头回归均通过。36 组共享 C# 对照及 Float32 和 Int32 行官方专用对照通过。Debug 和 Release 各 64 场 ARM64 零失败，PCK SHA-256 为 `83141efde06b8f14803e4278b56f2cd38b1a47e4510660a6795d80c55083bf32`。

- P0-01／02。macOS CodeEdit 在第一张回执产生后再异步核对附加库文件身份。真编辑器验证同长 ZIP 替换拒绝及稳定时精确定位。预览仍以最后采样时取得的只读快照为准。
- P0-03。标准库 `repeat`、`Result` 分支和 `Iterable.forEach` 的十三处真实远程停点验证每次调用的局部值、未执行分支和退出后的作用域。没有标准库签名的同名函数沿用保守处理。
- P0-04／07。Float32 数组行与字典行验证舍入、符号零、可空单元、Inspector、文本代表值与二进制精确存储。Kotlin 整次拒绝非有限、溢出和非零变零。官方 C# 对照的共同正例与另测的宽转换行为分别记录。
- P0-04／07。Int32 数组行验证精确上下界、可空单元、方法和属性的整次拒绝、有界长度、Inspector 及本地资源重载。C# 共同对照验证实际值和分离后的资源快照。
- P0-06。Git 编辑器显式恢复已检出的子模块至父仓库索引指定的本地祖先。当前脱离提交须仍由本地分支或标签保留。三类成功和九类拒绝均保护父仓库索引以及子仓库引用、配置和对象。
- P0-05／07。可选 beta3 补丁版 CPU 预览通过工作线程、主线程 idle、缓存、注销、重载与关闭测试。官方引擎对照仍明确拒绝可选代理注册。 GPU 和官方原版的原生注册、注销和绘制等待仍按 TODO 核对。

可选预览从锁定的 beta3 源码依序应用 `parity/editor_kotlin_preview.py` 所列四个补丁，复用仓库已有补丁字节。Apple Silicon 使用 SCons 的 `platform=macos arch=arm64 target=editor precision=single vulkan=no` 构建，验收命令为 `python3 parity/editor_kotlin_preview.py --godot /path/to/patched-engine --official-app /path/to/official/Godot.app`。原始证据包含补丁、引擎和部署库的校验值。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [原始日志](raw-logs.zip)
