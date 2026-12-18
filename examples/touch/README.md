# Godot 4.8-stable 子视口触控

当 SubViewportContainer 的 stretch 开启且尺寸不能被 stretch_shrink 整除时，显示图像铺满容器，但默认触控换算可能漏掉最右列或最下行。把 stretch_touch.gd 复制进项目并挂到 SubViewportContainer 上。子视口内的 Kotlin Control 保持原样。已经挂脚本的容器不要覆盖，需把换算逻辑合入现有 _propagate_input_event，保留已有输入过滤。

每次触控都按实际子视口尺寸和容器尺寸的比值分别换算位置和相对位移。原始屏幕位移不变。已转发的事件返回 false，避免内置逻辑再次派发。未拉伸、无有效面积和非触控事件沿用默认路径。

这是可选的 GDScript 适配，普通版和 .NET 均可使用。只验证了单子视口内的双指输入。鼠标悬停、屏幕投影及原生设备绘制仍需单独核对。升级引擎或使用已有映射补丁时，先移除此适配并复跑[对照](../../logs/development/stable-4.8-touch-mapped/README.md)。
