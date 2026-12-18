# 2026-12-18 · 官方 Godot 4.8-stable 九种 params 对照

基于 266d3d4e1 的 Kotlin 绑定，加入 ArityStore.cs 和共享 method_meta_probe.gd 调用。首轮两边均因重复变量声明而无法加载，已修复。以下仅记录修复后成功加载的复跑。

同一脚本只替换资源路径。Long、Int、Float、Double 和 String 核对计算或拼接结果，Vector2、Vector3、Vector4 和 Color 仅核对参数数量。另验固定参数后传空数组及修改局部数组后调用方保留 [2, 4]。这 11 个结果组成一条新增的 METHOD_META_ARRAYS 标记。36 对场景中共 344 对相同标记、30 对已分类差异，16 行预期诊断匹配。详见 [report.json](report.json) 中的 differences。默认值省略、标量尾参及反射元数据的差异仍在。

在仓库根目录依次执行以下命令。沿用上轮已部署的 Debug 和 Release 绑定，重新打包共享脚本。仅覆盖无头执行，未重跑八步 CI 或原生窗口。

```sh
python3 -Bu parity/csharp_reference.py --only-shared
python3 -Bu -c 'import dev; dev.export_macos(); dev.export_macos(release=True)'
```

logs.zip 保存双语原始日志、构建和导出摘要、两份包内报告与专项日志。在本目录执行 `shasum -a 256 -c SHA256SUMS` 和 `python3 -B verify.py` 核对四种运行环境的结果及两档各 65 个包内场景。
