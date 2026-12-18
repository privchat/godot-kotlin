# 4.8-stable · 导出包跨窗口像素验收

2026-12-18 基线 d4ca18569。Metal、MoltenVK 修正模板各 Debug / Release，两种渲染线程模式下 112 张接收区 PNG 与 C# 离屏编辑器逐字节一致，224 份读回快照通过。原生窗口与实体指针待验。

按[双档导出命令](../stable-4.8-paired-export/README.md)使用[关闭拖动源修正模板](../stable-4.8-source-exit/README.md)，启用 `--clip-drag`。首次误选旧 Metal 模板，缩窗仍收到 (75,14)，见 old-template.log。修正模板运行均退出 0，四份 PCK 摘要一致。Apple M3 Max 同一设备，未运行全量 CI、系统窗口或发布签名。

每组 14 种投递，含遮裁、移出、恢复、切换第三窗口和返回。以控件几何离屏绘制接收区域，核对单像素损坏拒绝、投递坐标、46 个实例释放及设备关闭后的快照。使用[已归档的 C# 图像](../stable-4.8-route-pixels/README.md)核对 PNG 和六种路由坐标，旧版错误投递不能作为正确行为。另重新运行 C# 计算与纹理对照，每组 55 行一致，含在途读回退出检查。归档目录运行 `python3 -B verify.py` 和 `shasum -a 256 -c SHA256SUMS`。
