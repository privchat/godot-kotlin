# 4.8-stable 窗口纹理回调核对

2026-12-18，main 9da342c81 加本批改动。将此前导出时动态插入的线程探针移入共用 mips.gd。原生双语窗口与 LaunchServices 计算测试现在也要求两个回调的调用线程和渲染线程 ID 稳定，safe 相同，separate 不同，结果写入 mip_threads。此处只测 RenderingServer 回调，不代表 GPU 硬件队列。

从仓库根执行 zsh logs/development/stable-4.8-window-dispatch/run.sh，使用[既有本机引擎](../stable-4.8-window-106/README.md)，复跑需更换输出目录。24 次无头运行退出 0，含 12 次无设备对照。修正 Metal 和 MoltenVK 各 4 × 106 行双语一致，原始 Metal 离屏构建 4 × 106 行按已知错误验证。12 次有设备运行各记录两次回调，safe 为 1→1，separate 为 1→5。归档目录执行 python3 -B verify.py 与 shasum -a 256 -c SHA256SUMS。

根目录 python3 -B parity/test_window_mips.py 通过 9 项。python3 -B logs/development/stable-4.8-render-threads/verify.py 复核上一批双档归档通过，本轮未重导。单控制台无独立桌面，未打开原生窗口。后续须在独立桌面核对窗口观察记录、线程和纹理结果，分别记录官方与修正构建。[签名、公证与远端 CI 预检](../stable-4.8-render-threads/preflight.txt)仍待对应环境。
