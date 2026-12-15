# 4.8-stable · 只读计算属性和场景打包

在 48fcae3e4 上改动。官方 macOS arm64 6b1d9928d 双引擎。执行 python3 -B dev.py build，随后运行 parity/debugger_engine_accessors.py 和 parity/csharp_reference.py --only-shared。36 对共享场景、72 个进程通过，诊断符合负例清单。双端在 hp 钳位到 0、再写 50 后，Object.get("derived") 分别为 0 和 100，属性都未列出。原差异行仍含分类名和 doubled 是否列出等区别，故 342 行相同、30 对不同。调用结果从 9 对降到 8 对，反射从 8 对变为 9 对。

- 官方编辑器 --headless --path test-project --script 加本目录 readonly.gd，三次创建、写入、拒绝覆盖、读取未标记字段与释放。5 个访问器断点通过，Members 中 derived 三次均为计算属性占位。只读拒写专项在编辑器执行，导出模板默认走预览入口，包内读取另用 accessor_meta_probe 验证。
- dev.py 的六个 godot-read 生成反例逐个运行 generateScriptTables。私有、可写、与 Export 混用、可空、无 getter、ULong 均退出 1，部署摘要未变。未跑完整生成器套件。
- 原包与源码均在 PackedScene.pack(player) 打印两次 is_ancestor_of 错误，原判据只比较双方诊断是否相同。修复后仅在打包期间将 Shape 归属 Player，立即还原预览归属，重载时核对多边形与归属。源码和包体任一打印引擎错误均拒绝。修复后重新执行 dev.py export-macos 和 export-macos-release。双档包各 65 场景通过。完整 CI、窗口和发行签名不在此次范围内。

运行 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。logs.zip 内 read-sim 目录为修复前反例。
