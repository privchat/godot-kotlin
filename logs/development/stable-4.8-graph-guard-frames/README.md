# GraphEdit 拖线中途卸载及预览线清理

2026-12-19，基于 02585dfa1。可选保护节点退出时先结束活动拖线，再解除信号。新增拖线期间卸载、重新挂载以及之后正常连接的检查。[原始日志与帧](runs.zip)。

```sh
b=binding/build/race-proof
python3 -B parity/graph-drag-targets/stock.py --app "$b/touch-net/Godot_mono.app" --logs "$b/graph-stock5"
python3 parity/touch_canvas.py --guard --bin "$b/engine/bin" --sdk "$b/touch-net/Godot_mono.app" --logs "$b/graph-guard2"
```

官方 stable 双语无头各跑原版和保护版。原版保持[已知负对照](../stable-4.8-graph-stock/README.md)，包含两条越界诊断。保护版四次正常连接，六次取消，未出现错误日志。官方控制组之后只增加了受 GRAPH_STOCK_LOGS 控制的持有帧截图分支，官方无头不启用。

本地补丁引擎双语 × Mobile、Forward+ × safe、separate，八次信号轨迹与官方保护版一致。每次核对 10 张吸附帧、9 张按住帧、10 张松手帧。正常连线保持高亮，五种延时取消在松手前已清除线段。重新挂载后禁用并立即松手保留同帧测试，无中间截图。所有松手帧检查 x=136..327、y=104..114 区域无残线。232 张图按阶段跨语言和渲染配置一致。未验证系统窗口，GPU 本地引擎含 GraphEdit 补丁，不能单凭截图归因于保护脚本。
