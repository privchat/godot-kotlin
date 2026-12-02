# Privchat 与 Kotlin 原生扩展共存

在官方 Godot 4.8-beta3 macOS arm64 无头运行时，从本地 privchat-godot 已提交对象取插件和 SDK 动态库，逐字节核对实际使用的文件。固定 Kotlin 源码提交、动态库和官方引擎摘要见验收清单。

Kotlin 扩展先注册及 Privchat 先注册各启动两次。每次验证两个扩展已加载、真实 Kotlin 调用进入 Privchat 节点和本地 FlatBuffers API、三个实例循环均释放、Kotlin loader 注销并干净退出。测试只调用未登录状态和纯本地接口。

复验命令为 zsh run.zsh <已构建的 Kotlin 检出> <Privchat 检出> <输出目录> kotlin-first。第二种顺序把最后一个参数换成 privchat-first。
