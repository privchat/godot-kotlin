# 多参数、枚举与默认实参跨语言调用

基线 94eed06ac，官方 macOS 4.8-stable 6b1d9928d 普通版和 .NET 版。依赖现有 Debug 绑定及官方 .NET 参考工程。仓库根目录执行 `python3 -Bu parity/call-transfer/run.py binding/build/new-call-transfer`，使用空输出目录。[原始反射记录、构建日志与两份 Variant 参数流](runs.zip)。

六进程退出 0。ArityStore 的三个方法参数名、类型、顺序及返回 Variant 类型相同。Kotlin 发布 [5,10]、[-2,"-",false]、["x",true]，C# 反射均为空，但 C# 编译器直接调用七种省略形式全部通过。EnumMetaStore.kotlin_next 的形参与返回均为整数，Kotlin 发布 EnumMetaStore.Posture 与 usage 65542，C# 为空类名和 usage 6。

共享 GDScript 测试适配器在发送端按反射补全，再用 var_to_bytes 写入完整基础值。Kotlin 发送 13 组，两端各回放 13 组。C# 发送 6 组，两端各回放 6 组。缺少反射默认值的 7 组在调用前拒绝，不猜默认值。另验证枚举 0、1、2，拒绝 -1、3、4294967296 和空值、额外参数、缺必填值。每次 Kotlin 创建和释放各两个实例。

本次没有改变语言运行时。拒绝来自夹具，不代表 C# 原生调用会拒绝。未覆盖任意枚举及重载、通用迁移、发布包或长期 GC。
