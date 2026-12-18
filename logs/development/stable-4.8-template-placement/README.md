# 普通标签补全的滚动与布局

2026-12-19，main 基线 86cae3ce8，官方 Godot 4.8-stable 6b1d9928d 无头编辑器。以 300 行注释包围模板表达式，读取 CodeEdit 字符矩形与子 ItemList 的实际布局。单位为控件逻辑像素。

- before 退出 1。底行 y=89…114，旧列表 y=57…133 遮住输入，滚出视野仍存在。
- layout 已修复滚动专项。原 script-template 驱动未保证脚本标签及当前行在视野内，五次都没有弹出列表。驱动现在显式打开脚本面板并将视野定位到光标，保留对替换、撤销、过期和旧菜单的检查。
- resized 缩至 350×100 后字符矩形为 (-1,-1,0,0)，列表关闭，未通过要求继续显示的断言。保留原始反例。最终专项分别检查缩放后主动定位当前行和滚出视野。
- final 在 415×133 的底行向上显示 y=9…85，在顶行向下显示 y=34…110。缩至 390×100 并定位光标后，列表缩至 300×66，右下角不越界。滚出视野后关闭，焦点返回原编辑器，原文未变。

每轮 JSON 记录退出码、磁盘保护和各项结果，log 为几何摘录。仅验证编辑器内部布局，不证明原生窗口遮挡、实体输入或屏幕呈现。未重跑导出或完整 CI。

```sh
python3 -Bu parity/editor_source_root_completion.py --case script-keys --case script-template --case stock --case helper-self --log-dir binding/build/template-layout/final
```
