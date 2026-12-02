# 同一脚本实例的直接 Kotlin 调用断点

官方 Godot 4.8-beta3 macOS arm64 无头实测。先在未经修改的 ArityStore 已有方法上复现。直接调用返回正确但跳过目标断点，同一方法由引擎调用时正常停住。候选在同一有效脚本实例中报告独立作者栈和类型匹配的标量参数，保留普通引擎入口单次断点。分别验证 Step 进入未设断点的目标和 Next 越过该目标，复验三层栈、命名参数求值顺序、抛错恢复、异实例拒绝、遗漏默认参数保持原行为，以及无调试器时的结果。

独立帧限定源码可核验、同类、公开、final、普通表达式体方法及已提供的标量参数。编译器核验目的声明和活动调用者的真实源码行。Godot 引擎调用表继续使用既有入口。此项没有改动脚本性能分析范围。

使用锁定归档运行 `dev.py setup --from <archives>` 和 `dev.py build`。验收入口为 `parity/debugger_authored_conditions.py` 的 `direct-method-entry`、`direct-method-step` 和 `direct-method-nested`。仓库根目录的 `next-repro.py` 可运行额外的越过对照。

[实跑结果](result.json)
