# 4.8-stable · 原生包报告复核修正

基线 cd7a7ce7a。旧 verify_export_compute.py 只接受 7 条基础记录，现按 13 基础、33 扩展、36 整数、24 归一化共 106 条逐行检查，同时对照线程、传输和复用记录。按 9c5cd5abc 的 13 个实例加 dual_draw 两轮各两个、扩展纹理一个和 tail_pair 一个，预期创建与释放均为 19。此数为驱动推导，尚待独立桌面实测，未把旧包按新版验收。

运行阶段及导出复核均要求注册和窗口记录唯一、回执 PID 对应，扫描标准输出、标准错误、引擎日志。即使回退到另一份输出，也不能忽略报错、泄漏或未触发的 fence。旧格式报告请使用对应版本复核。

仓库根目录运行 python3 -B parity/test_window_mips.py，11 项通过。在本目录执行 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。复用[离屏归档](../stable-4.8-window-dispatch/README.md)的 12 份双语日志，按日志构造报告字段，验证 106 行核对和 48 个损坏样例拒绝。未运行原生窗口、LaunchServices 或全量包报告复核。单控制台未启用独立桌面，后续需按两种线程和 mobile、forward_plus 双档运行并复核七张图像及实例计数。
