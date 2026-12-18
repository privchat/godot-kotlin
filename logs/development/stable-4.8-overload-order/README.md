# 同名同参数数量的重载

基线 f4c1f7d96。[生成器日志、官方引擎日志及双向参数流](runs.zip)。在仓库根目录执行，使用新输出目录。第一条会临时添加测试声明并在结束时重新生成正常表，勿同时运行绑定构建。

```sh
python3 -Bu parity/call-transfer/overload_generator.py binding/build/race-proof/overload1
python3 -Bu parity/call-transfer/run.py binding/build/race-proof/call-transfer7
```

官方 Godot 4.8-stable .NET 6b1d9928d 的 OrderProbe.cs 声明两组 long 和 string 重载，声明顺序相反。C# 源码直接调用四个方法均返回对应结果。Script.get_script_method_list 每组只有一项，先声明 long 时类型 2，先声明 string 时类型 4。分别用 callv 实测 int/7 与 text/七。另一类型由测试适配器拒绝，未通过 callv 尝试隐式转换。与 Godot.SourceGenerators/ScriptMethodsGenerator.cs 中按方法名和参数数量去重一致。另有六个跨语言回放进程退出 0。

Kotlin 保留生成期拒绝冲突的规则。相同参数数量不同类型、默认参数覆盖已有参数数量、继承链参数数量重叠三例均退出 1，日志给出声明位置、两份签名、冲突的参数数量与修正建议。正常生成退出 0，部署脚本和绑定摘要未变。本次仅修改生成诊断，未重新编译 Native 绑定。需要从 Godot 分别调用时，应使用不同的方法名或互不重叠的参数数量范围。
