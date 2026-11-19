# 官方 beta3 Kotlin 泛型构造器锚点

构造器附件可核对有界的嵌套泛型类型，以及可确认的星投影、型变和可空标记。无头 CodeEdit 实跑验证带默认表达式的 `List<Alpha?>` 声明准确定位，同宽的 `List<Bravo?>` 错配会拒绝预览。两个专项退出 0。

提交 `802e884e7fa2106a0babac2f5d92b175e60983f9` 的官方 beta3 十步无头回归全部通过。35 个 C# 对照探针通过，Debug 与 Release 各通过 64 场，PCK SHA-256 一致。

[逐项结果](result.json) · [完整回归](ci-results.json) · [探针及原始日志](raw-logs.zip)
