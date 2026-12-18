# 4.8-stable · 截图采样边界

基线 54b515e5b。11 处探针补齐读取前的图像有效性或坐标检查。拉伸视口和双触控在截图缺失时仍执行后续输入与释放；图连线悬停拒绝画面外的中心点，忽略越界邻点。负小数先按浮点范围检查，避免转整数后错误命中零坐标。

根目录运行 `python3 -B parity/check_capture_bounds.py`。官方编辑器及锁定 TPZ 的 arm64 Debug、Release 模板分别执行 52 项，退出 0。使用 8 份实际探针的静态采样函数，覆盖空图、缩小一行或一列、最后一个有效像素、越界、倒置和邻点。另 3 份编辑器预览与体纹理脚本只做解析检查。模板临时本地签名并共用测试 PCK。未加载 Kotlin 绑定、未开窗口，未覆盖真实 GPU 画面。窗口保护测试 `python3 -B parity/test_window_mips.py` 12 项通过。

bounds-first.log 记录模板拒绝路径覆盖，bounds-second.log 记录首次导出配置缺项。最终 bounds.log 已修正，并检查导出命令的诊断输出。日志删除空行及临时签名路径。目录内执行 `shasum -a 256 -c SHA256SUMS`。
