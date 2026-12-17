# 2026-12-18 · PackedByteArray 传输

基线 ad243e6b2。用同一台 M3 Max 和同一个修正后的[离屏 Metal 引擎](../stable-4.8-metal-pair/README.md)，执行 `python3 parity/texture-async-mip-readback/bench_pair.py ENGINE LIBRARY LOG`。临时项目的编辑器加载指定 Debug 或 Release 绑定，计时包括启动、八轮双纹理读写、校验和退出。每个配置单次测量，未测独立导出应用或帧率。

| 绑定 | 原始秒数 | 优化后秒数 |
|---|---:|---:|
| Debug | 247.131 | 11.736 |
| Release | 26.733 | 2.408 |

只优化写入时 Debug 为 195.438 秒。默认读取改为连续字节快照，自定义读取器保留逐项验证。优化后重跑 tail_pair.py 的 64 轮，32 对吻合，含原始引擎预期反例。运行 python3 -B verify.py 核对。

官方 4.8-stable 无头测试使用 dev.verify_packed_byte_rows 和 dev.verify_packed_file_variants。GLTF 逐字节覆盖 0、1、255、256、257、65536 字节，65537 超出嵌套容器上限，拒绝并保留旧值。Inspector 旧脚本遇到属性重建后访问已释放控件，现重新核对资源并取得当前控件，连续三次验证编辑、撤销重做与清理。未重跑整套八步。
