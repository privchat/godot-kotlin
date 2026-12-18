# P0-01 · 显式替换多行原始字符串尾部

2026-12-19，main 基线 0d1963620，官方 macOS arm64 Godot 4.8-stable。仅更改插件与驱动，沿用上一批绑定。普通脚本标签选中旧成员尾部后请求补全。raw 和 multi_raw 验证含嵌套插值及多美元前缀的多行字符串替换和撤销。raw_open、raw_scope 验证未闭合或越过外层模板时保留选区与文本。被删除的片段只做结构检查。没有打开原生窗口。

首次 Debug 与旧 Release 无法比较，更新 Release 后重跑 Debug。离线复核核对两份最终记录的 UUID 和 PCK。

```sh
python3 -Bu parity/editor_source_root_completion.py --case script-tail --case script-keys --case script-template --case helper-self --case stock --log-dir binding/build/tail-raw/verified
python3 -Bu -c 'import dev; dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-tail-raw/verify.py
```
