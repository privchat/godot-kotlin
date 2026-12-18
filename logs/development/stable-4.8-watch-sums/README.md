# Godot 4.8-stable · Watch 字符串拼接

2026-12-18，macOS arm64，基线 681078964 加本批改动。终端和远程断点支持七种只读字符串查询的首参拼接。最多 16 项、16 层括号、去掉两端空白后 256 个 UTF-16 单元。拒绝未知变量、混合类型、超限和错误索引运算，避免无效请求触发接收者 getter。

11 组终端回归中字符串专项核对 3 个停点的 178 个响应，含访问器调用轨迹。16 组远程回归共 126 个停点，拼接专项 84 次求值覆盖英文、中文和空值。官方 4.8.stable.mono.official.6b1d9928d 的 Expression 对照 39 项英文结果一致，含 12 项新增对照。初跑错误地期望 rfind 从 9 开始仍能命中 local-note 中的 note。官方返回 -1，改正预期并增加从 6 开始命中 6 的边界，保留首跑日志。未验证 IDE 界面或全量 CI。

在仓库根目录复跑专项，OUT 指向可写输出目录。其余回归的日志见 logs.zip，verify.py 从归档核对响应和导出清单。

```sh
python3 -Bu dev.py build
python3 -B parity/debugger_string_reference.py "$OUT/managed2"
python3 -B parity/debugger_string_watches.py --log "$OUT/string_watches.log"
python3 -B parity/debugger_authored_conditions.py --case remote-string-sums --log "$OUT/remote.log"
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-watch-sums/verify.py
```

构建和导出命令退出码 0。Debug、Release 各 65 个打包场景全部通过，PCK SHA-256 相同，原生库 UUID 不同且两份报告交叉匹配。所有场景 callable 平衡，清理计数为零。
