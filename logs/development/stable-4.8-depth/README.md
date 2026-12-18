# Godot 4.8-stable · 三维纹理深度与脚本参数

2026-12-18，Apple M3 Max，基于 575fa715c 和本次脚本。两部分分别复验，离屏设备结果不覆盖原生窗口。

## 体纹理

使用 [Metal 局部设备构建](../stable-4.8-metal-pair/README.md) 和 [Vulkan 局部设备构建](../stable-4.8-volume/README.md)，均取 6b1d9928d。before 保留原有的 mip 范围计算，after 使用最小块范围修复。对初值和更新后的内容分别同步、异步读回，检查旧快照、越界层拒绝、RID 回收和设备退出。

| 纹理 | 逐级体素数 | 总字节 | before 直接异步 | after 直接异步 |
|---|---|---:|---|---|
| 1×1×17 RGBA8 | 17、8、4、2、1 | 128 | 不一致 | 一致 |
| 3×5×33 RGBA16F | 495、32、8、4、2、1 | 4336 | 不一致 | 一致 |
| 8×8×8 RGBA8 | 512、64、8、1 | 2340 | 一致 | 一致 |

Metal 的 Kotlin 与 C# 均在 safe 和 separate 下得到上表结果。每项同步读回均一致，Kotlin 逐级读回在两种构建中均一致。原始算法的预期错误仅用于证明复现。未更换官方引擎。运行命令中 BUILD 含 before、after 和对应的 -mono 构建，APP 为官方 .NET 应用，BIN 和 MONO 分别使用相应后端的本地模板目录与 Mono 程序。Vulkan 额外传入 --vulkan-icd 指向临时 MoltenVK 1.4.2 清单，并使用 DYLD_LIBRARY_PATH=/opt/homebrew/lib。

```sh
python3 -B parity/texture-async-mip-readback/tail_pair.py BUILD APP product-pairs
python3 -B parity/texture-async-mip-readback/export_metal.py --debug BIN/godot.macos.template_debug.arm64 --release BIN/godot.macos.template_release.arm64 --mono MONO --official-mono-app APP --logs OUT
```

## 官方双语调用

在[上次九种数组测试](../stable-4.8-params/README.md)上增加 Vector2、Vector3、Vector4 和 Color 各两个元素。两种语言返回各分量的原始 float32 位模式，逐项与 GDScript 存储顺序比对。Object.call 和 callv 覆盖负数、小数和超出 1 的颜色分量，以及透明和半透明 alpha。另验四种空数组。离线复核用 Python struct 从常量独立计算 26 个分量。首轮有同名局部变量导致解析失败，修复后重新执行整组共享场景。

```sh
python3 -Bu dev.py build-release
python3 -Bu parity/csharp_reference.py --only-shared
python3 -Bu -c 'import dev; dev.export_macos(); dev.export_macos(release=True)'
```

[发行预检](preflight.log) 只发现一个控制台会话。无有效签名身份，godot-kotlin 公证配置查询退出 69，gh auth status 退出 1。暂未验证 Developer ID、公证和远端 Actions。未启动原生窗口，未运行全量八步 CI。

## 结果与复核

- logs.zip 保存原始和修正算法的双语 Metal 对照、修正模板的 Metal 及 Vulkan 日志和产物摘要。两个后端 × 两种导出 × 两种渲染线程共 8 组，每组 32 个纹理用例（9 个三维），共 256 个。8 次在途退出、4 次禁用设备对照通过。两个后端共用一块物理 GPU。
- calls.zip 和 report.json 保存官方共享对照及官方模板双档报告。36 对场景共 375 对标记，345 对一致，剩余 30 对差异未改变。Debug、Release 各 65 个场景通过，26 个分量在两语言和 Kotlin 双档中完全一致。
- 在此目录依次运行 `shasum -a 256 -c SHA256SUMS`、`python3 -B verify.py` 和 `python3 -B calls.py`。复核脚本读取项目内校验器和 tools.lock.json。
