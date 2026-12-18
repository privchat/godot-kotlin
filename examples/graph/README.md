# Godot 4.8-stable GraphEdit 拖线保护

在首次拖线前，把挂有 [drag_guard.gd](drag_guard.gd) 的普通 Node 作为 GraphEdit 的直接子节点。每个图只挂一个。拖线时卸载保护节点会先取消此次拖线。脚本监听拖线开始和结束，并跟踪现有和新加入的 GraphNode。

拖线期间有任何 GraphNode 退出或发出 slot_updated 时，脚本调用 force_connection_drag_end。即使是无关节点的改动也会取消拖线。不会生成连接或空白处放下请求。适用于允许保守取消的编辑器。批量修改、改名或改变连接规则前也可显式调用保护节点的 cancel_before_edit()。

仅在拖线事件之间修改图。连接请求、悬停判定等引擎回调中的修改要延迟到回调结束后执行，避免同步重入。此脚本不处理滚动引起的命中变化，也不重新计算释放坐标。需要松手时重新命中的项目参见[可选引擎修正](../../patches/godot-4.8-stable/graphedit-drag-target-refresh.patch)。

[官方双语对照](../../logs/development/stable-4.8-graph-stock/README.md)

[中途卸载与残线复验](../../logs/development/stable-4.8-graph-guard-frames/README.md)
